from datetime import date

import pytest

from app.flow import opening, turn


class API:
    def request(self, path):
        return {"serviceable": not path.endswith("999999")}


def state(reason="CUSTOMER_NOT_REACHABLE", lang="en"):
    return opening(
        dict(
            reason_code=reason,
            customer=dict(preferred_language=lang),
            brand="Test",
            address=dict(city="Pune"),
        )
    )[0]


def play(d, t):
    return turn(d, t, API(), date(2026, 12, 24))


@pytest.mark.parametrize(
    "request_text,action",
    [
        ("tomorrow evening", "reattempt"),
        ("cancel", "rto"),
        ("pay online", "payment-mode"),
        ("Flat 1, near Park, 411021", "address"),
    ],
)
def test_confirm(request_text, action):
    d = state()
    assert not play(d, request_text)[1]
    assert d["state"] == "confirming"
    assert play(d, "yes")[1][0] == action
    assert not play(d, "yes")[1]


def test_change():
    d = state()
    for t in (
        "tomorrow evening",
        "no",
        "yes",
        "sunday morning",
        "monday afternoon",
        "yes",
    ):
        assert not play(d, t)[1]
    assert d["state"] == "collecting"


def test_pin():
    d = state("ADDRESS_ISSUE")
    for t in ("Flat 2", "near Park", "41102", "999999", "411021"):
        play(d, t)
    assert play(d, "yes")[1][1]["landmark"] == "Park"


@pytest.mark.parametrize(
    "lang,yes,when,addr,pay,no",
    [
        (
            "en",
            "yes",
            "tomorrow evening",
            "Flat 2, near Bank, 411021",
            "pay online",
            "no",
        ),
        (
            "hinglish",
            "haan",
            "kal shaam",
            "Flat 2, Bank ke paas, 411021",
            "UPI bhej do",
            "nahi",
        ),
        ("hi", "हाँ", "कल शाम", "Flat 2, Bank के पास, 411021", "ऑनलाइन", "नहीं"),
        ("ta", "ஆம்", "நாளை மாலை", "Flat 2, Bank அருகில், 411021", "ஆன்லைன்", "இல்லை"),
    ],
)
def test_reason_matrix(lang, yes, when, addr, pay, no):
    for reason, request, action in [
        ("CUSTOMER_REFUSED", no, "rto"),
        ("COD_NOT_READY", pay, "payment-mode"),
        ("ADDRESS_ISSUE", addr, "address"),
        ("CUSTOMER_NOT_REACHABLE", when, "reattempt"),
        ("FUTURE_DELIVERY_REQUESTED", when, "reattempt"),
    ]:
        d = state(reason, lang)
        assert play(d, request)[1] is None
        assert d["state"] == "confirming"
        assert play(d, yes)[1][0] == action


def test_policy():
    d = state()
    d["actions"] = ["address"]
    assert not play(d, "online")[1] and d["state"] == "needs_ops"


def test_sunday_and_boundary():
    from app.rules import options

    assert options(date(2026, 12, 25)) == ["2026-12-25", "2026-12-26", "2026-12-28"]
    assert options(date(2026, 12, 27)) == ["2026-12-28", "2026-12-29", "2026-12-30"]
