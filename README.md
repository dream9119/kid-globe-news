# Kid Globe News

給台灣小一、小二孩子的英文世界新聞，每週一出刊。

網站：https://dream9119.github.io/kid-globe-news/

- 點任何英文字：中文、KK 音標、發音
- 每句可以聽、聽三次、🎤 跟讀（Chrome / Edge / iPad、iPhone Safari）
- 互動練習：連連看、找單字、Yes or No、寫句子
- 每期都有 A4 PDF（閱讀頁、活動頁、單字表）
- 每則新聞附原文連結
- 可以安裝到手機、平板、電腦桌面（PWA），看過的期數離線也能打開

## 結構
```
index.html                 歷期目錄（自動產生）
issues/NN/issue.json       每期內容（唯一要寫的檔案）
issues/NN/index.html       互動網頁（自動產生）
issues/NN/Kid_Globe_News_NN.pdf
tools/build.py             產生器
tools/web.tpl.html  tools/archive.tpl.html  tools/print.css  tools/fonts/
WEEKLY.md                  每週出刊流程
manifest.webmanifest  sw.js  icons/   安裝到桌面用的設定、離線快取、圖示
```

## 手動產生
```bash
python3 tools/build.py          # 全部重建
python3 tools/build.py 03       # 只建第 3 期 + 目錄
python3 tools/build.py --check  # 檢查內容檔
```
需要 Python 3 和 Google Chrome / Chromium（或 Playwright）來輸出 PDF。

字型 Fredoka、Nunito 採 SIL Open Font License，放在 fonts/（網頁用）和 tools/fonts/（PDF 用），不從 Google 載入。
