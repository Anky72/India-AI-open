import os
import re
import secrets
import time
from threading import Event
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import func, and_, or_, select

from .db import Block, Case, Intent, Session, cipher, digest, locks
from .flow import BRANDS, msg, opening, turn
from .metrics import summary, scope, handover, priority
from .rules import offer, options, today
from .templates import languages
from .tms import TMS, Conflict, Rejected, Unavailable, prepare, send

app = FastAPI(docs_url=None, redoc_url=None)


@app.exception_handler(RequestValidationError)
async def invalid(*args):
    return JSONResponse({"detail": "Invalid input"}, 422)


@app.exception_handler(Rejected)
@app.exception_handler(Unavailable)
async def down(*args):
    return JSONResponse({"detail": "TMS unavailable or request rejected"}, 503)


@app.get("/health")
def health():
    return {"ok": True}


class Start(BaseModel):
    awb: str = Field(pattern="^[A-Za-z0-9_-]{1,80}$")
    tms_api_key: str = Field(pattern="^[!-~]{1,500}$")


class Text(BaseModel):
    text: str = Field(min_length=1, max_length=800)


def check():
    if os.getenv("ENABLE_EVAL_HOOKS") != "true":
        raise HTTPException(404)


def start(e, key, source="eval", simulate=False):
    if not e or (source != "eval" and e.get("status") == "closed"):
        raise HTTPException(404)
    tenant = digest(key)
    contact = digest(tenant, e["customer"]["phone"])
    with locks[contact], Session() as db:
        c = db.scalar(select(Case).filter_by(tenant=tenant, ndr=e["ndr_id"]))
        muted = db.get(Block, contact)
        if not c or source == "eval":
            # Keep one canonical row for poll deduplication. Replay sessions
            # have separate storage IDs but share the real NDR for writes.
            storage_id = e["ndr_id"] if not c else "eval:" + secrets.token_hex(24)
            d, text = opening(e)
            d["ndr_id"] = e["ndr_id"]
            d.update(
                source=source,
                attempt=e.get("attempt_no"),
                attempted_at=e.get("attempted_at"),
            )
            c = Case(
                tenant=tenant,
                ndr=storage_id,
                awb=e["awb"],
                contact=contact,
                secret=cipher().encrypt(key.encode()).decode(),
                data=d,
            )
            db.add(c)
            c.event("received", e["reason_code"] + " · " + e.get("attempted_at", ""))
            if muted:
                d["state"] = "opted_out"
            else:
                if simulate and source == "demo":
                    d["call"] = "ready"
                d["reminder_delay"] = reminder_delay()
                d["reminder_due"] = time.time() + d["reminder_delay"]
                c.event("bot", text)
            db.commit()
            work_changed.set()
        return dict(
            conversation_id=c.id,
            messages=(
                []
                if muted
                else [
                    {"text": x["value"]} for x in c.data["events"] if x["kind"] == "bot"
                ][:1]
            ),
        )


def finish(db, c, row, api):
    status = send(db, c, row, api)
    d = c.data
    d["write"] = status
    if row.action == "opt-out":
        return ""
    if status == "ok":
        d.update(
            state="closed_refused" if row.action == "rto" else "resolved",
            outcome=row.action,
            finished=time.time(),
        )
        return msg(d, "done")
    d["state"] = "needs_ops"
    return msg(d, "hold")


def getcase(db, id):
    c = db.get(Case, id)
    if not c:
        raise HTTPException(404)
    return c


def respond(id, text):
    with Session() as db:
        case = getcase(db, id)
        contact = case.contact
        shipment = digest(case.tenant, case.awb)
    with locks[shipment], locks[contact], Session() as db:
        c = getcase(db, id)
        if db.get(Block, contact):
            return {"messages": []}
        if c.data.get("call"):
            end_call(c, "Customer replied")
        answer = apply_turn(db, c, text)
        db.commit()
        return {"messages": [{"text": answer}] if answer else []}


