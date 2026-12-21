from pathlib import Path
from test_flow import play, state, pytest

reasons = dict(
    miss="CUSTOMER_NOT_REACHABLE",
    addr="ADDRESS_ISSUE",
    ref="CUSTOMER_REFUSED",
    cod="COD_NOT_READY",
    future="FUTURE_DELIVERY_REQUESTED",
)
cases = [
    (lang, reasons[r], label, t)
    for r, label, *texts in (
        s.split("\t") for s in Path("eval/rubric.tsv").read_text().splitlines()
    )
    for lang, t in zip(["en", "hi", "hinglish", "ta"], texts)
]
assert len({x[-1] for x in cases}) == 100


@pytest.mark.parametrize(
    "lang,r,label,t",
    cases,
    ids=[f"{n}-{lang}-{label}" for n, (lang, r, label, t) in enumerate(cases)],
)
def test_rubric(lang, r, label, t, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    d = state(r, lang)
    ans, w = play(d, t)
    if label == "opt":
        assert w == ("opt-out", {})
        return
    assert ans and w is None
    if label in ("pincode", "line1", "date", "clarify"):
        assert (
            d["result"] == ("redirect" if label == "clarify" else label)
            and d["state"] == "collecting"
        )
        return
    assert d["state"] == "confirming"
    w = play(d, "yes")[1]
    if label in ("behind", "beside", "opposite"):
        assert (
            w[0] == "address"
            and w[1]["pincode"] == "411021"
            and w[1]["landmark"]
            and w[1]["line1"].endswith(("91", "92", "93"))
        )
    elif label in ("prepaid", "rto"):
        assert w[0] == ("payment-mode" if label == "prepaid" else label)
    else:
        assert (
            w[0] == "reattempt"
            and w[1]["slot"] == label
            and w[1]["date"] == "2026-12-25"
        )


def test_address_progress():
    d = state("ADDRESS_ISSUE")
    for text, field in [
        ("Flat 71", "landmark"),
        ("opposite city hospital", "pincode"),
        ("411021", "confirm"),
    ]:
        assert play(d, text)[1] is None
        assert d["result"] == field
    assert play(d, "yes")[1] == (
        "address",
        dict(
            line1="Flat 71",
            landmark="opposite city hospital",
            pincode="411021",
            city="Pune",
        ),
    )


@pytest.mark.parametrize(
    "text",
    ["cancel kar do nahi chahiye", "நான் ஆர்டர் பண்ணவே இல்லை", "I never ordered this"],
)
def test_decline(text):
    d = state()
    assert play(d, text)[1] is None and d["state"] == "confirming"
    assert play(d, "yes")[1][0] == "rto"


def test_absent():
    d = state()
    assert play(d, "I will not be home tomorrow")[1] is None
    assert d["result"] == "date" and not d["draft"]


@pytest.mark.parametrize(
    "text,pii",
    [
        ("please leave with my neighbour ayesha khan", "ayesha"),
        ("could rohan collect it instead", "rohan"),
        ("care of meera, blue chawl behind bazaar", "meera"),
        ("c/o ranjit, mezzanine above lotus bakery", "lotus"),
        ("मेरे भाई मनोज को देना", "मनोज"),
        ("என் நண்பர் குமார் வாங்குவார்", "குமார்"),
        ("ask sneha to collect it", "sneha"),
    ],
)
def test_private(monkeypatch, text, pii):
    from app.provider import extract, mask
    import httpx

    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: pytest.fail("external call"))
    d = state()
    assert pii not in mask(text)
    assert extract(text, d) is None and d.get("privacy_hold")
    if "behind" not in text:
        assert play(d, text)[1] is None and d["state"] == "needs_ops"


def test_desk_prices(monkeypatch):
    from types import SimpleNamespace
    from app.main import attention
    from app.metrics import summary

    d = state()
    d.update(state="needs_ops", reminded=1)
    assert "No reply" in attention(d)
    d.update(write="pending")
    assert "pending" in attention(d)
    d.update(
        write="ok",
        finished=120,
        state="resolved",
        outcome="address",
        input_tokens=1000,
        output_tokens=500,
        events=[dict(kind="bot")],
    )
    cases = [SimpleNamespace(data=d, created=0)]
    for k, v in zip(
        ("INPUT_INR_PER_M", "OUTPUT_INR_PER_M", "MESSAGE_INR"), ("100", "200", "0.3")
    ):
        monkeypatch.setenv(k, v)
    assert summary(cases)["Est. production / rescue"] == "₹0.50"
    assert summary(cases)["Median to resolve"] == "2.0 min"
    monkeypatch.setenv("MESSAGE_INR", "invalid")
    assert summary(cases)["Est. production / rescue"] == "—"


def test_brand_examples():
    from app.flow import opening

    def start(brand, lang):
        return opening(
            dict(
                customer=dict(preferred_language=lang),
                reason_code="COD_NOT_READY",
                brand=brand,
                address=dict(city="Pune"),
            )
        )

    warm, a = start("Mango Demo", "en")
    neutral, b = start("Lotus Demo", "en")
    assert a != b and "online" in a and "online" not in b
    assert warm["tone"] != neutral["tone"]
    assert start("Mango Demo", "ta")[0]["lang"] == "en"
    assert start("Lotus Demo", "hi")[0]["lang"] == "ta"
    assert play(neutral, "pay online")[1] is None and neutral["state"] == "needs_ops"
    assert play(warm, "pay online")[1] is None and warm["state"] == "confirming"
    assert play(neutral, "STOP")[1][0] == "opt-out"


@pytest.mark.parametrize(
    "approval", ["ஆமாம்", "👍", "haan bhej do", "सही है भेज दो", "yes"]
)
def test_repeat_after_resolution(approval):
    d = state()
    play(d, "tomorrow morning")
    assert play(d, approval)[1][0] == "reattempt"
    d.update(state="resolved", outcome="reattempt")
    assert play(d, approval) == ("", None)
    assert d["state"] == "resolved"


def test_cost_breakdown(monkeypatch):
    from types import SimpleNamespace
    from app.metrics import summary

    for k in ("INPUT_INR_PER_M", "OUTPUT_INR_PER_M", "MESSAGE_INR", "PILOT_SPEND_INR"):
        monkeypatch.delenv(k, raising=False)

    def event(kind, t):
        return dict(kind=kind, at=t)

    d = state()
    d.update(
        input_tokens=1000000,
        output_tokens=1000000,
        outcome="address",
        events=[event("bot", 1), event("customer", 2)]
        + [event("bot", 3)] * 1001
        + [event("ops", 90000), event("customer", 3000000), event("bot", 3000001)],
    )
    costs = {}
    result = summary([SimpleNamespace(data=d, created=0)], costs)
    assert result["Actual pilot cost"] == "₹0.00"
    assert costs["billable"] == 3 and costs["free"] == 1001
    assert result["Est. production / rescue"] == "₹161.77"
    monkeypatch.setenv("PILOT_SPEND_INR", "2.5")
    assert summary([])["Actual pilot cost"] == "₹2.50"
    assert summary([])["Est. production / rescue"] == "—"
