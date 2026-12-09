# DocAsk 公司文件問答

把公司規章、產品說明丟進來，員工用問的就能找到答案，每個答案都附上出處。

![問答畫面](docs/docask_answer.png)

## 能做什麼

- 上傳 PDF、Word（.docx）、TXT、Markdown，自動切成段落、建立索引
- 用一般口語發問（例如「計程車費可以報帳嗎？」），回答時標出處［1］［2］，可展開看原文
- 文件裡沒有的事會直接說「找不到」，不會亂編
- 兩種模式：
  - **離線模式**（預設，不用任何金鑰、不用花錢）：直接摘錄文件原文
  - **AI 模式**：在 `.env` 填入 Gemini 免費金鑰，由 AI 根據找到的段落整理成完整回答；連線失敗會自動退回離線模式

內建一份虛構公司「青禾生活科技」的員工手冊與產品 FAQ，打開就能試。

## 在 Windows 上執行

1. 先安裝 Python 3.11 以上（https://www.python.org/downloads/ ，安裝時勾選「Add python.exe to PATH」）
2. 雙擊 `啟動DocAsk.bat`
   - 第一次會自動建立環境並安裝套件，大約 2～5 分鐘
   - 完成後瀏覽器會打開 http://localhost:8501
3. （可選）切換成 AI 模式：
   - 到 https://aistudio.google.com/apikey 申請免費金鑰
   - 用記事本打開資料夾裡的 `.env`，在 `GEMINI_API_KEY=` 後面貼上金鑰，存檔後重新啟動

金鑰只放在 `.env`，不會寫進程式，也不會被上傳到 GitHub（已列在 `.gitignore`）。

## 運作方式

1. **切段**：依標題與段落把文件切成約 350 字的段落，保留所屬章節名稱
2. **檢索**：中文以雙字詞、英文數字以整詞建立 BM25 索引，不需要下載任何模型
3. **判斷能不能回答**：分數與關鍵詞覆蓋率太低就回「找不到」
4. **回答**：離線模式摘出最相關的句子；AI 模式把前 3 段交給 Gemini，規定只能根據段落回答並標出處

## 技術

Python、Streamlit、rank-bm25、pypdf、python-docx、Google Gen AI SDK（Gemini）、pytest

## 測試

```
.venv\Scripts\python -m pytest
```

18 項測試涵蓋：找對章節、找不到時不亂答、出處標示、Big5 文字檔、AI 失敗時自動退回離線模式。

## 開發方式

需求規劃、規格與驗收由我負責，程式以 Claude 協作完成。
