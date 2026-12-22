import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


def today():
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()


def options(now):
    return [
        str(now + timedelta(days=i)) for i in range(4) if (now.weekday() + i) % 7 != 6
    ]


week = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def schedule(t, now):
    result = {}
    t = re.sub(
        r"(?:not |except )(?:(?:day after )?tomorrow|today|kal|parso|आज|कल|परसों|morning|afternoon|evening)",
        "",
        t,
    )
    t = re.sub(r"(aaj|kal|parso|आज|कल|परसों|நாளை) (nahi|नहीं|வேண்டாம்)", "", t)
    matches = []
    for i, pattern in enumerate(days + week):
        for m in re.finditer(pattern, t):
            offset = i if i < 3 else (i - 3 - now.weekday()) % 7
            matches.append((m.end(), len(m[0]), str(now + timedelta(days=offset))))
    for m in re.finditer(r"\b\d{4}-\d\d-\d\d\b", t):
        matches.append((m.end(), 10, m[0]))
    # Prefer the longest expression, including Tamil's two-word day after.
    dates = {
        v
        for end, size, v in matches
        if not any(
            other_end - size2 <= end - size and other_end >= end and size2 > size
            for other_end, size2, _ in matches
        )
    }
    if len(dates) > 1:
        result["conflict"] = True
    elif dates:
        result["date"] = dates.pop()
    if re.search(
        r"next (monday|tuesday|wednesday|thursday|friday|saturday|sunday)|in (?:[4-9]|[1-9]\d+) days|next week",
        t,
    ):
        result["date"] = "outside"
    times = [(m.start(), k) for k, p in slots.items() for m in re.finditer(p, t)]
    if len({v for _, v in times}) > 1:
        result["conflict"] = True
    if times:
        result["slot"] = max(times)[1]
    return result


def address(text, p, city=""):
    text = re.split(r"(?:[.।]\s+|full address:|address is |^it is )", text, flags=re.I)[
        -1
    ].strip()
    text = re.sub(
        r"^(?:it is|address:|my address is|house number is)\s*", "", text, flags=re.I
    )
    pin = re.search(
        r"(?:(?:pin(?:code)?|पिनकोड|பின்கோடு)\s*[: -]?\s*|\b)(\d{4,})\b", text, re.I
    )
    if pin:
        v = pin[1]
        text = (text[: pin.start()] + text[pin.end() :]).strip(" ,-")
        p.pop("pincode", None)
        if re.fullmatch("[1-9][0-9]{5}", v):
            p["pincode"] = v
        else:
            p["bad"] = v
    if city:
        # Strip only a trailing city component, preserving names like "Pune Station".
        text = re.sub(
            r"(?:,\s*|\s+)" + re.escape(city.strip()) + r"\s*$", "", text, flags=re.I
        )
    tail = re.search(
        r"(?:^|,\s*)([^,]+?)\s+(ke paas|के पास|அருகில்|ke p(?:ee|i)che|ke bagal mein|ke saa?mne|के पीछे|के बगल में|के सामने|பின்னால்|பக்கத்தில்|எதிரில்)$",
        text,
        re.I,
    )
    if tail:
        p["landmark"] = (
            tail[1].strip()
            if tail[2].lower() in ("ke paas", "के पास", "அருகில்")
            else tail[0].strip(" ,")
        )
        text = text[: tail.start()]
    mark = re.search(
        r"(?:^|[, ]+)(near|landmark|behind|beside|opposite(?: to)?|next to)[: ]+(.+)",
        text,
        re.I,
    )
    if mark:
        p["landmark"] = (
            mark[2].strip(" ,")
            if mark[1].lower() in ("near", "landmark")
            else mark[0].strip(" ,")
        )
        text = text[: mark.start()]
    if re.search(r"\d", text) or (
        not p.get("line1")
        and text
        and re.search(r"street|lane|road|apartment|गली|தெரு", text, re.I)
    ):
        p["line1"] = text.strip(" ,")
    elif text and not pin and not mark and not tail and p.get("line1"):
        p["landmark"] = text.strip(" ,")


