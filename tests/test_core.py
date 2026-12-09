from pathlib import Path

import pytest

from docask.core import DocIndex, answer, read_file, split_into_chunks, tokenize

SAMPLES = Path(__file__).resolve().parents[1] / "sample_docs"


@pytest.fixture(scope="module")
def index():
    return DocIndex.from_folder(SAMPLES)


@pytest.mark.parametrize(
    "question, section, must_contain",
    [
        ("特休要提前幾天申請？", "請假規定", "提前 2 個工作天"),
        ("忘記打卡怎麼辦", "上班時間與打卡", "補卡"),
        ("計程車可以報帳嗎", "費用報帳", "22:00"),
        ("出差住宿上限多少", "出差", "2,500"),
        ("濾芯多久換一次", "濾芯更換", "6 個月"),
        ("保固期外到府要多少錢", "保固與維修", "600 元"),
        ("電腦遺失要找誰", "資訊安全", "分機 205"),
        ("可以退貨嗎", "退換貨", "7 天"),
    ],
)
def test_finds_the_right_section(index, question, section, must_contain):
    result = answer(question, index)
    assert result.mode == "offline"
    assert result.hits[0].chunk.section == section
    assert must_contain in result.text


@pytest.mark.parametrize("question", ["公司的股票代號是多少", "老闆叫什麼名字", "明天會下雨嗎", "年終獎金怎麼發"])
def test_says_not_found_instead_of_guessing(index, question):
    assert answer(question, index).mode == "not_found"


def test_answer_cites_sources(index):
    result = answer("加班費怎麼算", index)
    assert "［1］" in result.text


def test_tokenize_handles_chinese_and_numbers():
    tokens = tokenize("特休 3 天 RO膜")
    assert "特休" in tokens and "3" in tokens and "ro" in tokens


def test_chunks_keep_section_titles():
    chunks = split_into_chunks("a.md", "# 標題\n## 請假\n第一行\n第二行\n## 加班\n第三行")
    assert [c.section for c in chunks] == ["請假", "加班"]


def test_read_txt_in_big5():
    assert read_file("x.txt", "請假規定".encode("big5")) == "請假規定"


class FailingLLM:
    def answer(self, question, hits):
        raise ConnectionError("no network")


def test_falls_back_to_offline_when_ai_fails(index):
    result = answer("出差住宿上限多少", index, llm=FailingLLM())
    assert result.mode == "offline" and "離線模式" in result.note


class EchoLLM:
    def answer(self, question, hits):
        return f"AI:{hits[0].chunk.section}"


def test_uses_ai_when_available(index):
    assert answer("出差住宿上限多少", index, llm=EchoLLM()).text == "AI:出差"
