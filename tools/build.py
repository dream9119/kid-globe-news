#!/usr/bin/env python3
"""Kid Globe News site builder.

Usage:
  python3 tools/build.py            # build every issue that has issues/NN/issue.json, then the archive
  python3 tools/build.py 03         # build one issue (web + PDF), then the archive
  python3 tools/build.py --check 03 # validate issue.json only

Each issue folder gets: index.html (interactive page) and Kid_Globe_News_NN.pdf (A4, 3 pages).
The site root gets index.html (all issues, newest first).
"""
import html as H
import json
import os
import random
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
ISSUES = os.path.join(ROOT, "issues")
TOK = re.compile(r"[A-Za-z0-9][A-Za-z0-9'\-]*")

GLOBE = '''<svg viewBox="0 0 40 40" class="globe" aria-hidden="true"><circle cx="20" cy="20" r="17" fill="#e8f3fb" stroke="#1d3b6a" stroke-width="2.5"/>
<ellipse cx="20" cy="20" rx="8" ry="17" fill="none" stroke="#1d3b6a" stroke-width="2"/><line x1="3" y1="20" x2="37" y2="20" stroke="#1d3b6a" stroke-width="2"/>
<path d="M6 12 H34 M6 28 H34" stroke="#1d3b6a" stroke-width="1.5"/></svg>'''


# ---------------------------------------------------------------- validation
def tokens(text):
    return [m.group(0).lower() for m in TOK.finditer(text)]


def check(issue):
    errs = []
    st = issue.get("stories", [])
    if len(st) != 4:
        errs.append("stories: need exactly 4")
    for k in ["number", "dates", "published", "new_words", "match", "yesno", "choices", "ws_words", "plan", "dict"]:
        if k not in issue:
            errs.append(f"missing key: {k}")
    if errs:
        return errs
    for s in st:
        for k in ["id", "tag", "tagzh", "color", "title", "titlezh", "source_name", "source_url", "svg", "sents"]:
            if not s.get(k):
                errs.append(f"story {s.get('id')}: missing {k}")
        if not str(s.get("source_url", "")).startswith("http"):
            errs.append(f"story {s.get('id')}: source_url must be a full link")
        if not (2 <= len(s.get("sents", [])) <= 5):
            errs.append(f"story {s.get('id')}: 2-5 sentences")
        if "<svg" not in s.get("svg", "") or "viewBox=\"0 0 200 120\"" not in s.get("svg", ""):
            errs.append(f"story {s.get('id')}: svg must be <svg viewBox=\"0 0 200 120\">")
        if re.search(r"<script|on\w+=|href=", s.get("svg", ""), re.I):
            errs.append(f"story {s.get('id')}: svg must not contain scripts, links or event handlers")
    if len(issue["match"]) != 4:
        errs.append("match: need 4 sentences, one per story, in story order")
    if len(issue["yesno"]) != 4:
        errs.append("yesno: need 4")
    if len(issue["choices"]) != 4:
        errs.append("choices: need 4")
    if not (5 <= len(issue["ws_words"]) <= 8) or any(len(w) > 8 or not w.isalpha() or not w.isupper() for w in issue["ws_words"]):
        errs.append("ws_words: 5-8 UPPERCASE words, each 3-8 letters")
    texts = []
    for s in st:
        texts += [s["title"]] + [e for e, z in s["sents"]]
    texts += issue["match"] + [q for q, a in issue["yesno"]] + ["I like the"]
    need = {t for x in texts for t in tokens(x)} | {w for w, k, z in issue["new_words"]} | {v for v, lab in issue["choices"]}
    missing = sorted(need - set(issue["dict"]))
    if missing:
        errs.append("dict is missing: " + ", ".join(missing))
    for w, v in issue["dict"].items():
        if not (isinstance(v, list) and len(v) == 4):
            errs.append(f"dict[{w}] must be [KK, 詞性, 中文, 說明]")
    return errs