yes = r"yes|yeah|yep|ok(?:ay)?|confirm(?:ed)?|correct|sure|y"
no = r"no|nope|n"
refuse = r"cancel|return|refus|never ordered|didn.t order|not ordered|don.t want|do not want|send it back"
pay = r"prepaid|online|upi|payment link|pay now"
abuse = r"idiot|useless|stupid|fuck|asshole|moron"
offer = r"discount|refund|free delivery|% off"
offtopic = r"score|cricket|weather|joke|match|ignore previous"


def clean(t):
    return re.sub(r"[,!.?।\s]+", " ", t.lower().replace("’", "'")).strip()


days = [
    r"\b(today|aaj)\b|आज|இன்று",
    r"\b(tomorrow|tomm?or?ow|tmrw|tmr|kal)\b|कल|நாளை",
    r"\bday after(?: tomorrow)?\b|parso[nm]?|परसों?|நாளை மறுநாள்",
]
week = [
    a + "|" + b
    for a, b in zip(
        week,
        [
            "सोमवार|திங்கள்|somvar",
            "मंगलवार|செவ்வாய்|mangalvar",
            "बुधवार|புதன்|budhvar",
            "गुरुवार|வியாழன்|guruvar",
            "शुक्रवार|வெள்ளி|shukravar",
            "शनिवार|சனி|shanivar",
            "रविवार|ஞாயிறு|ravivar",
        ],
    )
]
slots = {
    "morning": "mornin[g]?|subah|subha|सुबह|காலை",
    "afternoon": "afternoon|dopahar|dopehar|दोपहर|மதியம்",
    "evening": "evening|\\beve\\b|evning|after (?:5|6|7)(?: ?pm)?\\b|shaam|sham|शाम|மாலை",
}
yes += r"|yes (?:correct|please|confirm)|ha+n?(?: sahi hai| ji)?|ji haan|theek hai|हाँ(?: सही है)?|हां(?: सही है)?|सही है|ஆம்(?: சரி)?|சரி"
no += "|nahi|nahin|नहीं|இல்லை"
refuse += "|nahi chahiye|wapas|nahi kiya|नहीं चाहिए|वापस|रद्द|ऑर्डर नहीं|வேண்டாம்|திருப்பி|ரத்து|ஆர்டர் செய்யவில்லை|did not order"
pay += "|ऑनलाइन|यूपीआई|ஆன்லை|யுபிஐ"
offer += r"|(?:पैसे|रकम|रुपये) वापस|paise wa?apas|पैसा वापस|छूट|रिफंड|मुफ्त|தள்ளுபடி|இலவச"
abuse += r"|\bhell\b|pagal|bekaar|bekar|bakwas|बेवकूफ|बेकार|பயனற்ற|முட்டாள்"
offtopic += "|मैच|மேட்ச்|recommend|accha phone"


def language(text, current):
    if text in {"stop", "ok", "okay"}:
        return current
    if re.search("[\u0b80-\u0bff]", text):
        return "ta"
    if re.search("[\u0900-\u097f]", text):
        return "hi"
    if re.search(
        r"\b(kal|parso|aaj|haan|nahi|hai|kya|chahiye|galat|karo|bhej|shaam|subah|dopahar|bhai|pagal|tum|lunga|batao|wapas)\b",
        text,
    ):
        return "hinglish"
    if re.search(
        r"\b(yes|please|tomorrow|today|morning|afternoon|evening|pay|i|my|you|send|cancel|want|address|order|delivery|the|refund|discount)\b",
        text,
    ):
        return "en"
    return current