def apply_turn(db, c, text):
    api = TMS(cipher().decrypt(c.secret.encode()).decode())
    c.event("customer", text)
    d = c.data
    cancel_followup(d)
    d["answered"] = True
    answer, write = turn(d, text, api)
    c.event("extraction", d["action"] + " · " + d["state"])
    if d["state"] == "confirming":
        c.event("confirmation requested", d["action"])
    if write:
        if write[0] == "opt-out":
            db.add(Block(contact=c.contact))
        c.event("confirmed", write[0])
        try:
            row = prepare(db, c, *write)
            work_changed.set()
            answer = finish(db, c, row, api) or answer
        except Conflict:
            d["state"] = "needs_ops"
            c.event("conflicting pending write")
            answer = msg(d, "help")
    if answer:
        c.event("bot", answer)
    return answer


@app.post("/api/eval/conversations")
def begin(body: Start):
    check()
    return start(TMS(body.tms_api_key).lookup(body.awb), body.tms_api_key)


@app.post("/api/eval/conversations/{id}/messages")
def message(id: str, body: Text):
    check()
    return respond(id, body.text)


def reminder_delay():
    return max(0, float(os.getenv("REMINDER_MINUTES", "30")) * 60)


def cancel_followup(d):
    d.pop("reminder_due", None)
    d.pop("escalation_due", None)


def remind(c, now):
    # Deadlines and outgoing chat events commit together in the case row.
    d = c.data
    if d["state"] != "started" or d.get("answered"):
        return
    delay = d["reminder_delay"] if "reminder_delay" in d else reminder_delay()
    if "reminded" in d:
        if now < d.get("escalation_due", d["reminded"] + delay):
            return
        if d.get("call") == "waiting":
            call_stage(c, "ringing")
            return
        if d.get("call"):
            end_call(c, "No answer" if d["call"] == "ringing" else "No input")
        cancel_followup(d)
        d["state"] = "needs_ops"
        c.event("unanswered")
    elif now >= d.get("reminder_due", c.created + delay):
        d.pop("reminder_due", None)
        d.update(reminded=now, escalation_due=now + delay)
        c.event("reminder")
        c.event("bot", msg(d, "reminder"))
        if d.get("call") == "ready":
            d.update(call="waiting", escalation_due=now + 8)
            c.event("Demo call", "Waiting after reminder")
            work_changed.set()


def maintenance():
    # APScheduler is only a wake-up signal. Recover overdue work on cold start.
    now = time.time()
    due_writes = select(Intent.case).where(
        Intent.status == "pending", Intent.due <= now
    )
    reminder = Case.data["reminder_due"].as_float()
    escalation = Case.data["escalation_due"].as_float()
    # Existing cases without deadlines use their original creation/reminder times.
    followup = and_(
        Case.data["state"].as_string() == "started",
        or_(
            reminder <= now,
            escalation <= now,
            and_(reminder.is_(None), escalation.is_(None)),
        ),
    )
    with Session() as db:
        ids = db.execute(
            select(Case.id, Case.contact, Case.tenant, Case.awb).where(
                or_(followup, Case.id.in_(due_writes))
            )
        ).all()
    for id, contact, tenant, awb in ids:
        with locks[digest(tenant, awb)], locks[contact], Session() as db:
            c = db.scalar(
                select(Case).filter_by(id=id).with_for_update(skip_locked=True)
            )
            if c is None:
                continue
            blocked = db.get(Block, contact)
            if not blocked:
                remind(c, time.time())
            elif c.data["state"] == "started":
                cancel_followup(c.data)
                c.data["state"] = "opted_out"
                c.event("suppressed", "contact opted out")
            for row in db.scalars(
                select(Intent)
                .filter_by(case=id, status="pending")
                .where(Intent.due <= time.time())
            ):
                if blocked and row.action != "opt-out":
                    row.status = "suppressed"
                    c.event("suppressed", row.action)
                    continue
                if c.data["state"] == "human_takeover":
                    continue
                api = TMS(cipher().decrypt(c.secret.encode()).decode(), True)
                api.end = time.monotonic() + 15
                answer = finish(db, c, row, api)
                if row.status == "ok" and answer:
                    c.event("bot", answer)
            db.commit()


