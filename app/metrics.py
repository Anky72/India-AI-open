import math
import os
import statistics


def summary(cases):
    def price(k):
        try:
            value = float(os.getenv(k, ""))
            return value if math.isfinite(value) and value >= 0 else None
        except ValueError:
            return None

    def percent(n):
        return f"{100 * n / len(cases):.1f}%" if cases else "—"

    contacted = rescued = scheduled = opted = failed = sent = 0
    durations = []
    tokens = [0, 0]
    for c in cases:
        d = c.data
        count = sum(x["kind"] in ("bot", "ops") for x in d["events"])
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
    rates = [price("INPUT_INR_PER_M"), price("OUTPUT_INR_PER_M")]
    llm = (
        sum(n * (rate or 0) / 1e6 for n, rate in zip(tokens, rates))
        if not any(tokens) or None not in rates
        else None
    )
    fee = price("MESSAGE_INR")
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
        "Est. LLM cost": f"₹{llm:.3f}" if llm != None else "—",
        "Est. ₹ / rescue": (
            f"₹{(llm + sent * fee) / rescued:.2f}"
            if rescued and llm != None and fee != None
            else "—"
        ),
    }
