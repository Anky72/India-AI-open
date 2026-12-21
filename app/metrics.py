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