def ingest(e, key):
    with locks["ingest"], Session() as db:
        tenant = digest(key)
        limit = int(os.getenv("OUTREACH_LIMIT", "10"))
        if limit:
            count = db.scalar(select(func.count()).select_from(Case).where(
                Case.tenant==tenant,Case.data["source"].as_string()=="auto"))
            if count >= limit:
                return False
        start(e, key, "auto")
        return True


work_changed = Event()
next_check = 0.0
cap_reached = False


def idle_seconds(deadline, now):
    return 1800 if deadline is None else max(0, min(1800, deadline - now))


def scheduled_maintenance():
    # Single worker. A commit during a sweep leaves the flag set for the next tick.
    global next_check
    if not work_changed.is_set() and time.monotonic() < next_check:
        return
    work_changed.clear()
    next_check = 0
    maintenance()
    with Session() as db:
        retry = db.scalar(
            select(func.min(Intent.due)).where(Intent.status == "pending")
        )
        reminder = db.scalar(
            select(
                func.min(
                    func.coalesce(
                        Case.data["escalation_due"].as_float(),
                        Case.data["reminder_due"].as_float(),
                        Case.created,
                    )
                )
            ).where(Case.data["state"].as_string() == "started")
        )
    deadline = min((v for v in (retry, reminder) if v is not None), default=None)
    next_check = time.monotonic() + idle_seconds(deadline, time.time())


def poll():
    global cap_reached
    if cap_reached:
        return
    key = os.getenv("TMS_API_KEY")
    if not key:
        return
    try:
        for event in TMS(key, True).feed():
            if not ingest(event, key):
                cap_reached = True
                break
    except (Unavailable, Rejected):
        return


@asynccontextmanager
async def lifespan(app):
    cipher()
    scheduler = None
    if os.getenv("JOBS", "true") == "true":
        from apscheduler.schedulers.background import BackgroundScheduler
        scheduler = BackgroundScheduler()
        scheduler.add_job(
            scheduled_maintenance,
            "interval",
            seconds=30,
            next_run_time=datetime.now(),
            max_instances=1,
            coalesce=True,
        )
        scheduler.add_job(
            poll,
            "interval",
            minutes=10,
            next_run_time=datetime.now(),
            max_instances=1,
            coalesce=True,
        )
        work_changed.set()
        scheduler.start()
    yield
    if scheduler and scheduler.running:
        scheduler.shutdown(wait=False)


app.router.lifespan_context = lifespan


@app.post("/api/webhooks/{token}", status_code=202)
def webhook(token: str, tasks: BackgroundTasks):
    if (
        not token.isascii()
        or not os.getenv("WEBHOOK_SECRET")
        or not secrets.compare_digest(token, os.environ["WEBHOOK_SECRET"])
    ):
        raise HTTPException(404)
    tasks.add_task(trigger)
    return {"accepted": True}


def trigger():
    if locks["hook"].acquire(False):
        try:
            poll()
        finally:
            locks["hook"].release()


def auth(authorization: str = Header("")):
    password = os.getenv("OPS_PASSWORD")
    if not password or not secrets.compare_digest(
        authorization.encode(), ("Bearer " + password).encode()
    ):
        raise HTTPException(401)


def attention(d):
    if d.get("write") == "pending":
        return "TMS acknowledgement pending"
    if d.get("write") == "rejected":
        return "TMS rejected the change"
    if d["state"] != "needs_ops":
        return ""
    if d.get("privacy_hold"):
        return "Cannot safely mask customer details"
    if d.get("call_result"):
        return "Simulation · " + d["call_result"]
    if d.get("reminded") and not d.get("answered"):
        return "No reply after reminder"
    if any(e["kind"] == "conflicting pending write" for e in d["events"]):
        return "Another shipment change is pending"
    if d.get("failures", 0) >= 2:
        return "Repeated unclear replies"
    if d.get("action") == "address":
        return "Address or serviceability needs review"
    return d.get("review", "Agent could not confirm a permitted action")


