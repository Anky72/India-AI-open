"""Run locally with a synthetic feed, real rate gate and isolated SQLite storage."""
import os,sys,time
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory
import httpx
from cryptography.fernet import Fernet
from sqlalchemy import create_engine,func,select
from sqlalchemy.orm import sessionmaker
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import main
from app.db import Base,Case
from app.tms import Gate,TMS

def sweep(size=2000):
 from collections import deque
 times=deque()
 peak=0
 def response(req):
  nonlocal peak
  assert req.method=="GET" and req.url.path.endswith('/ndr')
  now=time.monotonic()
  while times and times[0]<=now-60:times.popleft()
  times.append(now)
  peak=max(peak,len(times))
  page=int(req.url.params["page"])
  n=int(req.url.params["per_page"])
  data=[dict(awb=f"A{i}",ndr_id=f"N{i}",brand="Test",customer=dict(phone=f"test{i}",preferred_language="en"),address=dict(city="Delhi"),reason_code="CUSTOMER_NOT_REACHABLE") for i in range((page-1)*n,min(page*n,size))]
  return httpx.Response(200,json=dict(data=data,next_page=page+1 if page*n<size else None))
 with TemporaryDirectory() as folder:
  engine=create_engine("sqlite:///"+folder+"/sweep.db")
  try:
   Base.metadata.create_all(engine)
   with patch.object(main,"Session",sessionmaker(engine,expire_on_commit=False)),patch.dict(os.environ,APP_KEY=Fernet.generate_key().decode(),OUTREACH_LIMIT=str(size+1)):
    client=TMS("batch",True,transport=httpx.MockTransport(response))
    client.gate=Gate()
    repeats=[]
    for event in client.feed():
     assert main.ingest(event,"batch")
     if len(repeats)<3: repeats.append(event)
    for event in repeats:assert main.ingest(event,"batch")
    with main.Session() as db:
     total=db.scalar(select(func.count()).select_from(Case))
    assert total==size and peak<=24
    return dict(pages=(size+49)//50,cases=total,replays=len(repeats),peak=peak)
  finally:engine.dispose()
if __name__=="__main__":
 print(sweep())
