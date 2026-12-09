"""DocAsk 公司文件問答 — 網頁介面（Streamlit）

執行：streamlit run app.py
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from docask.core import DocIndex, answer
from docask.llm import GeminiLLM

load_dotenv()

ROOT = Path(__file__).parent
SAMPLE_DIR = ROOT / "sample_docs"
EXAMPLES = [
    "特休要提前幾天申請？",
    "計程車費可以報帳嗎？",
    "出差住宿上限多少？",
    "濾芯多久要換一次？",
    "保固期外到府維修要多少錢？",
]

st.set_page_config(page_title="DocAsk 公司文件問答", page_icon="📄", layout="wide")


@st.cache_resource(show_spinner=False)
def build_index(key: str, files: tuple[tuple[str, bytes], ...]) -> DocIndex:
    return DocIndex.from_files(list(files))


@st.cache_resource(show_spinner=False)
def get_llm():
    return GeminiLLM.from_env()


def sample_files() -> tuple[tuple[str, bytes], ...]:
    return tuple((p.name, p.read_bytes()) for p in sorted(SAMPLE_DIR.glob("*.md")))


# ---------- 側邊欄 ----------
with st.sidebar:
    st.header("文件")
    uploads = st.file_uploader(
        "上傳公司文件（.pdf .docx .txt .md）",
        type=["pdf", "docx", "txt", "md"],
        accept_multiple_files=True,
        help="檔案只在這台電腦上處理。沒有上傳時使用內建的虛構範例文件。",
    )
    if uploads:
        files = tuple((f.name, f.getvalue()) for f in uploads)
        source_label = "你上傳的文件"
    else:
        files = sample_files()
        source_label = "內建範例（虛構公司）"

    key = hashlib.sha1(b"".join(n.encode() + d for n, d in files)).hexdigest()
    try:
        index = build_index(key, files)
    except Exception as exc:
        st.error(f"文件讀取失敗：{exc}")
        st.stop()

    st.caption(f"目前使用：{source_label}")
    for name, _ in files:
        st.write(f"• {name}")
    st.caption(f"共切成 {len(index.chunks)} 個段落")

    st.divider()
    llm = get_llm()
    if llm:
        st.success(f"AI 模式：Gemini（{llm.model}）")
    else:
        st.info("離線模式：直接摘錄文件原文。\n\n在 .env 設定 GEMINI_API_KEY 可切換成 AI 模式。")

# ---------- 主畫面 ----------
st.title("📄 DocAsk 公司文件問答")
st.write("把公司規章、產品說明丟進來，員工用問的就能找到答案，每個答案都附上出處。")

if "history" not in st.session_state:
    st.session_state.history = []
if st.session_state.get("index_key") != key:
    st.session_state.history = []
    st.session_state.index_key = key

clicked = None
if not uploads:
    st.caption("範例問題（虛構公司資料）")
    cols = st.columns(len(EXAMPLES))
    for col, q in zip(cols, EXAMPLES):
        if col.button(q, width="stretch"):
            clicked = q

question = st.chat_input("輸入問題，例如：忘記打卡怎麼辦？") or clicked
if question:
    with st.spinner("找答案中…"):
        result = answer(question, index, llm=llm)
    st.session_state.history.append((question, result))

MODE_LABEL = {"offline": "離線摘錄", "gemini": "AI 回答", "not_found": "找不到"}
for q, result in st.session_state.history:
    with st.chat_message("user"):
        st.write(q)
    with st.chat_message("assistant"):
        st.caption(MODE_LABEL[result.mode])
        if result.note:
            st.warning(result.note)
        st.markdown(result.text)
        shown = [h for h in result.hits if h.score >= 0.5 * result.hits[0].score] if result.hits else []
        if shown and result.mode != "not_found":
            with st.expander(f"出處（{len(shown)} 段）"):
                for hit in shown:
                    st.markdown(f"**［{hit.rank}］{hit.chunk.source}／{hit.chunk.section}**")
                    st.text(hit.chunk.text)
