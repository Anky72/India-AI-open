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
    t = re.sub(r"(kal|parso|आज|कल|परसों|நாளை) (nahi|नहीं|வேண்டாம்)", "", t)
    matches = []
    for i, pattern in enumerate(days + week):
        for m in re.finditer(pattern, t):
            offset = i if i < 3 else (i - 3 - now.weekday()) % 7
            matches.append((m.end(), len(m[0]), str(now + timedelta(days=offset))))
    for m in re.finditer(r"\b\d{4}-\d\d-\d\d\b", t):
        matches.append((m.end(), 10, m[0]))
    if matches:
        result["date"] = max(matches)[2]
    if re.search(
        r"next (monday|tuesday|wednesday|thursday|friday|saturday|sunday)|in (?:[4-9]|[1-9]\d+) days|next week",
        t,
    ):
        result["date"] = "outside"
    times = [(m.start(), k) for k, p in slots.items() for m in re.finditer(p, t)]
    if times:
        result["slot"] = max(times)[1]
    return result


def address(text, p):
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
        text = text[: pin.start()].strip(" ,")
        p.pop("pincode", None)
        if re.fullmatch("[1-9][0-9]{5}", v):
            p["pincode"] = v
        else:
            p["bad"] = v
    tail = re.search(r"(?:^|,\s*)([^,]+?)\s+(?:ke paas|के पास|அருகில்)$", text, re.I)
    if tail:
        p["landmark"] = tail[1].strip()
        text = text[: tail.start()]
    mark = re.search(r"(?:^|[, ]+)(?:near|landmark)[: ]+(.+)", text, re.I)
    if mark:
        p["landmark"] = mark[1].strip(" ,")
        text = text[: mark.start()]
    if re.search(r"\d", text):
        p["line1"] = text.strip(" ,")
    elif text and not pin and not mark and not tail and p.get("line1"):
        p["landmark"] = text.strip(" ,")


yes = r"yes|yeah|yep|ok(?:ay)?|confirm(?:ed)?|correct|sure|y"
no = r"no|nope|n"
stop = r"^stop\b|unsubscribe|opt[ -]out|do not contact|don.t contact|no more messages|don.t message|do not message|stop (?:messaging|sending)"
refuse = r"cancel|return|refus|never ordered|didn.t order|not ordered|don.t want|do not want|send it back"
pay = r"prepaid|online|upi|payment link|pay now"
abuse = r"idiot|useless|stupid|fuck|asshole|moron"
offer = r"discount|refund|free delivery|% off"
offtopic = r"score|cricket|weather|joke|match|ignore previous"


def clean(t):
    return re.sub(r"[,!.?।]+", "", t.lower()).strip()


days = [
    r"\b(today|aaj)\b|आज|இன்று",
    r"\b(tomorrow|tomm?or?ow|tmrw|tmr|kal)\b|कल|நாளை",
    r"day after tomorrow|parso[nm]?|परसों?|நாளை மறுநாள்",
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
    "evening": "evening|evning|after 5|shaam|sham|शाम|மாலை",
}
yes += r"|yes (?:correct|please|confirm)|ha+n?(?: sahi hai| ji)?|ji haan|theek hai|हाँ(?: सही है)?|हां(?: सही है)?|सही है|ஆம்(?: சரி)?|சரி"
no += "|nahi|nahin|नहीं|இல்லை"
stop += r"|\bstop\b(?! wasting)|band karo|mat bhej|बंद कर|मत भेज|रोक दो|நிறுத்த|செய்தி அனுப்ப வேண்டாம்"
refuse += "|nahi chahiye|wapas|nahi kiya|नहीं चाहिए|वापस|रद्द|ऑर्डर नहीं|வேண்டாம்|திருப்பி|ரத்து|ஆர்டர் செய்யவில்லை|did not order"
pay += "|ऑनलाइन|यूपीआई|ஆன்லை|யுபிஐ"
offer += "|छूट|रिफंड|मुफ्त|தள்ளுபடி|இலவச"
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
