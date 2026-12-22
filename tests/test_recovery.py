from test_flow import state, play
import pytest

@pytest.mark.parametrize('negative',["actually no mornings","no, not tomorrow morning","kal subah nahi aa paunga","நாளை காலை வராதீர்கள்","कल सुबह मत आना"])
def test_rejection(negative):
 d=state()
 play(d,"tomorrow morning")
 assert play(d,negative)[1] is None
 assert d['state']!='confirming'
 assert play(d,"yes")[1] is None
 play(d,"tomorrow evening")
 assert play(d,"yes")[1][1]["slot"]=="evening"

def test_paid():
 d=state("COD_NOT_READY")
 assert play(d,"I have already paid online")[1] is None and d["state"]=="needs_ops"

def test_correction():
 d=state("ADDRESS_ISSUE")
 play(d,"Flat 22, near museum, 411021")
 play(d,"Yes but change it to flat 54")
 assert play(d,"yes")[1][1]["line1"]=="flat 54"

def test_alternative():
 d=state()
 play(d,"I won't be available tomorrow morning. Come the day after in the evening")
 assert d["draft"]["date"]=="2026-12-26" and d["draft"]["slot"]=="evening"

def test_clock():
 d=state()
 play(d,"tomorrow after 6 pm")
 assert d["draft"]["slot"]=="evening"

@pytest.mark.parametrize("text",["Please stop contacting me or calling me","Do not send me any more texts","mujhe phone ya message mat karna","मुझे फोन या मैसेज मत करना","இனி எனக்கு தகவல் அனுப்பாதீர்கள்","please don't text or call me"])
def test_combined_opt(text):
 assert play(state(),text)[1]==('opt-out',{})

@pytest.mark.parametrize("text",["stop by my place or call me","Should I stop messages or wait?","do not stop messaging me","bus stop ke paas"])
def test_safe_stop(text):
 assert not play(state(),text)[1]

@pytest.mark.parametrize("text",["Never send the parcel back or cancel it","பார்சலை ரத்து செய்யாதீர்கள் தயவு செய்து","पैसे वापस कब आएंगे","Online payment isn't possible here","I am out on Friday morning","Friday evening or night delivery"])
def test_no_risky_proposal(text):
 d=state()
 assert play(d,text)[1] is None and d['state']!='confirming'
 assert play(d,'yes')[1] is None

@pytest.mark.parametrize("text",["இதை நான் ஆர்டர் செய்யவே இல்லை","यह सामान ऑर्डर मैंने नहीं किया है"])
def test_disputed_order(text):
 d=state()
 assert play(d,text)[1] is None and d['state']=='confirming' and d["action"]=="rto"

@pytest.mark.parametrize("text",["ஆர்டர் நாங்கள் செய்யவில்லை","அந்த ஆர்டர் நான் பண்ணவில்லை"])
def test_tamil_negative_verb(text):
 d=state()
 assert play(d,text)[1] is None and d['action']=='rto'

from test_api import client

def test_isolated_lab_and_filtered_api(client):
 c,writes=client
 assert c.post("/api/simulate/lost").status_code==401
 c.headers["Authorization"]="Bearer test"
 assert c.post("/api/simulate/lost").json()["effects"]==1
 assert c.post("/api/simulate/unknown").status_code==422
 assert not c.get("/api/ops").json()["cases"] and not writes
 c.post("/api/demo",json=dict(reason="CUSTOMER_REFUSED",language="en"))
 c.post("/api/eval/conversations",json=dict(awb="eval",tms_api_key="dummy"))
 for source in ["demo","eval"]:
  report=c.get("/api/ops",params=dict(source=source)).json()
  assert len(report["cases"])==1 and report["cases"][0]["source"]==source
  assert report["costs"]["stages"]["Cases"]==1
  assert report["cases"][0]["priority"]["sla"]=="Unknown"
  assert "handover" in c.get("/api/ops/"+report["cases"][0]["id"]).json()
