import httpx
from test_flow import play, pytest, state

from app.main import Case, remind


@pytest.mark.parametrize(
    "lang,t,y",
    [
        ("hi", "कल सुबह", "हाँ"),
        ("ta", "நாளை காலை", "ஆம்"),
        ("hinglish", "kal nahi, parso subah", "haan"),
        ("en", "tomorrow morning", "yes"),
    ],
)
def test_languages(lang, t, y):
    d = state()
    play(d, t)
    assert d["lang"] == lang
    assert play(d, y)[1][1]["date"] == (
        "2026-12-26" if lang == "hinglish" else "2026-12-25"
    )
    for text in ["STOP", "stop bhejna band karo", "संदेश बंद करो", "நிறுத்து"]:
        assert play(state(lang=lang), text)[1] == ("opt-out", {})


def test_private(monkeypatch, caplog):
    calls = []

    def capture(*args, **kw):
        calls.append(kw["json"])
        return httpx.Response(200, json={})

    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake")
    monkeypatch.setattr(httpx, "post", capture)
    for t in [
        "Riya Nair",
        "1234567890",
        "22 Park Road",
        "could the courier swing around later",
        "घर 23",
        "Tower B",
        "Kumar could the courier swing around later",
    ]:
        play(state(), t)
    assert len(calls) == 2
    assert all("swing around later" in c["messages"][0]["content"] for c in calls)
    for part in ("Riya", "1234567890", "Park Road", "Kumar", "Tower", "घर"):
        assert part not in str(calls) + caplog.text


def test_reminder():
    c = Case(data=state(), created=0)
    for i in [2000, 2001, 4000, 6000]:
        remind(c, i)
    assert c.data["state"] == "needs_ops"
    assert len([x for x in c.data["events"] if x["kind"] == "bot"]) == 1