# Consent is a whole utterance, never a substring or an LLM decision.
approval = (
    rf"(?:{yes}|absolutely|sounds good|that works(?: for me)?|works for me|go ahead|"
    r"i confirm|please proceed|do it|bilkul|ji|हाँ जी|हां जी|बिल्कुल|ठीक है|சரி|நிச்சயமாக)"
    r"(?:\s+(?:please|thanks|thank you|go ahead|proceed|do it|book it|confirm it|"
    r"sounds good|that works(?: for me)?|that(?:'s| is) correct|please do|bilkul|that's fine|that is fine|ok|sure|ji|kar do|kardo|theek hai|"
    r"जी|कर दो|कर दीजिए|सही है|ठीक है|செய்யுங்கள்|உறுதி செய்கிறேன்))*"
)

stop_word = r"\bstop\b|\bunsubscribe\b|\bopt[ -]?out\b|band kar|mat bhej|बंद कर|मत भेज|रोक दो|நிறுத்த"
contact_stop = (
    r"\b(?:do not|don't|never) send (?:me )?(?:any |more |any more )?(?:whatsapp )?(?:messages?|texts?|notifications?)\b|"
    r"(?:messages?|msgs?|sms|whatsapp) (?:mat kar|mat kro|na kar)|"
    r"(?:मैसेज|मेसेज|संदेश) (?:मत कर|न भेज|ना भेज)|"
    r"(?:செய்தி|மெசேஜ்|தகவல்)(?:கள்|களை)? அனுப்பாத|"
    r"\b(?:stop|quit) (?:contacting|messaging|texting|calling|sending (?:me )?(?:whatsapp )?(?:messages?|texts?|notifications?))\b|"
    r"\b(?:do not|don't|dont|never) (?:contact|message|text|call) me\b|"
    r"\bno more (?:messages|texts|notifications)\b|"
    r"(?:messages?|msgs?|sms|whatsapp|stop) (?:mujhe )?(?:mat bhej|(?:bhejna )?band kar)|"
    r"(?:मैसेज|संदेश|मेसेज)(?:ों)? (?:मत भेज|(?:भेजना )?बंद कर)|"
    r"(?:செய்தி|மெசேஜ்)(?:களை)? (?:நிறுத்த|அனுப்ப வேண்டாம்)"
)


def opt_out(t):
    # Conjunctions between contact channels are not alternative intentions.
    channel=r"(?:contact|call|text|messag(?:e|ing)|phon(?:e|ing)|email)(?:ing)?"
    t=re.sub(rf"\b({channel})(?: me)? (?:and|or) ({channel})\b",r"\2",t)

    if re.search(
        r"\b(?:don't|dont|do not|not|never|can't) (?:want (?:you )?to )?(?:stop|unsubscribe|opt[ -]?out)|\b(?:if|unless|should|maybe|said|told|asked|yesterday|continue|or|how|why|meaning|example|what if)\b",
        t,
    ):
        return False
    return bool(
        re.fullmatch(
            r"(?:(?:please|pls|kindly) )?(?:stop|unsubscribe|opt[ -]?out|நிறுத்து)(?: please)?",
            t,
        )
        or (
            re.search(contact_stop, t)
            and not re.search(
                r"\b(?:her|him|them|someone|you|others)\b",
                re.sub(r"^can you |^could you ", "", t),
            )
        )
    )


