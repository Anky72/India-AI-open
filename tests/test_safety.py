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

    monkeypatch.setenv("GEMINI_API_KEY", "fake")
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
    assert all(
        "swing around later" in c["contents"][0]["parts"][0]["text"] for c in calls
    )
    for part in ("Riya", "1234567890", "Park Road", "Kumar", "Tower", "घर"):
        assert part not in str(calls) + caplog.text


def test_reminder():
    c = Case(data=state(), created=0)
    for i in [2000, 2001, 4000, 6000]:
        remind(c, i)
    assert c.data["state"] == "needs_ops"
    assert len([x for x in c.data["events"] if x["kind"] == "bot"]) == 1


@pytest.mark.parametrize(
    "failure", ["timeout", "quota", "auth", "blocked", "invalid", "injected", "empty"]
)
def test_gemini_fails_closed(monkeypatch, failure, caplog):
    calls = []

    def fake(*args, **kwargs):
        calls.append(True)
        if failure == "timeout":
            raise httpx.ReadTimeout("timeout")
        if failure in ("quota", "auth"):
            return httpx.Response(429 if failure == "quota" else 403)
        if failure == "empty":
            return httpx.Response(200, json={"candidates": []})
        text = '{"intent":"rto","date_expression":null,"slot":null,"wants_prepaid":false,"abusive":false,"off_topic":false}'
        if failure == "injected":
            text = text[:-1] + ',"confirmed":true}'
        if failure == "invalid":
            text = "this is not JSON"
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "finishReason": "SAFETY" if failure == "blocked" else "STOP",
                        "content": {"parts": [{"text": text}]},
                    }
                ]
            },
        )

    monkeypatch.setattr(httpx, "post", fake)
    monkeypatch.setenv("GEMINI_API_KEY", "private-test-key")
    d = state()
    assert not play(d, "could the courier swing round a bit later")[1]
    assert calls == [True] and d["state"] == "collecting" and not d["action"]
    assert not play(d, "yes")[1]
    assert "private-test-key" not in caplog.text


def test_gemini_no_key_or_clear_intent(monkeypatch):
    monkeypatch.setattr(
        httpx, "post", lambda *a, **kw: pytest.fail("unexpected model call")
    )
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert not play(state(), "could the courier swing round a bit later")[1]
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    d = state()
    play(d, "tomorrow morning")
    assert play(d, "yes")[1][0] == "reattempt"
    assert play(state(), "STOP")[1][0] == "opt-out"


def test_gemini_diagnostics_exclude_payload(monkeypatch, caplog):
    from app.provider import extract

    monkeypatch.setenv("GEMINI_API_KEY", "private-test-key")
    monkeypatch.setattr(
        httpx,
        "post",
        lambda *a, **kw: httpx.Response(
            400,
            json={
                "error": {
                    "message": "private-text",
                    "details": [{"reason": "API_KEY_INVALID"}],
                }
            },
        ),
    )
    assert extract("please switch to digital", {}) is None
    assert "400" in caplog.text and "API_KEY_INVALID" in caplog.text
    assert all(
        x not in caplog.text for x in ["private-text", "private-test-key", "digital"]
    )
