"""Restart the app between scheduling, sending and escalation.

The default runs in a temporary SQLite database. TEST_POSTGRES_URL must point
to a dedicated, migrated test database. This test creates synthetic cases.
"""

import os
import subprocess
import sys
import uuid
from cryptography.fernet import Fernet


def test_process_restart(tmp_path):
    env = dict(
        os.environ,
        APP_KEY=Fernet.generate_key().decode(),
        RUN=uuid.uuid4().hex,
        DATABASE_URL=os.getenv(
            "TEST_POSTGRES_URL", "sqlite:///" + str(tmp_path / "test.db")
        ),
    )
    if "TEST_POSTGRES_URL" not in env:
        env.pop("RENDER", None)
    prefix = """
import os,time
from sqlalchemy import select
from app import main as m
from app.db import Base,engine,Session,Case,Intent
from app.tms import prepare
run=os.environ["RUN"]
def get(db, label):
    return db.scalar(select(Case).filter_by(awb=run+label))
"""

    def run(code, delay):
        subprocess.run(
            [sys.executable, "-c", prefix + code],
            check=True,
            env=dict(env, REMINDER_MINUTES=str(delay)),
        )

    run(
        """
Base.metadata.create_all(engine)
for label in ["silent","pending"]:
    awb=run+label
    m.start(dict(awb=awb,ndr_id=awb,customer=dict(phone=awb,preferred_language="en"),
        brand="Test",reason_code="CUSTOMER_REFUSED",address=dict(city="Delhi")),"test")
with Session() as db:
    silent=get(db,"silent")
    assert silent.data["reminder_due"] <= time.time()
    c=get(db,"pending")
    c.data["state"]="writing"
    m.cancel_followup(c.data)
    row=prepare(db,c,"rto",{"reason":"declined"})
    row.attempts=1
    row.due=time.time()-10
    db.commit()
""",
        0,
    )
    run(
        """
calls=[]
class Reconcile:
    def __init__(self,*args):pass
    def request(self,path):
        calls.append(path)
        return {"status":"RTO_CONFIRMED","timeline":[{"event":"RTO_CONFIRMED"}]}
m.TMS=Reconcile
m.maintenance()
assert calls==["shipments/"+run+"pending"]
with Session() as db:
    d=get(db,"silent").data
    assert "reminder_due" not in d and "escalation_due" in d
    assert sum(x["kind"]=="reminder" for x in d["events"])==1
    c=get(db,"pending")
    assert c.data["outcome"]=="rto"
    assert db.scalar(select(Intent).filter_by(case=c.id)).status=="ok"
""",
        999,
    )
    run(
        """
m.maintenance()
m.maintenance()
with Session() as db:
    d=get(db,"silent").data
    assert "escalation_due" not in d and d["state"]=="needs_ops"
    for k in ("reminder","unanswered"):
        assert sum(e["kind"]==k for e in d["events"])==1
""",
        999,
    )