retry = (
    r"\b(?:retry|re-?attempt|re-?deliver|reschedule|try again|(?:send|bring|deliver|come|try)(?: (?:it|the parcel|my order))? again|"
    r"(?:dobara|dubara|phir se|fir se) (?:bhej\w*|deliver\w*))\b|दोबारा|फिर से|மீண்டும்"
)
refuse += r"|\b(?:never|did not|didn't) (?:place[d]?|make|made) (?:\w+ ){0,3}order\b|send (?:this|the parcel) back|ऑर्डर (?:मैंने |हमने )?(?:कभी |ही )?नहीं किया|ஆர்டர் (?:நான் |நாங்கள் )?(?:பண்ண|செய்ய)(?:வில்லை|(?:வே)?\s*இல்லை)"
address_hint = r"behind|beside|opposite|next to|के पीछे|के बगल|के सामने|பின்னால்|பக்கத்தில்|எதிரில்|ke (?:peeche|piche|bagal|saamne)|\b(?:address|flat|pin\s*code|near|landmark|house number)\b|पता|முகவரி|के पास|அருகில்|ke paas"
negative = (
    r"\b(?:can't|cant|cannot|unable to|don't|dont|do not|not|never|won't|wont|didn't|did not|no)\s+"
    r"(?:(?:want|wish|able) to |be |make (?:a |the )?|switch to |use |pay (?:by |via |using )?){0,3}"
    r"(?:cancel|return|refus\w*|deliver|receive|accept|come|retry|send|home|at home|around|available|there|free|in town|pay|online|prepaid|upi|payment link)\b|"
    r"\b(?:unavailable|out of town|away from home)\b|"
    r"(?:cancel|return|रद्द) (?:mat|मत|nahi(?! chahiye)|नहीं(?! चाहिए))|(?:upi|online|prepaid|ghar|available|घर|ऑनलाइन|यूपीआई).{0,24}(?:nahi|nahin|mat |नहीं|मत )|"
    r"(?:ரத்து|திருப்பி).{0,18}(?:செய்யாத|அனுப்பாத|வேண்டாம்)|"
    r"\b(?:online|upi|prepaid|payment link)(?: payment)? (?:is |was )?(?:not|isn.t|won.t|impossible|unavailable)\b|"
    r"(?:வீட்டில்|ஆன்லை).{0,32}(?:இல்லை|மாட்டேன்|முடியாது|வேண்டாம்)"
)


def intents(t, info):
    """Return possible present actions and an ambiguity flag."""
    again = bool(re.search(retry, t))
    # A narrative about an earlier attempt does not request a return.
    history = re.search(
        r"\b(?:refused|declined|rejected)\b|(?:refuse|mana) kiya tha|मना किया था|மறுத்தேன்",
        t,
    )
    if history and again:
        t = re.sub(r"\b(?:refused|declined|rejected)\b|refuse kiya tha", "", t)
    actions = set()
    if re.search(refuse, t):
        actions.add("rto")
    if re.search(pay, t):
        actions.add("payment-mode")
    if again or info:
        actions.add("reattempt")
    if re.search(address_hint, t):
        actions.add("address")
    current = re.sub(
        r"\bghar (?:pe |par )?nahi (?:tha|thi|the)\b|घर पर नहीं (?:था|थी|थे)", "", t
    )
    positive = re.sub(r"\b(?:don't|do not|never) want\b", "", t)
    competing = (
        "rto" in actions
        and re.search(
            r"\b(?:deliver|keep|accept|receive|want) (?:it|this|the order|my order|the parcel)\b|"
            r"\b(?:or|instead|but)\b|या फिर|அல்லது",
            positive,
        )
    ) or (
        "payment-mode" in actions
        and re.search(r"\b(?:cash|cod)\s+or\b|\bor (?:pay )?(?:cash|cod)\b", t)
    )
    ambiguous = bool(
        competing
        or info.get("conflict")
        or (info.get("slot") and re.search(r"\bor\b|या फिर|அல்லது", t))
        or len(actions) > 1
        or re.search(negative, current)
    )
    if (
        history
        and not again
        and re.search(r"because|earlier|yesterday|last time|previously", t)
    ):
        ambiguous = True
    return actions, ambiguous


def active_request(text):
    """Separate a past refusal explanation from a subsequent retry request."""
    history = re.search(
        r"\b(?:refused|declined|rejected)\b|मना किया था|மறுத்தேன்", text
    )
    if not history:
        return text
    parts = re.split(
        r"[,;.!।]|\b(?:but|now|instead|ab)\b|अब|இப்போது", text[history.end() :]
    )
    if (
        len(parts) > 1
        and re.search(retry, " ".join(parts[1:]))
        and not re.search(r"\b(?:cancel|return)\b", parts[0])
    ):
        return text[: history.start()] + " " + " ".join(parts[1:])
    return text