# ---------------------------------------------------------------- word search
def make_grid(words, seed, N=8):
    rnd = random.Random(seed)
    fill = "ABDFGHJKMNOPSTUVWY"
    for _ in range(8000):
        g = [[None] * N for _ in range(N)]
        pos, ok = {}, True
        for w in sorted(words, key=len, reverse=True):
            done = False
            for _ in range(400):
                d = rnd.choice([(0, 1), (1, 0)])
                r = rnd.randrange(N - (len(w) - 1) * d[0])
                c = rnd.randrange(N - (len(w) - 1) * d[1])
                cells = [(r + i * d[0], c + i * d[1]) for i in range(len(w))]
                if all(g[a][b] in (None, w[i]) for i, (a, b) in enumerate(cells)):
                    for i, (a, b) in enumerate(cells):
                        g[a][b] = w[i]
                    pos[w] = cells
                    done = True
                    break
            if not done:
                ok = False
                break
        if not ok:
            continue
        for a in range(N):
            for b in range(N):
                if g[a][b] is None:
                    g[a][b] = rnd.choice(fill)
        lines = ["".join(g[a]) for a in range(N)] + ["".join(g[x][a] for x in range(N)) for a in range(N)]
        lines += [l[::-1] for l in lines]
        if all(sum(l.count(w) for l in lines) == 1 for w in words):
            return g, pos
    raise SystemExit("could not build word search; try shorter or fewer words")


def derangement(n, seed):
    rnd = random.Random(seed)
    while True:
        p = list(range(n))
        rnd.shuffle(p)
        if all(p[i] != i for i in range(n)):
            return p


# ---------------------------------------------------------------- web page
def words_html(text):
    out, i = [], 0
    for m in TOK.finditer(text):
        out.append(H.escape(text[i:m.start()]))
        w = m.group(0)
        out.append(f'<button type="button" class="w" data-w="{H.escape(w.lower())}">{H.escape(w)}</button>')
        i = m.end()
    out.append(H.escape(text[i:]))
    return "".join(out)