@app.get("/api/ops", dependencies=[Depends(auth)])
def desk(source:str="",start:str="",end:str=""):
    with Session() as db:
        cases = list(db.scalars(select(Case).order_by(Case.created.desc())))
        cases=scope(cases,source,start,end)
        now=time.time()
        costs = {}
        return dict(
            metrics=summary(cases, costs),
            costs=costs,
            cases=[
                dict(
                    id=c.id,
                    priority=priority(c,now),
                    source=c.data.get("source","unknown"),
                    awb=c.awb,
                    created=c.created,
                    **{k: c.data[k] for k in ("state", "lang", "brand", "reason")},
                    attention=bool(attention(c.data)),
                    attention_reason=attention(c.data),
                )
                for c in cases
            ],
        )


@app.get("/api/ops/{id}", dependencies=[Depends(auth)])
def detail(id: str):
    with Session() as db:
        c = getcase(db, id)
        return dict(
            handover=handover(c),
            policy={k: c.data[k] for k in ("tone", "actions", "languages")},
            attention_reason=attention(c.data),
            writes=[
                dict(
                    action=w.action,
                    status=w.status,
                    attempts=w.attempts,
                    due=w.due if w.status == "pending" else None,
                )
                for w in db.scalars(
                    select(Intent).where(Intent.case == id).order_by(Intent.revision)
                )
            ],
            call=c.data.get("call_result") or c.data.get("call"),
            events=c.data["events"],
            state=c.data["state"],
            blocked=bool(db.get(Block, c.contact)),
        )


@app.post("/api/ops/{id}/{action}", dependencies=[Depends(auth)])
def manage(id: str, action: str, body: Text):
    with Session() as db:
        case = getcase(db, id)
        contact = case.contact
        shipment = digest(case.tenant, case.awb)
    with locks[shipment], locks[contact], Session() as db:
        c = getcase(db, id)
        d = c.data
        if db.get(Block, contact):
            raise HTTPException(409)
        if action == "take" and d["state"] not in (
            "human_takeover",
            "closed_refused",
            "writing",
        ):
            cancel_followup(d)
            if d.get("call"):
                end_call(c, "Ops takeover")
            d.update(previous=d["state"], state="human_takeover")
            c.event("takeover")
        elif action == "release" and d["state"] == "human_takeover":
            d.update(
                state="needs_ops" if d.get("write") == "pending" else "collecting",
                draft={},
                action="",
                failures=0,
            )
            c.event("released")
        elif action == "send" and d["state"] == "human_takeover":
            if re.search(offer + r"|https?://|www\.|@|free shipping", body.text, re.I):
                raise HTTPException(
                    422, "Payment links and financial offers are restricted"
                )
            c.event("ops", body.text)
        else:
            raise HTTPException(409)
        db.commit()
        return {"ok": True}


class Demo(BaseModel):
    brand: str = ""
    simulate: bool = False
    reason: str
    language: str


@app.post("/api/demo", dependencies=[Depends(auth)])
def demo(body: Demo):
    key = os.getenv("TMS_API_KEY")
    if not key:
        raise HTTPException(503, "Set TMS_API_KEY")
    if body.reason not in list(languages["en"])[:5] or body.language not in languages:
        raise HTTPException(422)
    if body.brand and not BRANDS.get(body.brand, {}).get("example"):
        raise HTTPException(422)
    event = TMS(key).request(
        "sandbox/ndr",
        dict(
            reason_code=body.reason,
            language="hi" if body.language == "hinglish" else body.language,
            customer_name="Demo",
        ),
        secrets.token_hex(16),
    )
    if body.brand:
        event["brand"] = body.brand
    if body.language == "hinglish":
        event["customer"]["preferred_language"] = "hinglish"
    return start(event, key, "demo", body.simulate)


class CallKey(BaseModel):
    key: str
    stage: str


def end_call(c, result):
    d = c.data
    d.pop("call", None)
    d.pop("escalation_due", None)
    d["call_result"] = result
    c.event("Demo call", result)


def call_stage(c, stage):
    c.data["call"] = stage
    c.data["escalation_due"] = time.time() + (40 if stage == "ringing" else 75)
    c.event("Demo call", stage)
    work_changed.set()


