"""Run against a local or deployed instance with eval hooks enabled."""

import os
import secrets

import httpx

from app.rules import options, today
from app.tms import TMS


def smoke():
    from dotenv import load_dotenv

    load_dotenv()
    base = os.getenv("APP_URL", "http://localhost:8000")
    key = os.environ["TMS_API_KEY"]
    t = TMS(key)
    e = t.request(
        "sandbox/ndr",
        dict(reason_code="CUSTOMER_NOT_REACHABLE", language="en", customer_name="Test"),
        secrets.token_hex(16),
    )
    with httpx.Client(base_url=base, timeout=35) as c:

        def post(path, **data):
            r = c.post("/api/eval/conversations" + path, json=data)
            r.raise_for_status()
            return r.json()

        thread = post("", awb=e["awb"], tms_api_key=key)
        assert thread["messages"]
        path = "/" + thread["conversation_id"] + "/messages"
        day = options(today())[1]
        assert post(path, text=day + " morning")["messages"]
        assert post(path, text="yes")["messages"]
        assert post(path, text="yes")["messages"] == []
        s = TMS(key).request("shipments/" + e["awb"])
        assert s["next_attempt"] == dict(date=day, slot="morning")
        assert sum(x["event"] == "REATTEMPT_SCHEDULED" for x in s["timeline"]) == 1
        print("PASS: opener, confirm, repeated yes, one live schedule")


if __name__ == "__main__":
    smoke()
