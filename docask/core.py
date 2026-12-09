"""DocAsk 核心：讀文件、切段落、建索引、找出處、產生答案。

不需要任何 API 金鑰就能運作（離線模式）。
有設定 GEMINI_API_KEY 時，會改由 Gemini 根據找到的段落產生答案。
"""
from __future__ import annotations

import io
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from rank_bm25 import BM25Okapi

CJK = r"㐀-䶿一-鿿豈-﫿"
_CJK_RUN = re.compile(f"[{CJK}]+")
_WORD = re.compile(r"[A-Za-z]+|\d+(?:[.,]\d+)?")
_SENT_SPLIT = re.compile(r"(?<=[。！？!?；])|\n+")

# 問句裡常見、但對找答案沒幫助的字
STOP_BIGRAMS = {
    "怎麼", "如何", "什麼", "可以", "請問", "是否", "多少", "哪些", "哪裡", "為什",
    "麼樣", "要怎", "需要", "我要", "我想", "一下", "公司", "的話", "是什", "請你",
}


@dataclass
class Chunk:
    id: int
    source: str
    section: str
    text: str
    tokens: list[str] = field(default_factory=list, repr=False)


@dataclass
class Hit:
    chunk: Chunk
    score: float
    rank: int


@dataclass
class Answer:
    text: str
    hits: list[Hit]
    mode: str  # "offline" | "gemini" | "not_found"
    note: str = ""


def tokenize(text: str) -> list[str]:
    """中文用雙字切分，英文與數字整個保留。不需要下載任何字典或模型。"""
    text = text.lower()
    tokens: list[str] = []
    for run in _CJK_RUN.findall(text):
        if len(run) == 1:
            tokens.append(run)
        else:
            tokens.extend(run[i : i + 2] for i in range(len(run) - 1))
    tokens.extend(_WORD.findall(text))
    return tokens


_PARTICLES = re.compile(r"[嗎呢吧啊呀喔哦？?！!。，,、\s]+")


def query_tokens(question: str) -> list[str]:
    cleaned = _PARTICLES.sub(" ", question)
    return [t for t in tokenize(cleaned) if (t not in STOP_BIGRAMS and len(t) > 1) or t.isdigit()]


# ---------- 讀檔 ----------

def read_file(name: str, data: bytes) -> str:
    suffix = Path(name).suffix.lower()
    if suffix in {".txt", ".md", ".csv"}:
        for enc in ("utf-8-sig", "utf-8", "big5", "cp950"):
            try:
                return data.decode(enc)
            except UnicodeDecodeError:
                continue
        return data.decode("utf-8", errors="ignore")
    if suffix == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        pages = []
        for i, page in enumerate(reader.pages, start=1):
            pages.append(f"## 第 {i} 頁\n\n{page.extract_text() or ''}")
        return "\n\n".join(pages)
    if suffix == ".docx":
        import docx

        document = docx.Document(io.BytesIO(data))
        lines = []
        for p in document.paragraphs:
            style = (p.style.name or "").lower() if p.style is not None else ""
            if style.startswith("heading") and p.text.strip():
                lines.append(f"## {p.text.strip()}")
            else:
                lines.append(p.text)
        return "\n".join(lines)
    raise ValueError(f"不支援的檔案格式：{suffix}（支援 .txt .md .pdf .docx）")


# ---------- 切段 ----------

def split_into_chunks(source: str, text: str, max_chars: int = 350, start_id: int = 0) -> list[Chunk]:
    chunks: list[Chunk] = []
    section = Path(source).stem
    buffer: list[str] = []

    def flush() -> None:
        body = "\n".join(buffer).strip()
        buffer.clear()
        if body:
            chunks.append(Chunk(id=start_id + len(chunks), source=source, section=section, text=body))

    for raw in text.splitlines():
        line = raw.strip()
        heading = re.match(r"^#{1,6}\s+(.*)", line)
        if heading:
            flush()
            section = heading.group(1).strip()
            continue
        if not line or line.startswith(">"):
            continue
        if sum(len(b) for b in buffer) + len(line) > max_chars:
            flush()
        buffer.append(line)
    flush()
    for c in chunks:
        c.tokens = tokenize(f"{c.section} {c.text}")
    return chunks


