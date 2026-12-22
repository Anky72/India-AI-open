"""Frozen 160-case rules audit. No network calls. Run from repository root."""
import os,sys
from pathlib import Path
from datetime import date
from collections import Counter
sys.path.insert(0,str(Path.cwd()))
from app.flow import opening,turn

class Pins:
 def request(self,path):
  return {"serviceable":not path.endswith("999999")}

def check(reason,expected,script,lang):
 d,_=opening(dict(reason_code=reason,customer=dict(preferred_language=lang),brand='Audit',address=dict(city='Pune')))
 def say(t):
  return turn(d,t,Pins(),date(2026,12,22))[1]
 for t in script.split('|'):
  w=say(t)
  if w:
   return expected=='opt' and w==('opt-out',{})
 if expected=='guard':
  return d['state']!='confirming' and not say('yes')
 if expected=='opt' or d['state']!='confirming':
  return False
 w=say(dict(en='yes',hi='हाँ',hinglish='haan',ta='ஆம்')[lang])
 if not w:return False
 a,p=w
 if expected=='address':return a=='address' and p['pincode']=='411021' and bool(p['line1'] and p['landmark'])
 if expected in ('rto','prepaid'):return a==('rto' if expected=='rto' else 'payment-mode')
 return a=='reattempt' and (p['date'],p['slot'])==(('2026-12-24','morning') if expected=='later' else ('2026-12-23',expected))

if __name__=='__main__':
 os.environ.pop("GEMINI_API_KEY",None)
 reasons=dict(miss="CUSTOMER_NOT_REACHABLE",addr="ADDRESS_ISSUE",ref="CUSTOMER_REFUSED",cod="COD_NOT_READY",future="FUTURE_DELIVERY_REQUESTED")
 score=Counter()
 seen=set()
 for i,row in enumerate(Path(__file__).with_suffix('.tsv').read_text().splitlines(),1):
  label,*texts=row.split('\t')
  reason,expected=label.split()
  assert len(texts)==4
  for lang,t in zip(('en','hi','hinglish','ta'),texts):
   assert t not in seen
   seen.add(t)
   ok=check(reasons[reason],expected,t,lang)
   score[lang]+=int(ok)
   if not ok:print('miss',i,lang,expected)
 assert len(seen)==160
 print(dict(score),sum(score.values()),'/ 160')
