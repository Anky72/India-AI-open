"""Only allowlisted intent hints cross the network, never raw utterances."""

import json
import os
import re
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict


class Guess(BaseModel):
    model_config = ConfigDict(strict=True, extra="ignore")
    intent: Literal["reattempt", "rto", "payment-mode", "unknown"]
    date_expression: str | None
    slot: Literal["morning", "afternoon", "evening"] | None
    wants_prepaid: bool
    abusive: bool
    off_topic: bool


def mask(text):
    if re.search(
        r"\d|address|street|road|lane|flat|landmark|sector|house|building|apartment|pin|near|पता|முகவரி|@|nagar|colony|park|block|tower",
        text,
        re.I,
    ):
        return ""
    allowed = set(
        "deliver delivery retry again later next early late come visit reschedule before after midday noon dawn dusk cash card digital money reject decline refuse refused send back keep parcel package unwanted unavailable available away home change time please want dont not can cannot".split()
    )
    words = re.findall(r"\w+", text.lower())
    return " ".join(words) if words and set(words) <= allowed else ""


def extract(text, d):
    key = os.getenv("ANTHROPIC_API_KEY")
    hints = mask(text)
    if not key or not hints:
        return None
    try:
        result = httpx.post(
            "https://api.anthropic.com/v1/messages",
            timeout=4,
            headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
            json=dict(
                model=os.getenv("LLM_MODEL", "claude-haiku-5-5"),
                max_tokens=160,
                system="Return JSON only matching "
                + json.dumps(Guess.model_json_schema())
                + ". Use null for missing values. Never infer consent.",
                messages=[dict(role="user", content=hints)],
            ),
        ).json()
        for k in ("input_tokens", "output_tokens"):
            d[k] = d.get(k, 0) + result["usage"][k]
        return Guess.model_validate_json(result["content"][0]["text"])
    except (ValueError, httpx.HTTPError, KeyError, IndexError, TypeError):
        return None