@app.post("/api/chat/{id}/call")
def demo_call(id: str, body: CallKey):
    with Session() as db:
        x = getcase(db, id)
        contact = x.contact
        shipment = digest(x.tenant, x.awb)
    with locks[shipment], locks[contact], Session() as db:
        c = getcase(db, id)
        d = c.data
        stage = d.get("call")
        k = body.key
        now = time.time()
        if (
            not stage
            or stage != body.stage
            or d["state"] != "started"
            or d.get("answered")
            or db.get(Block, contact)
        ):
            raise HTTPException(409)
        if stage != "ready" and now >= d["escalation_due"]:
            remind(c, now)
        elif k == "tick":
            return {"ok": True}
        elif stage == "ready" and k == "start":
            d["reminder_due"] = now
            remind(c, now)
        elif stage == "ringing" and k == "answer":
            call_stage(c, "menu")
        elif k == "end" and stage not in ("ready", "waiting"):
            end_call(c, "Declined" if stage == "ringing" else "Hung up")
            d["state"] = "needs_ops"
        elif stage in ("ready", "waiting", "ringing"):
            raise HTTPException(409)
        elif k == "9" or (stage == "confirm" and k == "1"):
            cmd = d.get("choice")
            end_call(c, "Opted out" if k == "9" else "Confirmed")
            if k == "9":
                apply_turn(db, c, "STOP")
            else:
                apply_turn(db, c, cmd)
                if d["state"] == "confirming":
                    apply_turn(db, c, "👍")
                if d["state"] not in ("resolved", "closed_refused"):
                    d["state"] = "needs_ops"
                d["call_result"] = d.get("outcome", "Needs review")
                c.event("Demo result", d["call_result"])
        elif stage == "menu" and k == "1":
            d["dates"] = options(today())
            call_stage(c, "date")
        elif (
            stage == "date" and k in ("1", "2", "3", "4") and int(k) <= len(d["dates"])
        ):
            d["chosen_day"] = d["dates"][int(k) - 1]
            call_stage(c, "slot")
        elif (stage == "menu" and k == "2") or (
            stage == "slot" and k in ("1", "2", "3")
        ):
            if stage == "menu":
                d["choice"] = {
                    "en": "cancel",
                    "hi": "रद्द",
                    "ta": "ரத்து",
                    "hinglish": "wapas karo",
                }[d["lang"]]
                d["english"] = msg({"lang": "en"}, "rto")
                d["readback"] = msg(d, "rto")
            else:
                slot = ["morning", "afternoon", "evening"][int(k) - 1]
                d["choice"] = d["chosen_day"] + " " + msg(d, slot)
                d["english"] = msg(
                    {"lang": "en"}, "reattempt", d["chosen_day"] + " " + slot
                )
                d["readback"] = msg(d, "reattempt", d["choice"])
            call_stage(c, "confirm")
            c.event("Call readback", d["readback"])
        elif stage == "confirm" and k == "0":
            call_stage(c, "menu")
        else:
            raise HTTPException(409)
        db.commit()
        work_changed.set()
        return {"ok": True}


@app.get("/api/chat/{id}")
def chat(id: str):
    with Session() as db:
        c = getcase(db, id)
        return dict(
            call=c.data.get("call"),
            lang=c.data["lang"],
            dates=c.data.get("dates", []),
            readback=c.data.get("readback"),
            english=c.data.get("english"),
            result=c.data.get("call_result"),
            due=c.data.get("escalation_due"),
            brand=c.data["brand"],
            awb=c.awb,
            blocked=bool(db.get(Block, c.contact)),
            events=[
                e for e in c.data["events"] if e["kind"] in ("bot", "customer", "ops")
            ],
        )


@app.post("/api/chat/{id}")
def chat_post(id: str, body: Text):
    return respond(id, body.text)


@app.post("/api/simulate/{scenario}",dependencies=[Depends(auth)])
def simulate_case(scenario:str):
    from .demo import simulate
    try:
        return simulate(scenario)
    except ValueError:
        raise HTTPException(422,"Unknown scenario")

if Path("web/dist").exists():
    app.mount("/", StaticFiles(directory="web/dist", html=True), name="ui")