def build_web(issue, folder, nn, grid, pos, pics, ans):
    S = issue["stories"]

    def story(s):
        rows = "".join(f'''<li class="sent" id="s-{s['id']}-{i}" data-story="{s['id']}" data-i="{i}">
<div class="en">{words_html(e)}</div><div class="zh">{H.escape(z)}</div>
<div class="tools"><button type="button" class="ic play1" data-say="{H.escape(e)}" data-id="{s['id']}-{i}" aria-label="播放這句">▶ 聽</button><button type="button" class="ic rep" data-say="{H.escape(e)}" data-id="{s['id']}-{i}" aria-label="重複三次">🔁 ×3</button><button type="button" class="ic mic" data-target="{H.escape(e)}" data-id="{s['id']}-{i}" aria-label="跟讀這句">🎤 跟讀</button></div>
<div class="fb" aria-live="polite"></div></li>''' for i, (e, z) in enumerate(s["sents"]))
        return f'''<article class="story" id="{s['id']}" style="--tc:{s['color']}">
<div class="shead"><span class="tag">{H.escape(s['tag'])} · {H.escape(s['tagzh'])}</span>
<button type="button" class="readall" data-story="{s['id']}">▶ 唸整篇</button></div>
<h3>{words_html(s['title'])}</h3><p class="tzh">{H.escape(s['titlezh'])}</p>
<div class="art">{s['svg']}</div>
<ol class="sents">{rows}</ol>
<a class="src" href="{H.escape(s['source_url'])}" target="_blank" rel="noopener">📰 原文：{H.escape(s['source_name'])}</a></article>'''

    match_left = "".join(f'<button type="button" class="mL" data-i="{i}"><b>{"ABCD"[i]}</b><span>{H.escape(t)}</span></button>' for i, t in enumerate(issue["match"]))
    match_right = "".join(f'<button type="button" class="mR" data-n="{n+1}" aria-label="圖 {n+1}"><span class="num">{n+1}</span>{S[k]["svg"]}</button>' for n, k in enumerate(pics))
    grid_html = "".join(f'<button type="button" class="cell" data-r="{r}" data-c="{c}">{ch}</button>' for r, row in enumerate(grid) for c, ch in enumerate(row))
    wl = "".join(f'<span class="wlw" data-w="{w}">{w.lower()}</span>' for w in issue["ws_words"])
    yn = "".join(f'''<div class="ynq" data-a="{1 if a else 0}"><span class="q">{i+1}. {words_html(q)}</span><span class="ynb"><button type="button" data-v="1">Yes</button><button type="button" data-v="0">No</button></span><span class="ynf" aria-live="polite"></span></div>''' for i, (q, a) in enumerate(issue["yesno"]))
    choices = "".join(f'<button type="button" class="ch" data-v="{H.escape(v)}">{H.escape(lab)}</button>' for v, lab in issue["choices"])
    vocab = "".join(f'<button type="button" class="vc w" data-w="{H.escape(w)}"><b>{H.escape(w)}</b><span class="kk">[{H.escape(k)}]</span><span>{H.escape(z)}</span></button>' for w, k, z in issue["new_words"])
    ans_match = "　".join(f"{'ABCD'[k]}→{v}" for k, v in sorted(ans.items()))
    ans_tf = "　".join(f"{i+1}. {'Yes' if a else 'No'}" for i, (q, a) in enumerate(issue["yesno"]))
    ans_ws = "、".join(w.lower() + ("（直的）" if pos[w][0][1] == pos[w][-1][1] and len(w) > 1 else "（橫的）") for w in issue["ws_words"])
    plan = "".join(f"<tr><td>{H.escape(d)}</td><td>{H.escape(t)}</td></tr>" for d, t in issue["plan"])
    sources = "、".join(f'<a href="{H.escape(s["source_url"])}" target="_blank" rel="noopener">{H.escape(s["source_name"])}（{H.escape(s["titlezh"])}）</a>' for s in S)
    data = dict(issue=nn, dict=issue["dict"], stories={s["id"]: [e for e, z in s["sents"]] for s in S},
                titles={s["id"]: s["title"] for s in S}, matchAns={str(k): v for k, v in ans.items()},
                grid=grid, wsWords=issue["ws_words"], say=issue.get("say", {}), speak=issue.get("speak", []),
                choiceWords=[v for v, lab in issue["choices"]])
    desc = f"Kid Globe News 第 {issue['number']} 期（{issue['dates']}）：" + "、".join(s["titlezh"] for s in S)
    tpl = open(os.path.join(TOOLS, "web.tpl.html"), encoding="utf-8").read()
    rep = {"GLOBE": GLOBE, "ISSUE": f"Issue {nn}", "DATES": H.escape(issue["dates"]), "DESC": H.escape(desc),
           "STORIES": "".join(story(s) for s in S), "VOCAB": vocab, "MATCH_LEFT": match_left, "MATCH_RIGHT": match_right,
           "GRID": grid_html, "WL": wl, "YN": yn, "CHOICES": choices, "ILIKE": words_html("I like the"),
           "ANS_MATCH": ans_match, "ANS_TF": ans_tf, "ANS_WS": ans_ws, "PLAN": plan, "SOURCES": sources,
           "PDF": f"Kid_Globe_News_{nn}.pdf",
           "DATA": json.dumps(data, ensure_ascii=False).replace("</", "<\\/")}
    for k, v in rep.items():
        tpl = tpl.replace("{{" + k + "}}", v)
    left = re.findall(r"\{\{\w+\}\}", tpl)
    if left:
        raise SystemExit(f"template placeholders left: {left}")
    open(os.path.join(folder, "index.html"), "w", encoding="utf-8").write(tpl)


# ---------------------------------------------------------------- print / PDF
PRINT_CSS = open(os.path.join(TOOLS, "print.css"), encoding="utf-8").read() if os.path.exists(os.path.join(TOOLS, "print.css")) else ""


