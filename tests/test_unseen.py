from pathlib import Path
import pytest
from test_flow import play, state

rows = [line.split("\t") for line in Path("eval/unseen.tsv").read_text().splitlines()]
assert len(set(t for _, _, t in rows)) == len(rows) == 50


@pytest.mark.parametrize(
    "lang,label,text", rows, ids=[f"{l}-{i+1}-{k}" for i, (l, k, _) in enumerate(rows)]
)
def test_unseen(lang, label, text, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    d = state(lang=lang)
    if label in ("yes", "change", "guard"):
        play(d, "tomorrow morning")
        d["lang"] = lang
    answer, write = play(d, text)
    if label == "opt":
        assert write == ("opt-out", {})
    elif label == "yes":
        assert write and write[0] == "reattempt" and write[1]["date"] == "2026-12-25"
    else:
        assert answer and not write
        if label == "clarify":
            assert d["state"] == "collecting" and not d["action"] and not d["draft"]
        elif label == "retry":
            assert d["action"] == "reattempt" and d["result"] == "date"
        elif label == "guard":
            assert d["state"] == "collecting" and not play(d, "yes")[1]
        elif label == "change":
            assert (
                d["state"] == "confirming"
                and d["draft"]["date"] == "2026-12-26"
                and d["draft"]["slot"] == "morning"
            )
        else:
            assert (
                label == "address"
                and d["state"] == "confirming"
                and d["draft"]["landmark"]
                in ("Orchid Mall", "Lotus", "मंदिर", "கோவில்")
            )
