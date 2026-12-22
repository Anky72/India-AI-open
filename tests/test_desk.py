import unittest
from types import SimpleNamespace
from app import metrics as m

def case(source="auto",created=0,**fields):
 data=dict(source=source,state="started",events=[dict(kind="bot",at=created)],draft={},action="",reason="CUSTOMER_NOT_REACHABLE")
 data.update(fields)
 return SimpleNamespace(created=created,data=data)

class Desk(unittest.TestCase):
 def test_scope(self):
  rows=[case(),case('eval'),case('demo',86400),case('auto',86400)]
  self.assertEqual(m.scope(rows,'auto','1970-01-02','1970-01-02'),[rows[-1]])
  self.assertEqual(m.scope(rows,'demo','',''),[rows[2]])
  self.assertEqual(len(m.scope(rows,'','','')),4)

 def test_funnel(self):
  a=case(outcome="address",finished=8,events=[dict(kind=k) for k in ("bot","customer","confirmed","timeline match")])
  a.data["events"][-1]["value"]=True
  b=case(outcome="rto",finished=10,events=[dict(kind=k) for k in ("bot","customer","confirmed","ops")])
  data={}
  m.summary([a,b,case()],data)
  self.assertEqual(list(data["stages"].values()),[3,3,2,2,2,1])
  self.assertEqual(data["exposure"],[150,200])
  self.assertEqual(data["verified"],1)
  self.assertTrue(data["within_budget"])
  self.assertEqual(data["self_service"],1)

 def test_handover(self):
  c=case(action="address",draft={"line1":"private","landmark":"private"},result="pincode",state="collecting",attempt=2)
  h=m.handover(c)
  self.assertNotIn("private",str(h))
  self.assertIn("pincode",h["next"].lower())
  self.assertEqual(h["attempt"],2)
  self.assertEqual(h["collected"],["line1","landmark"])

 def test_faults(self):
  from app.demo import simulate
  for scenario in ("lost","500","duplicate"):
   report=simulate(scenario)
   self.assertEqual(report["effects"],1)
   self.assertEqual(report["posts"],2 if scenario=="500" else 1)
   self.assertEqual(report["reads"],0 if scenario=="duplicate" else 1)
  self.assertEqual(simulate("pincode")["effects"],0)
  self.assertEqual(simulate("silence")["reminders"],1)

 def test_queue(self):
  item=case(events=[],attempt=2,attempted_at="1970-01-01T00:00:00Z")
  self.assertEqual(m.priority(item,900)["sla"],"Due soon")
  self.assertEqual(m.priority(item,1801)["sla"],"Overdue")
  self.assertGreater(m.priority(item,1801)["rank"],m.priority(case(),1801)["rank"])
  item.data.update(events=[dict(kind="bot",at=400)],write="pending")
  self.assertEqual(m.priority(item,8000)["sla"],"On time")
  self.assertEqual(m.priority(item,8000)["level"],"High")
  self.assertEqual(m.priority(case(),8000)["sla"],"Unknown")

 def test_sweep(self):
  from eval.sweep import sweep
  report=sweep(101)
  self.assertEqual(report,dict(pages=3,cases=101,replays=3,peak=3))