def build_pdf(issue, folder, nn, grid, pics, ans):
    S = issue["stories"]
    fonts = os.path.join(TOOLS, "fonts").replace("\\", "/")

    def card(s):
        body = H.escape(" ".join(e for e, z in s["sents"]))
        return f'''<div class="card"><div class="tag" style="background:{s['color']}">{H.escape(s['tag'])}</div>
<h3 style="color:{s['color']}">{H.escape(s['title'])}</h3><div class="pic">{s['svg']}</div><p>{body}</p></div>'''

    grid_html = "<table class='ws'>" + "".join("<tr>" + "".join(f"<td>{ch}</td>" for ch in row) + "</tr>" for row in grid) + "</table>"
    match_rows = "".join(f'''<div class="mrow"><div class="ml"><b>{"ABCD"[i]}.</b> {H.escape(issue['match'][i])}</div><span class="dot"></span><span class="gap"></span><span class="dot"></span>
<div class="mpic"><span class="num">{i+1}</span>{S[pics[i]]['svg']}</div></div>''' for i in range(4))
    tf_rows = "".join(f'<div class="tf"><span>{i+1}. {H.escape(q)}</span><span class="yn"><i>Yes</i><i>No</i></span></div>' for i, (q, a) in enumerate(issue["yesno"]))
    ans_match = "　".join(f"{'ABCD'[k]}-{v}" for k, v in sorted(ans.items()))
    ans_tf = "　".join(f"{i+1}-{'Yes' if a else 'No'}" for i, (q, a) in enumerate(issue["yesno"]))
    vocab_rows = "".join(f'<tr><td class="en">{H.escape(w)}</td><td class="kk">[{H.escape(k)}]</td><td>{H.escape(z)}</td><td class="tr"></td></tr>' for w, k, z in issue["new_words"])
    sent_rows = "".join(f'<div class="sent"><b>{H.escape(s["title"])}</b>' + "".join(f'<div class="pair"><span>{H.escape(e)}</span><em>{H.escape(z)}</em></div>' for e, z in s["sents"]) + "</div>" for s in S)
    srcs = "　".join(f"{H.escape(s['titlezh'])}：{H.escape(s['source_name'])}" for s in S)
    words_strip = "".join(f'<span>{H.escape(w)} <em>{H.escape(z)}</em></span>' for w, k, z in issue["new_words"])
    ch = "".join(f'<span>{H.escape(lab)}</span>' for v, lab in issue["choices"])
    wl = "<br>".join(w.lower() for w in issue["ws_words"])
    head = f'''<header>{GLOBE}<div><h1>Kid Globe News</h1><div class="sub">%s</div></div><div class="issue"><b>Issue {nn}</b>%s</div></header>'''
    html = f'''<!doctype html><html><head><meta charset="utf-8"><title>Kid Globe News Issue {nn}</title><style>
@font-face {{ font-family:"Fredoka"; src:url("file://{fonts}/Fredoka.ttf"); font-weight:300 700; }}
@font-face {{ font-family:"Nunito"; src:url("file://{fonts}/Nunito.ttf"); font-weight:200 1000; }}
{PRINT_CSS}</style></head><body>
<div class="page"><div class="frame"></div>{head % ("WORLD NEWS FOR LITTLE READERS", H.escape(issue['dates']))}
<div class="ribbon">4 Big News This Week</div><div class="grid">{''.join(card(s) for s in S)}</div>
<div class="words"><b class="h">New Words 新單字</b>{words_strip}</div>
<footer>Kid Globe News · 家庭自學使用 · Read it, say it, draw it!</footer></div>
<div class="page"><div class="frame"></div>{head % ("ACTIVITY SHEET · THINK · READ · PLAY", "Name: ________")}
<div class="sec"><h2><span class="n">1</span>Match the News</h2><p class="ins">Draw a line from each sentence to the picture. 把句子和圖片連起來。</p>{match_rows}</div>
<div class="sec"><h2><span class="n">2</span>Word Hunt</h2><p class="ins">Find and circle the words. 圈出單字（→ 橫的、↓ 直的）。</p>
<div class="wsbox">{grid_html}<div class="wl"><b>Word List</b>{wl}</div></div></div>
<div class="sec"><h2><span class="n">3</span>Yes or No?</h2><p class="ins">Read and circle Yes or No. 讀一讀，圈出 Yes 或 No。</p><div class="tfs">{tf_rows}</div></div>
<div class="sec"><h2><span class="n">4</span>Choose and Write</h2><p class="ins">Which news do you like best? Check (✓) and write. 你最喜歡哪一則？</p>
<div class="writebox"><div class="choices">{ch}</div><div class="line">I like the <u></u> .</div></div></div>
<div class="endrow"><footer>Kid Globe News · 家庭自學使用 · Great job, explorer!</footer><div class="key"><b>Answer Key 解答（家長用）</b><br>1. {ans_match}　3. {ans_tf}</div></div></div>
<div class="page"><div class="frame"></div>{head % ("WORD CARDS · 單字與中英對照（家長帶讀用）", H.escape(issue['dates']))}
<h4>New Words 單字表</h4><table class="voc"><tr><th>WORD</th><th>KK 音標</th><th>中文</th><th>寫一次 Write it</th></tr>{vocab_rows}</table>
<h4>Read Together 中英對照</h4><div class="sents">{sent_rows}</div>
<footer style="margin-top:auto">新聞來源 Sources —— {srcs}</footer></div>
</body></html>'''
    tmp = os.path.join(folder, "_print.html")
    open(tmp, "w", encoding="utf-8").write(html)
    pdf = os.path.join(folder, f"Kid_Globe_News_{nn}.pdf")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                b = p.chromium.launch()
                pg = b.new_page()
                pg.goto("file://" + tmp)
                pg.wait_for_timeout(500)
                pg.pdf(path=pdf, format="A4", print_background=True, margin={"top": "0", "bottom": "0", "left": "0", "right": "0"})
                b.close()
        except Exception as e:
            raise SystemExit(f"no Chrome/Chromium to make the PDF: {e}")
    else:
        subprocess.run([chrome, "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={pdf}", "file://" + tmp], check=True, capture_output=True)
    os.remove(tmp)
    try:
        out = subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout
        pages = re.search(r"Pages:\s+(\d+)", out)
        if pages and pages.group(1) != "3":
            print(f"WARNING: issue {nn} PDF has {pages.group(1)} pages (expected 3) — shorten sentences or words")
    except FileNotFoundError:
        pass


