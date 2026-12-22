"""Authenticated, local-only demonstrations. Never uses the application DB or a network transport."""
import httpx
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from .db import Base,Case
from .tms import TMS, Gate, prepare,send
from .flow import opening,turn
from .rules import options,today

def simulate(scenario):
    if scenario not in ("lost","500","duplicate","pincode","silence"):
        raise ValueError("Unknown scenario")
    from .main import remind
    saved=set()
    requests=[]
    day=options(today())[1]
    def handler(request):
        requests.append(request.method)
        if request.url.path.endswith("/pincodes/999999"):
            return httpx.Response(200,json=dict(serviceable=False))
        if request.method=="GET":
            return httpx.Response(200,json=dict(next_attempt=dict(date=day,slot="morning") if saved else None,timeline=[dict(event="REATTEMPT_SCHEDULED")] if saved else []))
        if scenario=="500" and len(requests)==1:
            return httpx.Response(500)
        saved.add(request.headers["Idempotency-Key"])
        if scenario=="lost":
            raise httpx.ReadTimeout("simulated")
        return httpx.Response(200,json={})
    api=TMS("local-simulation",transport=httpx.MockTransport(handler))
    api.gate=Gate()
    engine=create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        with Session(engine,expire_on_commit=False) as db:
            d,hello=opening(dict(customer=dict(preferred_language="en"),address=dict(city="Pune"),brand="Test",reason_code="ADDRESS_ISSUE" if scenario=="pincode" else "CUSTOMER_NOT_REACHABLE"))
            c=Case(tenant="demo",awb="sample",ndr="sample",data=d,created=0)
            c.event("bot",hello)
            db.add(c)
            if scenario=="silence":
                d["reminder_delay"]=30
                for now in (31,61,91):
                    remind(c,now)
                result="No reply · "+d["state"]
            elif scenario=="pincode":
                result,_=turn(d,"Flat 7, near station, 999999",api)
            else:
                turn(d,day+" morning",api)
                _,proposal=turn(d,"yes",api)
                for _ in range(2 if scenario=="duplicate" else 1):
                    row=prepare(db,c,*proposal)
                    result=send(db,c,row,api)
                    db.commit()
            return dict(result=result,posts=requests.count("POST"),reads=requests.count("GET"),effects=len(saved),reminders=sum(e["kind"]=="reminder" for e in d["events"]),events=d["events"])
    finally:
        engine.dispose()
