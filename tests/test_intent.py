import json
import httpx
import pytest
from test_flow import play, state


@pytest.mark.parametrize(
    "s",
    [
        "I will not be home tomorrow",
        "can't pay online",
        "don't stop messaging me",
        "stop that delivery tomorrow evening",
        "Should I stop?",
        "please cancel and try again",
        "I want a return or a new address",
        "tomorrow morning or evening",
        "tomorrow or day after tomorrow",
        "no online payment",
        "don't want to pay online",
        "I didn't refuse the parcel",
        "cancel or change my address",
        "stop delivery",
    ],
)
def test_uncertain(s):
    d = state()
    answer, write = play(d, s)
    assert answer and not write and not d["action"] and d["state"] == "collecting"
    assert not play(d, "yes")[1]


@pytest.mark.parametrize(
    "s", ["STOP", "stop messaging me", "message mat bhejo", "please stop texting me"]
)
def test_clear_stop(s):
    assert play(state(), s)[1] == ("opt-out", {})


@pytest.mark.parametrize(
    "s",
    [
        "I refused because I was busy, send it again",
        "refused because I had no cash, please retry tomorrow",
        "I refused because the box looked damaged, send again",
    ],
)
def test_previous(s):
    d = state()
    play(d, s)
    assert d["action"] == "reattempt"


@pytest.mark.parametrize(
    "s", ["yes but later", "yes, change it", "yes if possible", "yes?"]
)
def test_qualified(s):
    d = state()
    play(d, "return it")
    assert not play(d, s)[1]
    assert not play(d, "yes")[1]


def test_date_correction():
    d = state()
    play(d, "tomorrow evening")
    assert play(d, "no, day after")[1] is None
    assert play(d, "yes")[1][1]["date"] == "2026-12-26"


def test_model_redaction_and_consent(monkeypatch):
    calls = []

    def fake(*args, **kw):
        assert (
            args[0]
            == "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent"
        )
        assert kw["headers"]["x-goog-api-key"] == "test"
        config = kw["json"]["generationConfig"]
        assert config["responseMimeType"] == "application/json"
        assert "intent" in config["responseJsonSchema"]["required"]
        calls.append(kw["json"]["contents"][0]["parts"][0]["text"])
        guess = dict(
            intent="reattempt",
            date_expression="tomorrow",
            slot="morning",
            wants_prepaid=False,
            abusive=False,
            off_topic=False,
        )
        return httpx.Response(
            200,
            json=dict(
                usageMetadata=dict(
                    promptTokenCount=16, candidatesTokenCount=5, thoughtsTokenCount=2
                ),
                candidates=[
                    dict(
                        finishReason="STOP",
                        content=dict(parts=[dict(text=json.dumps(guess))]),
                    )
                ],
            ),
        )

    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(httpx, "post", fake)
    d = state()
    assert not play(
        d,
        "I am Riya Nair, +91 99999 99999, 16 Lake Road, Pune. Could the courier swing by at sunrise instead?",
    )[1]
    assert (d["input_tokens"], d["output_tokens"]) == (16, 7)
    assert calls and "sunrise" in calls[0].lower()
    for x in ["riya", "nair", "999", "16", "lake", "pune"]:
        assert x not in calls[0].lower()
    assert d["state"] == "confirming"
    assert play(d, "yes")[1][0] == "reattempt"


@pytest.mark.parametrize(
    "text,private",
    [
        ("My name is arun raj, could you swing round a little later?", ["arun", "raj"]),
        (
            "मेरा नाम राज शर्मा है, कुछ देर के बाद आ सकते हैं? घर २० गली बाग",
            ["राज", "शर्मा", "२०", "बाग"],
        ),
        (
            "என் பெயர் ரவி, கொஞ்சம் தாமதமாக வர முடியுமா? 22 கோவில் தெரு",
            ["ரவி", "22", "கோவில்"],
        ),
        (
            "mera naam priya hai, thoda late aa sakte ho? 42 green avenue",
            ["priya", "green", "42"],
        ),
    ],
)
def test_mask_keeps_request(text, private):
    from app.provider import mask

    result = mask(text)
    assert result and all(x not in result.lower() for x in private)


@pytest.mark.parametrize(
    "text",
    [
        "cancel or deliver it",
        "I want the order but cancel it",
        "Don't return it, I want it",
        "don't stop sending messages",
        "I said stop messaging me yesterday but now continue",
        "pay cash or online",
        "I don't want to cancel",
        "cancel or keep it",
        "I won't be at home tomorrow, can you come day after instead?",
        "I am not available tomorrow evening",
        "no, don't return it",
    ],
)
def test_no_rto_on_conflicts(text):
    d = state()
    answer, write = play(d, text)
    assert answer and not write and d["action"] not in ("rto", "payment-mode")
    assert not play(d, "yes")[1]


@pytest.mark.parametrize(
    "text",
    [
        "yes please do",
        "Yes, that's correct",
        "Yep, that works for me",
        "okay please book it",
        "Haan bilkul",
        "yes,please proceed",
    ],
)
def test_confirm_phrases(text):
    d = state()
    play(d, "pay online")
    assert play(d, text)[1] == ("payment-mode", {"mode": "prepaid"})


def test_past_payment_issue():
    d = state()
    play(
        d,
        "I refused because I couldn't pay online yesterday, please deliver again tomorrow morning",
    )
    assert d["action"] == "reattempt" and d["state"] == "confirming"


@pytest.mark.parametrize(
    "text",
    [
        "stop messaging me or send another reminder",
        "what happens if I stop messaging me",
        "he said 'stop messaging me' to them",
        "she told me to stop messaging her",
        "How do I stop messaging you?",
        "I don't want you to stop messaging me",
    ],
)
def test_reported_stop(text):
    d = state()
    assert not play(d, text)[1]
    assert d["state"] == "collecting"


def test_pii_in_lowercase():
    from app.provider import mask, private_terms

    d = state()
    d["private_terms"] = private_terms(
        {
            "customer": {"name": "Neha Khan"},
            "address": {"city": "Mumbai", "line1": "Hillside Arcade"},
        }
    )
    safe = mask(
        "neha khan here from hillside arcade mumbai, could you try much later?", d
    )
    assert "much later" in safe and all(
        x not in safe for x in "neha khan hillside arcade mumbai".split()
    )
    assert "anjali" not in mask("I'm anjali, can you come later?", d)


def test_visit_not_optout():
    d = state()
    assert not play(d, "stop by tomorrow evening")[1]
    assert d["action"] == "reattempt" and d["state"] == "confirming"