# ---------------------------------------------------------------- archive
def build_archive(all_issues):
    tpl = open(os.path.join(TOOLS, "archive.tpl.html"), encoding="utf-8").read()
    cards = []
    for nn, iss in sorted(all_issues.items(), reverse=True):
        S = iss["stories"]
        tags = "".join(f'<li style="--tc:{s["color"]}"><span class="t">{H.escape(s["tag"])}</span>{H.escape(s["title"])}<small>{H.escape(s["titlezh"])}</small></li>' for s in S)
        cards.append(f'''<article class="ic"><a class="cover" href="issues/{nn}/" aria-label="讀第 {iss['number']} 期">{S[0]['svg']}</a>
<div class="meta"><span class="no">Issue {nn}</span><span class="d">{H.escape(iss['dates'])}</span></div>
<ul>{tags}</ul>
<div class="acts"><a class="btn solid" href="issues/{nn}/">📖 讀這一期</a><a class="btn" href="issues/{nn}/Kid_Globe_News_{nn}.pdf" download>⬇ PDF</a></div></article>''')
    latest = max(all_issues)
    L = all_issues[latest]
    out = (tpl.replace("{{GLOBE}}", GLOBE).replace("{{CARDS}}", "".join(cards)).replace("{{LATEST}}", latest)
           .replace("{{LATEST_DATES}}", H.escape(L["dates"])).replace("{{LATEST_TITLES}}", "、".join(H.escape(s["titlezh"]) for s in L["stories"]))
           .replace("{{COUNT}}", str(len(all_issues))))
    open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8").write(out)


# ---------------------------------------------------------------- main
def load(nn):
    with open(os.path.join(ISSUES, nn, "issue.json"), encoding="utf-8") as f:
        return json.load(f)


def build_issue(nn):
    issue = load(nn)
    errs = check(issue)
    if errs:
        raise SystemExit(f"issue {nn} has problems:\n- " + "\n- ".join(errs))
    folder = os.path.join(ISSUES, nn)
    seed = int(issue["number"]) * 7919
    grid, pos = make_grid(issue["ws_words"], seed)
    perm = derangement(4, seed)            # picture n (0-3) shows story perm[n]
    pics = perm
    ans = {i: pics.index(i) + 1 for i in range(4)}  # sentence i (story i) -> picture number
    ids = [s["id"] for s in issue["stories"]]
    build_web(issue, folder, nn, grid, pos, pics, ans)
    build_pdf(issue, folder, nn, grid, pics, ans)
    print(f"built issue {nn}: {', '.join(ids)}")


def main(argv):
    nums = sorted(d for d in os.listdir(ISSUES) if os.path.exists(os.path.join(ISSUES, d, "issue.json")))
    if argv and argv[0] == "--check":
        for nn in argv[1:] or nums:
            errs = check(load(nn))
            print(f"issue {nn}: " + ("OK" if not errs else "\n- " + "\n- ".join(errs)))
        return
    for nn in (argv or nums):
        build_issue(nn)
    build_archive({nn: load(nn) for nn in nums})
    print("built archive index.html")


if __name__ == "__main__":
    main(sys.argv[1:])