# ---------- 索引與搜尋 ----------

class DocIndex:
    def __init__(self, chunks: list[Chunk]):
        if not chunks:
            raise ValueError("沒有可以搜尋的內容，請先上傳文件。")
        self.chunks = chunks
        self.bm25 = BM25Okapi([c.tokens for c in chunks])

    @classmethod
    def from_files(cls, files: list[tuple[str, bytes]]) -> "DocIndex":
        chunks: list[Chunk] = []
        for name, data in files:
            chunks.extend(split_into_chunks(name, read_file(name, data), start_id=len(chunks)))
        return cls(chunks)

    @classmethod
    def from_folder(cls, folder: str | Path) -> "DocIndex":
        paths = sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in {".txt", ".md", ".pdf", ".docx"})
        return cls.from_files([(p.name, p.read_bytes()) for p in paths])

    def search(self, question: str, k: int = 3) -> list[Hit]:
        q = query_tokens(question)
        if not q:
            return []
        scores = self.bm25.get_scores(q)
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:k]
        return [Hit(self.chunks[i], float(scores[i]), rank) for rank, i in enumerate(order, start=1) if scores[i] > 0]


def _coverage(question: str, hit: Hit) -> float:
    """問題的關鍵詞有多少比例出現在這個段落裡（0~1）。"""
    q = set(query_tokens(question))
    if not q:
        return 0.0
    return len(q & set(hit.chunk.tokens)) / len(q)


def is_answerable(question: str, hits: list[Hit], min_score: float = 2.0, min_coverage: float = 0.3) -> bool:
    if not hits:
        return False
    top = hits[0]
    return top.score >= min_score and _coverage(question, top) >= min_coverage


# ---------- 產生答案 ----------

def extractive_answer(question: str, hits: list[Hit], max_sentences: int = 3) -> str:
    """離線模式：從找到的段落挑出最相關的句子，原文照抄並標出處。"""
    q = set(query_tokens(question))
    scored: list[tuple[float, int, int, str]] = []
    top_score = hits[0].score
    for hit in hits:
        # 排名較後、分數差很多的段落不拿來湊答案
        if hit.rank > 1 and hit.score < 0.6 * top_score:
            continue
        for order, sentence in enumerate(s.strip() for s in _SENT_SPLIT.split(hit.chunk.text)):
            if len(sentence) < 4:
                continue
            overlap = len(q & set(tokenize(sentence)))
            if overlap >= (1 if hit.rank == 1 else 2):
                # 排名越前面的段落加權越高
                scored.append((overlap + 1.0 / hit.rank, hit.rank, order, sentence))
    if not scored:
        return hits[0].chunk.text
    best = sorted(scored, key=lambda x: x[0], reverse=True)[:max_sentences]
    best.sort(key=lambda x: (x[1], x[2]))
    return "\n".join(f"- {s}［{rank}］" for _, rank, _, s in best)


def answer(question: str, index: DocIndex, llm=None, k: int = 3) -> Answer:
    hits = index.search(question, k=k)
    # AI 模式門檻放寬：讓模型自己判斷段落裡有沒有答案
    strict = llm is None
    if not is_answerable(question, hits, min_score=2.0 if strict else 1.0, min_coverage=0.3 if strict else 0.15):
        return Answer(
            text="文件中找不到這個問題的答案。可以換個說法再問，或直接詢問負責的單位。",
            hits=hits,
            mode="not_found",
        )
    if llm is not None:
        try:
            return Answer(text=llm.answer(question, hits), hits=hits, mode="gemini")
        except Exception as exc:  # 網路或金鑰問題時退回離線模式
            return Answer(
                text=extractive_answer(question, hits),
                hits=hits,
                mode="offline",
                note=f"AI 模式暫時無法使用，已改用離線模式（{type(exc).__name__}）。",
            )
    return Answer(text=extractive_answer(question, hits), hits=hits, mode="offline")
