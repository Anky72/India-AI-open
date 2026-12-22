import logging
import os
import random
import threading
import time
from collections import defaultdict, deque
from urllib.parse import quote

import httpx
from sqlalchemy import select

from .db import Case, Intent, digest

logging.getLogger("httpx").disabled = True


class Unavailable(Exception):
    pass


class Conflict(Exception):
    pass


class Rejected(Exception):
    pass


class Gate:
    def __init__(self):
        self.times = deque()
        self.cv = threading.Condition()
        self.live = 0
        self.pause = 0

    def acquire(self, background, end):
        with self.cv:
            self.live += int(not background)
            try:
                while True:
                    now = time.monotonic()
                    if now >= end:
                        raise Unavailable
                    while self.times and self.times[0] <= now - 60:
                        self.times.popleft()
                    limit = 24 if background else 30
                    wait = max(
                        self.pause - now,
                        (
                            self.times[-limit] + 60 - now
                            if len(self.times) >= limit
                            else 0
                        ),
                    )
                    if wait >= end - now:
                        raise Unavailable
                    if wait <= 0 and not (background and self.live):
                        self.times.append(now)
                        return
                    self.cv.wait(min(end - now, wait or 0.1))
            finally:
                self.live -= int(not background)
                self.cv.notify_all()


gates = defaultdict(Gate)


def applied(shipment, action, p):
    event = {
        "reattempt": "REATTEMPT_SCHEDULED",
        "address": "ADDRESS_UPDATED",
        "rto": "RTO_CONFIRMED",
        "payment-mode": "PAYMENT_LINK_SENT",
        "opt-out": "CUSTOMER_OPTED_OUT",
    }[action]
    if not any(x["event"] == event for x in shipment.get("timeline", [])):
        return False
    if action == "reattempt":
        return all(
            (shipment.get("next_attempt") or {}).get(k) == p[k]
            for k in ("date", "slot")
        )
    if action == "address":
        return all(shipment["address"].get(k) == v for k, v in p.items())
    if action == "payment-mode":
        return shipment["payment_mode"].startswith("PREPAID")
    if action == "opt-out":
        return shipment["opted_out"]
    return shipment["status"] == event


class TMS:
    def __init__(self, key, background=False, transport=None):
        self.gate = gates[digest(key)]
        self.bg = background
        self.end = time.monotonic() + (420 if background else 21)
        self.transport = transport
        self.headers = {"Authorization": "Bearer " + key}
        self.base = (
            os.getenv("TMS_BASE_URL", "https://d2fx6o52qv8n2b.cloudfront.net").rstrip(
                "/"
            )
            + "/v1/"
        )

    def request(self, path, body=None, key=None, record=lambda *a: None, check=None):
        for attempt in range(4):
            self.gate.acquire(self.bg, self.end)
            headers = {**self.headers}
            if key:
                headers["Idempotency-Key"] = key
            try:
                with httpx.Client(
                    transport=self.transport,
                    timeout=min(5, max(0.1, self.end - time.monotonic())),
                ) as client:
                    record("attempt", attempt + 1)
                    r = client.request(
                        "GET" if body is None else "POST",
                        self.base + path,
                        headers=headers,
                        json=body,
                    )
                    if r.is_success:
                        return r.json()
                    record("http", r.status_code)
                    if r.status_code == 429:
                        self.gate.pause = time.monotonic() + float(
                            r.headers.get("Retry-After", "60")
                        )
                        continue
                    if r.status_code < 500:
                        raise Rejected
            except (httpx.TransportError, ValueError):
                record("uncertain")
            if check and check():
                return {}
            if attempt < 3:
                record("retry", attempt + 1)
                time.sleep(0.25 * 2**attempt + random.random() * 0.15)
        raise Unavailable

    def feed(self):
        page = 1
        while page:
            result = self.request(f"ndr?status=open&page={page}&per_page=50")
            yield from result["data"]
            page = result["next_page"]

    def lookup(self, awb):
        rows = self.request("ndr?awb=" + quote(awb, safe=""))["data"]
        return next((r for r in rows if r["awb"] == awb), None)


def prepare(db, c, action, payload):
    shipment = digest(c.tenant, c.awb)
    existing = db.scalar(
        select(Intent).filter_by(shipment=shipment, action=action, status="pending")
    )
    if existing:
        if existing.case != c.id or existing.payload != payload:
            raise Conflict
        return existing
    ndr = c.data.get("ndr_id", c.ndr)
    latest = db.scalar(
        select(Intent)
        .filter_by(shipment=shipment, action=action, status="ok")
        .order_by(Intent.revision.desc())
        .limit(1)
    )
    if latest and latest.payload == payload:
        original = db.get(Case, latest.case)
        if original and original.data.get("ndr_id", original.ndr) == ndr:
            c.event("already applied", action)
            return latest
    revision = latest.revision + 1 if latest else 1
    key = digest(c.tenant, ndr, action, payload, revision)
    row = db.get(Intent, key)
    if not row:
        row = Intent(
            key=key,
            shipment=shipment,
            case=c.id,
            action=action,
            payload=payload,
            revision=revision,
        )
        db.add(row)
    c.event("intent", action)
    db.commit()
    return row


def send(db, c, row, api):
    if row.status != "pending":
        return row.status
    path = "shipments/" + quote(c.awb, safe="")

    def check():
        matched = applied(api.request(path), row.action, row.payload)
        c.event("timeline match", matched)
        if matched:
            c.event("reconciled",row.action)
        return matched

    def log(kind, value=""):
        c.event(kind, value)
        db.commit()

    row.attempts += 1
    db.commit()
    try:
        if row.attempts == 1 or not check():
            api.request(path + "/" + row.action, row.payload, row.key, log, check)
        row.status = "ok"
    except Rejected:
        row.status = "rejected"
    except Unavailable:
        row.due = max(
            time.time() + min(3600, 30 * 2 ** min(7, row.attempts)),
            time.time() + api.gate.pause - time.monotonic(),
        )
    c.event(row.action, row.status)
    return row.status
