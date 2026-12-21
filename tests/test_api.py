from concurrent.futures import ThreadPoolExecutor

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app import main as m
from app.db import Base, sessionmaker


@pytest.fixture
def client(tmp_path, monkeypatch):
    engine = create_engine("sqlite:///" + str(tmp_path / "test.db"))
    Base.metadata.create_all(engine)
    monkeypatch.setattr(m, "Session", sessionmaker(engine, expire_on_commit=False))
    for k, v in dict(
        APP_KEY=Fernet.generate_key().decode(),
        OPS_PASSWORD="test",
        JOBS="false",
        ENABLE_EVAL_HOOKS="true",
        TMS_API_KEY="dummy",
    ).items():
        monkeypatch.setenv(k, v)

    class Fake:
        writes = []

        def __init__(self, key, *a):
            assert key == "dummy"

        def lookup(self, awb):
            return dict(
                awb=awb,
                ndr_id=awb,
                brand="Test",
                customer=dict(phone="test", preferred_language="en"),
                reason_code="CUSTOMER_REFUSED",
                address=dict(city="Delhi"),
            )

        def request(self, path, *args):
            if path == "sandbox/ndr":
                return self.lookup("demo")
            self.writes.append(path)
            return {}

    monkeypatch.setattr(m, "TMS", Fake)
    with TestClient(m.app) as c:
        yield c, Fake.writes


def test_takeover(client):
    c, w = client
    assert c.get("/api/ops").status_code == 401
    c.headers["Authorization"] = "Bearer test"
    id = c.post("/api/demo", json=dict(reason="ADDRESS_ISSUE", language="en")).json()[
        "conversation_id"
    ]
    path = "/api/ops/" + id + "/"
    chat = "/api/chat/" + id

    def act(a):
        assert c.post(path + a, json=dict(text="Hello")).is_success

    act("take")
    assert c.post(chat, json=dict(text="cancel")).json()["messages"] == []
    act("send")
    assert c.get(chat).json()["events"][-1]["value"] == "Hello"
    act("release")
    assert c.post(chat, json=dict(text="cancel")).json()["messages"]
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda _: c.post(chat, json=dict(text="yes")), range(2)))
    assert w == ["shipments/demo/rto"]
    assert c.get("/api/ops").json()["metrics"]["Resolved"] == "100.0%"


def test_stop(client):
    c, w = client
    base = "/api/eval/conversations"

    def start(awb):
        return c.post(base, json=dict(awb=awb, tms_api_key="dummy")).json()

    id = start("A")["conversation_id"]
    for i in (1, 0):
        assert (
            len(
                c.post(base + "/" + id + "/messages", json={"text": "STOP"}).json()[
                    "messages"
                ]
            )
            == i
        )
    assert start("B")["messages"] == []
    assert w == ["shipments/A/opt-out"]


def test_ingest_and_reminder(client, monkeypatch):
    c, w = client
    monkeypatch.setenv("OUTREACH_LIMIT", "2")
    monkeypatch.setenv("REMINDER_MINUTES", "0")
    api = m.TMS("dummy")
    for awb in ("A", "A", "B", "C"):
        m.ingest(api.lookup(awb), "dummy")
    c.headers["Authorization"] = "Bearer test"
    rows = c.get("/api/ops").json()["cases"]
    assert len(rows) == 2
    path = "/api/ops/" + rows[0]["id"]
    c.post(path + "/take", json=dict(text="take"))
    for _ in range(3):
        m.maintenance()
    assert len(c.get(path).json()["events"]) == 3
    d = c.get("/api/ops/" + rows[1]["id"]).json()
    assert d["state"] == "needs_ops"
    assert sum(x["kind"] == "reminder" for x in d["events"]) == 1
    assert not w


