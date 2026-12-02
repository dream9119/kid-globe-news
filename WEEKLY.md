# 每週出刊流程（給排程用）

Kid Globe News 每週一 00:00（台北時間）出一期。讀者是台灣小一、小二的孩子，家長陪讀。
每一期只需要寫一份 `issues/NN/issue.json`，其他（網頁、PDF、歷期目錄）都由 `tools/build.py` 產生。
**範例請直接看 `issues/02/issue.json`**，格式完全照它。

## 1. 決定期號和日期
- 期號 NN = `issues/` 裡最大的數字 + 1，兩位數（03、04…）。
- `dates`：本週一到週日，格式 `Dec 7 – Dec 13, 2026`（en dash，前後有空格）。
- `published`：本週一的日期，`2026-12-07`。
- 如果這週的資料夾已經存在（例如重跑），不要重做，直接結束並回報。

## 2. 找 4 則新聞
- 用 WebSearch 找過去 7 天的新聞，每則都要用 WebFetch 打開原文確認事實。
- 組合：動物或自然 1 則、太空或科學 1 則、台灣 1 則，第 4 則可以是運動、文化、孩子的成就或世界趣聞。
- 只選正面、適合 7 歲孩子的內容。不要：戰爭、犯罪、災難、死亡、疾病、政治、選舉、爭議人物、商業廣告。
- 不要和最近 4 期重複同一件事（看 `issues/*/issue.json` 的標題）。
- `source_name`：媒體名稱；`source_url`：你實際讀過、內容對得上的那篇原文網址。

## 3. 寫英文（小一～小二程度）
- 每則 2–4 句，每句最多 14 個字，常用字、簡單現在式或過去式。
- 標題最多 6 個字，有趣、有驚嘆號更好。
- 每句都附自然的繁體中文翻譯（台灣用語）；`titlezh` 是標題的中文。
- 寫完後再對一次原文：數字、地點、日期都要正確，不確定的就不要寫。

## 4. 單字表 `dict`
- 標題、每一句、`match`、`yesno` 裡出現的**每一個字**都要有（全部小寫當 key，數字也算，例如 `"1977"`）。`build.py --check` 會列出漏掉的字。
- 格式：`"word": ["KK 音標（不含括號）", "詞性", "中文", "說明（可空字串）"]`。
- 說明寫對孩子有用的話：過去式（"laid": "lay 的過去式"）、複數、片語（"by the sea = 在海邊"）、不發音的字母。
- 可以從前幾期的 `dict` 複製常見字。

## 5. 發音修正 `say` 和 `speak`
英文語音常唸錯：數字、年份、縮寫、台灣地名、人名。
- `say`：點單字時要唸的內容，例如 `{"1977": "nineteen seventy-seven", "chiayi": "Jiayi", "usa": "U S A"}`。
- `speak`：整句朗讀時的替換，例如 `[["Chiayi", "Jiayi"], ["100 miles", "one hundred miles"], ["Nov. 24", "November twenty-fourth"]]`。
- a、the、to 這類小字網頁會自動跟下一個字一起唸，不用處理。

## 6. 插圖 `svg`
- 每則一張原創扁平風插圖：`<svg viewBox="0 0 200 120" role="img" aria-label="英文描述">…</svg>`，鋪滿整個 200×120。
- 風格和前幾期一致：柔和配色、簡單形狀、可愛不寫實。
- 不要：真人肖像、品牌標誌、卡通角色、`<script>`、連結、事件屬性、外部圖片。
- `<defs>` 裡的 id 要加期號，例如 `sky03`，避免撞到別期。

## 7. 練習題
- `new_words`：8–12 個重點字 `[word, KK, 中文]`，word 必須也在 `dict`。
- `match`：4 句，每則一句簡單描述，**順序跟 stories 一樣**（build 會自動打亂圖片）。
- `yesno`：4 題 `[句子, true/false]`，從文章找得到答案，對錯都要有。
- `choices`：4 個 `[要寫的字（小寫）, 按鈕上的字]`，放進「I like the ___.」要通順，每則一個。
- `ws_words`：6–7 個大寫英文字，3–8 個字母，從 `new_words` 挑。
- `plan`：4 列 `["週一", …]、["週三", …]、["週五", …]、["週日", …]`，每次 10–15 分鐘，提到這期的主題名稱。

## 8. 產生、檢查、上傳
```bash
python3 tools/build.py --check NN   # 必須 OK
python3 tools/build.py NN           # 產生網頁、PDF，更新首頁目錄
```
- 如果出現 `WARNING ... PDF has N pages`：縮短句子或單字，重做到剛好 3 頁。
- 用 `pdftoppm -r 60 -png issues/NN/Kid_Globe_News_NN.pdf /tmp/x` 看第 1、2 頁，文字不能超出框、插圖不能破。
- 只新增 `issues/NN/` 和更新根目錄 `index.html`；不要改舊期數，也不要改 `tools/`（除非 build 本身有錯，修好要在回報裡說明）。
- `git add -A && git commit -m "Issue NN (日期)" && git push origin main`。

## 9. 回報
用繁體中文簡短回報：期號、4 則標題（中英）、網址 https://dream9119.github.io/kid-globe-news/issues/NN/ ，以及任何需要家長注意的地方。