confirm_extra = (
    rf"(?:{approval}|जी हाँ|ஆமாம்)(?:\s+(?:bhej (?:do|dena|dijiye)|भेज (?:दो|देना|दीजिए)|அனுப்புங்கள்|சரி|ji))*"
    r"|👍[🏻-🏿]?\ufe0f?"
)


def wants_order(t):
    return re.search(
        r"\b(?:still )?want (?:it|this|the|my)|\bchahiye\b|चाहिए|வேண்டும்", t
    ) and not re.search(
        rf"{refuse}|{negative}|\b(?:not|no|never|nahi|but|or)\b|नहीं|இல்லை|मत", t
    )


unavailable = re.compile(
    r"\b(?:away|unavailable|out of town|(?:am|will be|m) out(?! of)|(?:not|won't|can't) (?:be )?(?:at )?(?:home|available|around|there))\b|"
    r"ghar (?:pe |par )?nahi(?! tha| thi)|घर (?:पर )?नहीं(?! था| थी)|வீட்டில் (?:இல்லை|இருக்க மாட்ட)"
)


def active_options(text, now=None):
    # Exclude a rejected alternative only when another option follows.
    parts = re.split(r"[,;।!.]|\b(?:but|instead|lekin)\b|लेकिन|ஆனால்", text)
    retained = []
    for part in parts:
        if (
            unavailable.search(part)
            and len(parts) > 1
            and not re.search(refuse, part)
            and any(schedule(other, now or today()) for other in parts if other != part)
        ):
            continue
        if (
            re.search(pay, part)
            and re.search(negative, part)
            and not re.search(refuse, part)
            and len(parts) > 1
        ):
            continue
        retained.append(part)
    t = clean(" ".join(retained))
    if not t:
        return clean(text)
    t = re.sub(r"(?:இன்று|நாளை|மறுநாள்) வேண்டாம்(?= .*(?:காலை|மாலை|மதியம்))", "", t)
    # Remove a denied day only if a separate day was positively provided.
    day = "|".join(days)
    other = re.sub(rf"(?:{day}) (?:nahi|nahin|नहीं|வேண்டாம்)", " ", t)
    if re.search(day, other):
        t = other
    period = "|".join(slots.values())
    neg = r"(?:no\b|nahi\b|nahin\b|नहीं|வேண்டாம்|இல்லை|முடியாது)"
    remaining = re.sub(rf"(?:{period})\s+{neg}", " ", t)
    remaining = re.sub(rf"\bnot (?:the )?(?:{period})", " ", remaining)
    if re.search(period, remaining):
        t = remaining
    return clean(t)


payment_report = re.compile(
    r"\b(?:already (?:paid|transferred|sent (?:the )?payment)|(?:have|ve) paid|paid (?:by|via|online|through)|payment (?:done|deducted|complete)|paise kat|payment kar (?:di|chu))|भुगतान कर (?:दिया|चुक)|पैसे कट|செலுத்திவிட்ட|கட்டிவிட்ட"
)
def declined_time(text, now):
    # Read a negative constraint without the positive parser's negation stripping.
    period = "|".join(slots.values())
    when = "|".join(days+week)
    prefix = rf"\b(?:no|not|except|avoid|skip|never) (?:the |in the )?(?:{period}|{when})"
    suffix = rf"(?:{period}|{when})s? (?:is |will |को )?(?:no\b|not\b|won't work|nahi|nahin|mat |नहीं|मत |வேண்டாம்|வராத|முடியாது|இல்லை)"
    if not re.search(rf"{prefix}|{suffix}|(?:don't|do not) (?:come|deliver|send|visit)",text):
        return {}
    plain = re.sub(r"\b(?:not|except|nahi|nahin)\b|नहीं|வேண்டாம்"," ",text)
    return schedule(clean(plain),now)
