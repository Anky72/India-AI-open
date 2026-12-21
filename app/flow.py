import json
import re
from pathlib import Path

from . import rules as r
from .provider import extract
from .templates import fallback, hello, msg
from .tms import Rejected, Unavailable

BRANDS = json.loads(Path("brands.json").read_text())


def opening(event):
    lang = event["customer"]["preferred_language"]
    d = dict(
        events=[],
        reason=event["reason_code"],
        brand=event["brand"],
        city=event["address"]["city"],
        lang=lang or "en",
        state="started",
        draft={},
        action="",
        failures=0,
    )
    config = {**BRANDS["default"], **BRANDS.get(d["brand"], {})}
    d.update(config)
    if d["lang"] not in d["languages"]:
        d["lang"] = d["languages"][0]
    prefix = hello[d["lang"]] if d["tone"] == "warm" else ""
    return d, prefix + msg(d, d["reason"]) + ("" if lang else fallback)


def turn(d, text, api, now=None):
    now = now or r.today()
    t = r.clean(text)
    state = d["state"]
    d["lang"] = r.language(t, d["lang"])

    def reply(key, value="", state="collecting"):
        d.update(state=state, result=key)
        return msg(d, key, value), None

    if re.search(r.stop, t):
        d.update(state="opted_out", result="opt_out")
        return msg(d, "opt_out"), ("opt-out", {})
    if state in (
        "human_takeover",
        "closed_refused",
        "opted_out",
        "needs_ops",
        "writing",
    ):
        return "", None
    if d["lang"] not in d["languages"]:
        d["lang"] = d["languages"][0]
        return reply("help", state="needs_ops")
    choices = r.options(now)
    if re.fullmatch(r.yes, t):
        if state == "confirming":
            if d["action"] == "reattempt" and d["draft"]["date"] not in choices:
                return reply("date", ", ".join(choices))
            d["state"] = "writing"
            return "", (d["action"], d["draft"].copy())
        if state == "resolved":
            return "", None
        return reply("date", ", ".join(choices))
    if re.fullmatch(r.no, t) and state == "confirming":
        d.update(draft={}, action="")
        return reply("redirect")
    if re.search(r.offer, t):
        return reply("no_promise")
    if re.search(r.offtopic, t):
        return reply("redirect")
    info = r.schedule(t, now)
    action = ""
    if re.search(
        r"(?:don.t|do not|not|never) (cancel|return)|cancel mat|no prepaid|not online",
        t,
    ):
        return reply("redirect")
    if re.search(r.refuse, t) or (
        re.fullmatch(r.no, t) and d["reason"] == "CUSTOMER_REFUSED"
    ):
        action = "rto"
    elif re.search(r.pay, t):
        action = "payment-mode"
    elif info:
        action = "reattempt"
    elif re.search(r.abuse, t):
        return reply(
            "close_politely", d.get("contact", "Dellivery support"), "closed_refused"
        )
    elif (
        d["action"] == "address"
        or d["reason"] == "ADDRESS_ISSUE"
        or re.search(r"address|flat |pin\s*code|near |landmark", t)
    ):
        action = "address"
    if not action:
        guess = extract(t, d)
        if guess and not guess.off_topic:
            if guess.intent != "unknown":
                action = guess.intent
            if guess.wants_prepaid:
                action = "payment-mode"
            if action == "reattempt":
                info = r.schedule(guess.date_expression or "", now)
                if guess.slot:
                    info["slot"] = guess.slot
            if not action and guess.abusive:
                return reply(
                    "close_politely",
                    d.get("contact", "Dellivery support"),
                    "closed_refused",
                )
    if not action:
        d["failures"] += 1
        return (
            reply("help", state="needs_ops")
            if d["failures"] >= 2
            else reply("redirect")
        )
    if action not in d["actions"]:
        return reply("help", state="needs_ops")
    if action != d["action"]:
        d.update(action=action, draft={})
    p = d["draft"]
    d["failures"] = 0
    value = ""
    if action == "reattempt":
        p.update(info, note="Customer confirmed")
        if p.get("date") not in choices:
            p.pop("date", None)
            return reply("date", ", ".join(choices))
        if "slot" not in p:
            return reply("slot")
        value = p["date"] + " " + msg(d, p["slot"])
    elif action == "address":
        old = p.copy()
        r.address(text, p)
        d["miss"] = d.get("miss", 0) + 1 if old == p else 0
        if d["miss"] >= 2:
            return reply("help", state="needs_ops")
        if "bad" in p:
            d["rejected"] = p.pop("bad")
            return reply("pincode")
        for field in ("line1", "landmark", "pincode"):
            if not p.get(field):
                return reply(field)
        try:
            served = api.request("pincodes/" + p["pincode"])["serviceable"]
        except (Rejected, Unavailable):
            return reply("help", state="needs_ops")
        if not served:
            d["rejected"] = p.pop("pincode")
            return reply("unserved")
        p["city"] = d["city"]
        value = ", ".join(p[k] for k in ("line1", "landmark", "city", "pincode"))
    elif action == "rto":
        p.update(reason="Customer declined")
    else:
        p.update(mode="prepaid")
    d.update(state="confirming", result="confirm")
    return msg(d, action, value) + msg(d, "confirm"), None
