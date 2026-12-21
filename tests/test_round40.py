from pathlib import Path
import pytest
from test_flow import state, play

rows = [line.split("\t") for line in Path("eval/round40.tsv").read_text().splitlines()]
assert len(set(t for _, _, t in rows)) == len(rows) == 40


@pytest.mark.parametrize(
    "lang,label,text", rows, ids=[f"{l}-{i+1}-{k}" for i, (l, k, _) in enumerate(rows)]
)
def test_round(lang, label, text, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    d = state(
        {"mark": "ADDRESS_ISSUE", "keep": "CUSTOMER_REFUSED"}.get(
            label, "CUSTOMER_NOT_REACHABLE"
        ),
        lang,
    )
    if label in ("yes", "change"):
        play(d, "tomorrow morning")
    if label == "mark":
        play(d, "Flat 25")
    d["lang"] = lang
    reply, write = play(d, text)
    if label == "opt":
        assert write == ("opt-out", {})
    elif label == "yes":
        assert write and write[0] == "reattempt"
    else:
        assert reply and not write
        if label == "keep":
            assert d["result"] == "date" and d["action"] != "rto"
        elif label == "mark":
            assert d["draft"].get("landmark") and d["result"] == "pincode"
        elif label == "date":
            assert d["draft"].get("date") == "2026-12-25" and d["result"] == "slot"
        else:
            assert (
                label in ("evening", "change")
                and d["state"] == "confirming"
                and d["action"] == "reattempt"
            )
            assert (
                d["draft"]["date"] == "2026-12-25" and d["draft"]["slot"] == "evening"
            )


@pytest.mark.parametrize(
    "phrase", ["Never", "Not", "Don't", "Please", "Cannot", "Won't", "Do not"]
)
def test_mask_context(phrase):
    from app.provider import mask

    s = mask(f"{phrase} send to Riya Nair at 12 Lake Road, +91 9988776655")
    assert phrase in s and not any(
        v in s for v in ("Riya", "Nair", "Lake", "9988", "12")
    )


def test_idle():
    from app.main import idle_seconds

    assert idle_seconds(None, 100) >= 600
    assert idle_seconds(120, 100) <= 20
    assert idle_seconds(95, 100) <= 30


@pytest.mark.parametrize("s", ["haan bhej do", "सही है भेज दो", "ஆமாம்", "👍"])
def test_only_confirming(s):
    d = state()
    assert not play(d, s)[1]
    play(d, "tomorrow morning")
    assert play(d, s)[1][0] == "reattempt"


def test_refusal_interest():
    d = state("CUSTOMER_REFUSED")
    play(d, "Yes I still want it")
    assert d["result"] == "date"
    play(d, "tmrw eve")
    assert d["state"] == "confirming"
