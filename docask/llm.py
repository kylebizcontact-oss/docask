"""AI 模式：用 Google Gemini 根據找到的段落回答。

金鑰只從環境變數 GEMINI_API_KEY 讀取（放在 .env），不寫在程式裡，也不會印出來。
"""
from __future__ import annotations

import os

from .core import Hit

DEFAULT_MODEL = "gemini-3.1-flash-lite"  # Gemini API 免費方案可用的穩定版模型

SYSTEM_PROMPT = """你是公司內部文件助理。
規則：
1. 只能根據使用者提供的「文件段落」回答，不可以自己補充段落裡沒有的資訊。
2. 用繁體中文，先給結論，再列出必要的條件或步驟。
3. 每個重點後面標註出處編號，例如［1］、［2］。
4. 段落裡找不到答案時，只回答：「文件中沒有提到這件事。」並在段落有寫聯絡窗口時，告訴使用者該問誰。"""


def build_prompt(question: str, hits: list[Hit]) -> str:
    passages = "\n\n".join(
        f"［{h.rank}］來源：{h.chunk.source}／{h.chunk.section}\n{h.chunk.text}" for h in hits
    )
    return f"文件段落：\n{passages}\n\n問題：{question}"


class GeminiLLM:
    def __init__(self, api_key: str, model: str | None = None):
        from google import genai

        self.model = model or DEFAULT_MODEL
        self._client = genai.Client(api_key=api_key)

    @classmethod
    def from_env(cls) -> "GeminiLLM | None":
        key = os.getenv("GEMINI_API_KEY", "").strip()
        if not key:
            return None
        return cls(api_key=key, model=os.getenv("GEMINI_MODEL", "").strip() or None)

    def answer(self, question: str, hits: list[Hit]) -> str:
        from google.genai import types

        response = self._client.models.generate_content(
            model=self.model,
            contents=build_prompt(question, hits),
            config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT, temperature=0.2),
        )
        text = (response.text or "").strip()
        if not text:
            raise RuntimeError("Gemini 沒有回傳內容")
        return text
