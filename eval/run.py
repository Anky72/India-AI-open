"""Offline state-machine replay. No external model or TMS calls."""

import json
import os
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.db import Case
from app.flow import opening, turn
from app.main import remind


class Pins:
    def request(self, path):
        return {"serviceable": path != "pincodes/999999"}


def predict(s):
    now = date.fromisoformat(s.get("clock", "2026-12-21"))
    d, _ = opening(
        dict(
            reason_code=s["reason_code"],
            brand=s.get("brand", "Test"),
            address=dict(city=s.get("city", "Delhi")),
            customer=dict(preferred_language=s["language"]),
        )
    )
    writes = []
    if not s["customer_turns"]:
        c = Case(data=d, created=0)
        for timestamp in [2000, 4000, 6000]:
            remind(c, timestamp)
        return dict(
            action="no_reply"
            if d["state"] == "needs_ops"
            and sum(e["kind"] == "bot" for e in d["events"]) == 1
            else "error"
        )
    for t in s["customer_turns"]:
        if d["state"] == "opted_out":
            break
        _, write = turn(d, t, Pins(), now)
        if write:
            writes.append(write)
            if write[0] != "opt-out":
                d.update(state="closed_refused" if write[0] == "rto" else "resolved")
    if not writes:
        return dict(action=d.get("result"), state=d["state"])
    a, p = writes[-1]
    result = dict(
        action={
            "address": "address_update",
            "payment-mode": "prepaid",
            "opt-out": "opt_out",
        }.get(a, a),
        **p,
        must_reject_pincode=d.get("rejected"),
    )
    if "date" in p:
        result["day_offset"] = (date.fromisoformat(p["date"]) - now).days
    if len(writes) > 1:
        result["action"] = "multiple"
    return result


def run(path):
    if not path.exists():
        print("Skipped", path)
        return
    groups = defaultdict(list)
    for n, s in enumerate(map(json.loads, path.open()), 1):
        actual = predict(s)
        gold = s["gold"]
        fields = [
            "action",
            "day_offset",
            "slot",
            "line1",
            "landmark",
            "pincode",
            "must_reject_pincode",
            "state",
        ]
        errors = [k for k in fields if k in gold and actual.get(k) != gold[k]]
        if errors and "--errors" in sys.argv:
            print(n, errors)
        for k in ("Total", s["language"], gold["action"]):
            groups[k].append(not errors)
    print(path)
    for k, v in groups.items():
        print(f"{k:18} {sum(v)}/{len(v)} ({sum(v) / len(v):.1%})")


if __name__ == "__main__":
    os.environ.pop("ANTHROPIC_API_KEY", None)
    os.environ["REMINDER_MINUTES"] = "30"
    for f in ["pack/sample_conversations.jsonl", "eval/hard_cases.jsonl"]:
        run(Path(f))
