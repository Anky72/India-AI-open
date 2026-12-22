import time
import json
import re
from pathlib import Path

from . import rules as r
from .provider import extract, private_terms
from .templates import fallback, hello, msg
from .tms import Rejected, Unavailable

BRANDS = json.loads(Path("brands.json").read_text())


def opening(event):
    lang = event["customer"]["preferred_language"]
    d = dict(
        events=[],
        private_terms=private_terms(event),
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
    prompt = d["reason"]
    if prompt == "COD_NOT_READY" and "payment-mode" not in d["actions"]:
        prompt = "FUTURE_DELIVERY_REQUESTED"
    return d, prefix + msg(d, prompt) + ("" if lang else fallback)


def turn(d, text, api, now=None):
    now = now or r.today()
    t = r.clean(text)
    state = d["state"]
    d["lang"] = r.language(t, d["lang"])

    def reply(key, value="", state="collecting"):
        d.update(state=state, result=key)
        return msg(d, key, value), None

    def clarify(key="redirect"):
        d.update(draft={}, action="")
        return reply(key)

    if "?" not in text and r.opt_out(t):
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
        d["review"] = "Language outside brand policy"
        return reply("help", state="needs_ops")
    choices = r.options(now)
    if re.search(r.abuse, t) and not r.schedule(t, now) and not re.search(r.refuse, t):
        return reply(
            "close_politely", d.get("contact", "Dellivery support"), "closed_refused"
        )
    # A stop can also be a transit landmark or a visit.
    stop_context = re.sub(
        r"\b(?:bus|tram|metro|auto) stop\b|\bstop by\b|நிறுத்தம்", "", t
    )
    if re.search(r.stop_word, stop_context):
        return clarify("clarify_stop")
    if (
        re.fullmatch(
            r.confirm_extra if state in ("confirming", "resolved") else r.approval, t
        )
        and "?" not in text
    ):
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
    raw = r.active_request(text.lower().replace("’", "'"))
    if r.payment_report.search(raw):
        d.update(action="",draft={},review="Check payment status before sending another link")
        return reply("help",state="needs_ops")
    t = r.active_options(raw, now)
    # A correction vetoes the old proposal even if it includes an approval.
    negative=r.declined_time(t,now)
    if negative and not re.search(r.pay,t):
        parts=re.split(r"[,;.!।]|\b(?:but|instead|lekin)\b|लेकिन|ஆனால்",raw)
        alternatives=[part for part in parts if not r.declined_time(part,now) and r.schedule(part,now)]
        if alternatives and not re.search(r.refuse,re.sub(r"(?:காலை|மாலை|மதியம்|நாளை|இன்று) வேண்டாம்","",raw)):
            t=r.clean(" ".join(alternatives))
        else:
            previous=d.get("draft",{})
            d.update(action="",draft={},rejected_time=negative)
            if negative.get("slot") and not negative.get("date") and previous.get("date") in choices:
                d.update(action="reattempt",draft={"date":previous["date"]})
            if negative.get("slot") and not negative.get("date"):
                return reply("slot")
            return reply("date",", ".join(day for day in choices if day!=negative.get("date")))
    if (
        state == "started"
        and d["reason"] == "CUSTOMER_REFUSED"
        and r.wants_order(t)
        and not r.schedule(t, now)
        and not re.search(r.pay, t)
    ):
        return reply("date", ", ".join(choices))
    info = r.schedule(t, now)
    if r.unavailable.search(t) and not re.search(r.refuse + "|" + r.pay, t):
        excluded = info.get("date")
        d.update(action="", draft={})
        return reply("date", ", ".join(day for day in choices if day != excluded))
    actions, ambiguous = r.intents(t, info)
    if ambiguous:
        return clarify()
    if (
        state == "confirming"
        and re.search(r"\b(?:but|unless|if|except|lekin|magar)\b|लेकिन|ஆனால்", t)
        and not info
    ):
        return clarify()
    if (
        re.fullmatch(r.no, t)
        and d["reason"] == "CUSTOMER_REFUSED"
        and state == "started"
    ):
        actions.add("rto")
    action = next(iter(actions), "")
    if (
        not action
        and (d["action"] == "address" or d["reason"] == "ADDRESS_ISSUE")
        and (
            re.search(r"\d|street|road|lane|ke paas|के पास|அருகில்", t)
            or d.get("result") == "landmark"
        )
    ):
        action = "address"
    if not action:
        before = d.get("input_tokens", 0)
        d.pop("privacy_hold", None)
        guess = extract(text, d)
        if d.get("privacy_hold"):
            return reply("help", state="needs_ops")
        if d.get("input_tokens", 0) > before:
            d["events"].append(
                dict(kind="Gemini classification", value=guess.intent, at=time.time())
            )
        if guess and not guess.off_topic:
            if guess.wants_prepaid and guess.intent not in ("unknown", "payment-mode"):
                return clarify()
            if guess.intent != "unknown":
                action = guess.intent
            if guess.wants_prepaid:
                action = "payment-mode"
            if action == "reattempt":
                info = r.schedule(guess.date_expression or "", now)
                if info.get("conflict"):
                    return clarify()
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
        d["review"] = "Brand policy excludes " + action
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
        line=re.sub(r"^(?:(?:yes|no|actually|please|but|instead)[ ,]+)*(?:(?:change|update|correct|switch|replace)(?: (?:it|this|the address|my address))? (?:to|with) |make it )","",text,flags=re.I)
        r.address(line, p, d["city"])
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
