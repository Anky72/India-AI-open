from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import os
import statistics


def price(key, default):
    try:
        value = Decimal(os.getenv(key, default))
        return value if value.is_finite() and 0 <= value <= 10**12 else None
    except InvalidOperation:
        return None


def money(value):
    if value is None:
        return "—"
    return f"₹{value.quantize(Decimal('0.01'),rounding=ROUND_HALF_UP):,.2f}"


def summary(cases, costs=None):
    # One India business number. Bucket free service replies by IST month.
    service = Counter()

    def percent(n):
        return f"{100 * n / len(cases):.1f}%" if cases else "—"

    contacted = rescued = scheduled = opted = failed = sent = 0
    replies=confirmed=verified=self_service=0
    durations = []
    tokens = [0, 0]
    for c in cases:
        d = c.data
        count = 0
        last_reply = None
        for event in d["events"]:
            at = event.get("at", c.created)
            if event["kind"] == "customer":
                last_reply = at
            elif event["kind"] in ("bot", "ops"):
                count += 1
                if last_reply is not None and 0 <= at - last_reply < 86400:
                    service[
                        datetime.fromtimestamp(at, ZoneInfo("Asia/Kolkata")).strftime(
                            "%Y-%m"
                        )
                    ] += 1
        kinds={event["kind"] for event in d["events"]}
        replies+="customer" in kinds
        confirmed+=any(x["kind"]=="confirmed" and x.get("value")!="opt-out" for x in d["events"])
        verified+=any(x["kind"]=="timeline match" and x.get("value") is True for x in d["events"])
        self_service+=bool(d.get("finished") and not kinds.intersection({"ops","takeover"}))
        sent += count
        contacted += bool(count)
        rescued += d.get("outcome") in ("reattempt", "payment-mode", "address")
        scheduled += d.get("outcome") == "reattempt"
        opted += d["state"] == "opted_out"
        failed += d.get("write") in ("pending", "rejected")
        if d.get("finished"):
            durations.append((d["finished"] - c.created) / 60)
        for i, k in enumerate(("input_tokens", "output_tokens")):
            tokens[i] += d.get(k, 0)
    # December 2026 snapshot. References and exclusions in README.
    rates = [price("INPUT_INR_PER_M", "23.06"), price("OUTPUT_INR_PER_M", "138.36")]
    fee = price("MESSAGE_INR", "0.115")
    free = sum(min(n, 1000) for n in service.values())
    billable = sent - free
    llm = (
        sum((n * (rate or 0) for n, rate in zip(tokens, rates)), Decimal(0)) / 1000000
        if all(not n or rate is not None for n, rate in zip(tokens, rates))
        else None
    )
    messaging = fee * billable if fee is not None else None
    total = llm + messaging if llm is not None and messaging is not None else None
    pilot = price("PILOT_SPEND_INR", "0")
    if costs is not None:
        costs.update(
            stages={"Cases":len(cases),"Contacted":contacted,"Replied":replies,"Confirmed":confirmed,"TMS accepted":len(durations),"Rescued":rescued},
            exposure=[150*rescued,200*rescued],
            verified=verified,self_service=self_service,
            within_budget=total<=10*rescued if rescued and total is not None else None,
            billable=billable,
            free=free,
            rescues=rescued,
            input_tokens=tokens[0],
            output_tokens=tokens[1],
            llm=money(llm),
            messages=money(messaging),
            rates=[str(v) if v is not None else "—" for v in [*rates, fee]],
            pilot_source=(
                "Recorded spend"
                if "PILOT_SPEND_INR" in os.environ
                else "Free tier assumed"
            ),
        )
    return {
        "Contacted": percent(contacted),
        "Resolved": percent(len(durations)),
        "Rescued": percent(rescued),
        "Median to resolve": (
            f"{statistics.median(durations):.1f} min" if durations else "—"
        ),
        "Scheduled": scheduled,
        "Delivered": "N/A",
        "Opt-outs": opted,
        "Open errors": failed,
        "Actual pilot cost": money(pilot),
        "Est. production / rescue": money(
            total / rescued if rescued and total is not None else None
        ),
    }

def scope(cases,source,start,end):
    result=[]
    for c in cases:
        if source and c.data.get("source")!=source:
            continue
        day=datetime.fromtimestamp(c.created,ZoneInfo("Asia/Kolkata")).date().isoformat()
        if (not start or day>=start) and (not end or day<=end):
            result.append(c)
    return result

def handover(c):
    d=c.data
    state=d["state"]
    result=d.get("result","")
    instruction={
        "opted_out":"Contact blocked. Do not reply.",
        "writing":"Wait for the pending TMS acknowledgement.",
        "closed_refused":"Closed. Review history only.",
        "resolved":"Change accepted. Check the courier run before further edits.",
        "confirming":"Wait for confirmation of the latest readback.",
    }.get(state)
    if not instruction:
        if d.get("write") in ("pending","rejected"):
            instruction="Check shipment history before attempting another change."
        elif d.get("privacy_hold"):
            instruction="Review private details locally with the customer."
        elif d.get("review"):
            instruction=d["review"]
        elif result in ("line1","pincode","landmark","date","slot","unserved"):
            field={"line1":"house number and street","unserved":"serviceable pincode"}.get(result,result)
            instruction="Ask for a "+field+"."
        elif state=="started":
            instruction="Await reply. Follow-up is automatic."
        else:
            instruction="Clarify the request before changing this shipment."
    customer=max((i for i,e in enumerate(d["events"]) if e["kind"]=="customer"),default=-1)
    model=any(e["kind"]=="Gemini classification" for e in d["events"][customer+1:])
    return dict(attempt=d.get("attempt"),action=d.get("action") or "Unspecified",collected=[k for k in ("line1","landmark","pincode","date","slot","mode") if d.get("draft",{}).get(k)],next=instruction,method="Gemini consulted" if model else ("Rules" if customer>=0 else "Template"),write=d.get("write") or "No write")

def priority(c,now):
    d=c.data
    first=next((x.get("at") for x in d["events"] if x["kind"] in ("bot","ops")),None)
    sla="Unknown"
    minutes=None
    try:
        attempt=datetime.fromisoformat(d.get("attempted_at") or "")
        if attempt.tzinfo and attempt.timestamp()<=now:
            elapsed=(first if first is not None else now)-attempt.timestamp()
            if elapsed>=0:
                minutes=int(elapsed//60)
                if first is not None:
                    sla="On time" if elapsed<=1800 else "Late"
                elif d["state"]=="opted_out":
                    sla="Suppressed"
                else:
                    sla="Overdue" if elapsed>1800 else "Due soon" if elapsed>=900 else "Open"
    except (TypeError,ValueError,OverflowError):
        pass
    rank=0
    reasons=[]
    if d.get("write") in ("pending","rejected"):
        reasons.append("TMS "+d["write"])
        rank+=10
    if d["state"] not in ("resolved","closed_refused","opted_out","human_takeover"):
        if sla in ("Due soon","Overdue"):
            reasons.append(sla)
            rank+=8 if sla=="Overdue" else 3
        if d["state"]=="needs_ops":
            rank+=5
            reasons.append("Review needed")
        if str(d.get("attempt") or "").isdigit() and int(d["attempt"])>1:
            rank+=2
            reasons.append("Repeat attempt")
        if d.get("reminded") and not d.get("answered"):
            rank+=1
            reasons.append("Unanswered")
    return dict(sla=sla,minutes=minutes,rank=rank,level="High" if rank>=5 else "Watch" if rank else "Normal",reasons=reasons)