def test_fresh_eval_shared_effects(client):
    c, w = client
    base = "/api/eval/conversations"

    def start():
        return c.post(base, json=dict(awb="same", tms_api_key="dummy")).json()

    def say(a, t):
        return c.post(
            base + "/" + a["conversation_id"] + "/messages", json={"text": t}
        ).json()["messages"]

    a = start()
    say(a, "pay online")
    b = start()
    assert a["conversation_id"] != b["conversation_id"]
    assert b["messages"] == a["messages"]
    say(b, "yes")
    assert not w
    say(a, "yes")
    say(b, "prepaid")
    say(b, "yes")
    assert w == ["shipments/same/payment-mode"]
    say(b, "STOP")
    muted = start()
    assert muted["conversation_id"] != b["conversation_id"] and muted["messages"] == []
    assert say(a, "cancel") == []
    assert w == ["shipments/same/payment-mode", "shipments/same/opt-out"]


def test_parallel_replay_schedule(client):
    from app.rules import options, today

    c, w = client
    base = "/api/eval/conversations"

    def schedule(_):
        thread = c.post(base, json=dict(awb="order", tms_api_key="dummy")).json()
        path = base + "/" + thread["conversation_id"] + "/messages"
        for text in (options(today())[1] + " morning", "yes"):
            assert c.post(path, json={"text": text}).json()["messages"]
        return thread["conversation_id"]

    with ThreadPoolExecutor(2) as pool:
        assert len(set(pool.map(schedule, range(2)))) == 2
    assert w == ["shipments/order/reattempt"]


def test_skip_idle_and_wake_on_commit(client, monkeypatch):
    monkeypatch.setattr(m, "next_check", 0)
    monkeypatch.setenv("REMINDER_MINUTES", "0")
    m.scheduled_maintenance()
    assert m.next_check > m.time.monotonic() + 600
    with monkeypatch.context() as patch:
        patch.setattr(m, "Session", lambda: pytest.fail("idle DB query"))
        m.scheduled_maintenance()
    id = m.start(m.TMS("dummy").lookup("fresh"), "dummy")["conversation_id"]
    m.scheduled_maintenance()
    with m.Session() as db:
        assert "reminded" in m.getcase(db, id).data


@pytest.mark.parametrize(
    "finish,path",
    [
        ("1", "reattempt"),
        ("2", "rto"),
        ("9", "opt-out"),
        ("end", None),
        ("silent", None),
        ("reply", None),
        ("take", None),
    ],
)
def test_simulated_call(client, finish, path):
    c, w = client
    c.headers["Authorization"] = "Bearer test"
    id = c.post(
        "/api/demo", json=dict(reason="CUSTOMER_REFUSED", language="en", simulate=True)
    ).json()["conversation_id"]
    chat = "/api/chat/" + id

    def key(k, stage):
        return c.post(chat + "/call", json=dict(key=k, stage=stage))

    def due():
        with m.Session() as db:
            x = m.getcase(db, id)
            x.data["escalation_due"] = 0
            x.event("clock")
            db.commit()
        m.maintenance()

    assert key("start", "ready").is_success
    assert key("start", "ready").status_code == 409
    if finish == "reply":
        c.post(chat, json=dict(text="tomorrow"))
    if finish == "take":
        c.post("/api/ops/" + id + "/take", json=dict(text="take"))
    due()
    if finish in ("reply", "take"):
        assert key("answer", "ringing").status_code == 409
    else:
        assert key("answer", "ringing").is_success
        if finish == "silent":
            due()
        else:
            assert key(finish, "menu").is_success
        if finish == "1":
            assert key("1", "date").is_success
            assert key("2", "slot").is_success
        if finish in ("1", "2"):
            assert not w
            assert key("1", "confirm").is_success
            assert key("1", "confirm").status_code == 409
        if not path:
            assert c.get("/api/ops/" + id).json()["state"] == "needs_ops"
    assert w == (["shipments/demo/" + path] if path else [])
    assert key("answer", "ringing").status_code == 409
