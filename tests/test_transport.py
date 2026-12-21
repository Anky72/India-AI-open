import time

import httpx
import pytest

from app.db import Base, Case, create_engine, sessionmaker
from app.tms import TMS, Gate, Unavailable, prepare, send


@pytest.fixture
def pair(monkeypatch):
    monkeypatch.setattr(time, "sleep", lambda x: None)
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)
    with sessionmaker(e, expire_on_commit=False)() as db:
        c = Case(tenant="t", awb="a", ndr="n", data={"events": []})
        db.add(c)
        db.commit()
        yield db, c


def fake(fn):
    return TMS(str(time.time_ns()), transport=httpx.MockTransport(fn))


@pytest.mark.parametrize("failure", ["lost", "500", "timeout", "429", "offline"])
def test_write(pair, failure):
    db, c = pair
    keys = []
    effects = set()

    def handler(r):
        if r.method == "GET":
            return httpx.Response(
                200,
                json={
                    "timeline": [{"event": "RTO_CONFIRMED"}] if effects else [],
                    "status": "RTO_CONFIRMED",
                },
            )
        keys.append(r.headers["Idempotency-Key"])
        if len(keys) == 1:
            if failure == "lost":
                effects.add(keys[0])
                raise httpx.ReadTimeout("lost")
            if failure == "timeout":
                raise httpx.ConnectTimeout("timeout")
            if failure == "429":
                return httpx.Response(429, headers={"Retry-After": "0"})
            if failure == "500":
                return httpx.Response(500)
        if failure == "offline" and len(keys) <= 4:
            raise httpx.ConnectError("offline")
        effects.add(keys[-1])
        return httpx.Response(200, json={})

    row = prepare(db, c, "rto", {"reason": "refused"})
    api = fake(handler)
    send(db, c, row, api)
    db.commit()
    if failure == "offline":
        assert row.status == "pending"
    assert send(db, c, row, api) == "ok"
    assert set(keys) == effects == {row.key}
    assert len(keys) == {"lost": 1, "offline": 5}.get(failure, 2)


def test_revisions(pair):
    db, c = pair
    for n, v in enumerate("ABA", 1):
        row = prepare(db, c, "address", {"line1": v})
        assert row.revision == n
        row.status = "ok"
        db.commit()


def test_pages():
    api = fake(
        lambda r: httpx.Response(
            200,
            json={
                "data": [r.url.params["page"]],
                "next_page": 2 if r.url.params["page"] == "1" else None,
            },
        )
    )
    assert list(api.feed()) == ["1", "2"]


def test_budget():
    g = Gate()
    for _ in range(24):
        g.acquire(True, time.monotonic() + 1)
    with pytest.raises(Unavailable):
        g.acquire(True, time.monotonic() + 0.001)
    for _ in range(6):
        g.acquire(False, time.monotonic() + 1)
    with pytest.raises(Unavailable):
        g.acquire(False, time.monotonic() + 0.001)


def test_lost_booking_acknowledgement(pair):
    db, c = pair
    calls = []

    def handler(r):
        calls.append(r.method)
        if r.method == "POST":
            raise httpx.ReadTimeout("ack lost")
        return httpx.Response(
            200,
            json=dict(
                next_attempt=dict(date="2026-12-22", slot="evening"),
                timeline=[dict(event="REATTEMPT_SCHEDULED")],
            ),
        )

    row = prepare(
        db, c, "reattempt", dict(date="2026-12-22", slot="evening", note="confirmed")
    )
    assert send(db, c, row, fake(handler)) == "ok"
    assert calls == ["POST", "GET"]


def test_permanent_rejection(pair):
    db, c = pair
    log = []

    def reject(r):
        log.append(r.method)
        return httpx.Response(422)

    assert send(db, c, prepare(db, c, "rto", {}), fake(reject)) == "rejected"
    assert log == ["POST"]


def test_long_retry_after(pair):
    db, c = pair

    def hold(r):
        return httpx.Response(429, headers={"Retry-After": "120"})

    row = prepare(db, c, "opt-out", {})
    assert send(db, c, row, fake(hold)) == "pending"
    assert row.due >= time.time() + 119
