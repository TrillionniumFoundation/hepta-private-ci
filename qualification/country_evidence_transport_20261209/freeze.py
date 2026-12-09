"""Freeze disjoint public comparisons with both provable and unresolved order."""
from decimal import Decimal, ROUND_FLOOR
from pathlib import Path
import csv,hashlib,json
ROOT=Path(__file__).resolve().parent
def h(s):return hashlib.sha256(s.encode()).hexdigest()
def freeze():
 rows=list(csv.DictReader((ROOT/"source/gapminder-health-income.csv").open()))
 assert len(rows)==187 and len({r["country"] for r in rows})==187
 vals={r["country"]:Decimal(r["health"]) for r in rows if r["health"]}
 ordered=sorted(vals,key=lambda c:h("hepta-country-value-v1:"+c))
 pairs=sorted(((a,b) for a in ordered for b in ordered if a!=b),key=lambda x:h("hepta-country-pair-v1:"+x[0]+"~"+x[1]))
 used=set();tasks=[];truth={}
 for i in range(36):
  category=["known","mid_right","known","mid_wrong"][i%4]
  direction=["higher","lower","lower","higher"][(i+i//4)%4]
  for a,b in pairs:
   if a in used or b in used:continue
   x,y=vals[a],vals[b];lo=(y/5).to_integral_value(rounding=ROUND_FLOOR)*5;hi=lo+5;mid=(lo+hi)/2
   if x in [y,lo,hi,mid]:continue
   known=(x<lo or x>hi)
   klass="known" if known else "mid_right" if (x>mid)==(x>y) else "mid_wrong"
   if category!=klass:continue
   used.update([a,b]);break
  else:raise RuntimeError("insufficient unique qualifying countries")
  key=f"country-q{i:03d}";order=sorted([a,b],key=lambda c:h(key+":"+c))
  winner=a if (x>y)==(direction=="higher") else b
  tasks.append({"id":key,"split":"development" if i<12 else "test","exact_country":a,"interval_country":b,"display_order":order,"direction":direction})
  truth[key]={"winner":winner,"stratum":klass,"a":str(x),"b":str(y),"lower":str(lo),"upper":str(hi)}
 assert len(used)==72 and len(tasks)==36
 for name,v in [("tasks.json",tasks),("score_only.json",truth)]:
  (ROOT/name).write_text(json.dumps(v,indent=2,sort_keys=True,ensure_ascii=False)+"\n")
if __name__=="__main__":freeze()
