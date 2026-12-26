"""Prespecified exact paired summaries. No model, optimization, or DP."""
from fractions import Fraction as F
from contract import PAIRS, LAWS
from value_io import need
def pair_name(a,b):return a+"_minus_"+b
def difference_summary(new,old,root,counts):
 need(len(new)==len(old) and 0<=root<len(new),"complete paired axes")
 signs={"positive":0,"zero":0,"negative":0};worst=best=None;wi=bi=None;rd=None
 for i,(x,y) in enumerate(zip(new,old)):
  d=x-y;counts["paired_exact_value_difference_rows"]+=1
  signs["positive" if d>0 else "negative" if d<0 else "zero"]+=1
  if worst is None or d<worst:worst,wi=d,i
  if best is None or d>best:best,bi=d,i
  if i==root:rd=d
 return {"states":len(new),"sign_counts":signs,"root_delta":str(rd),"worst_delta":str(worst),
         "worst_state_index":wi,"best_delta":str(best),"best_state_index":bi}
def action_matrix(new,old):
 need(len(new)==len(old),"complete action axes");m=[[0]*6 for _ in range(6)]
 for a,b in zip(new,old):m[b][a]+=1
 return {"rows":"subtracted arm action","columns":"first arm action","matrix":m,
         "changed":sum(m[i][j] for i in range(6) for j in range(6) if i!=j)}
def aggregate(reports):
 grouped={"all_exposed_177":list(reports)}
 for rec in reports:grouped.setdefault(rec["source_group_key"],[]).append(rec)
 out={}
 for group,rows in grouped.items():
  laws={}
  for law in LAWS:
   pairs={}
   for a,b in PAIRS:
    key=pair_name(a,b);rs={"positive":0,"zero":0,"negative":0};ss=dict(rs)
    total=F(0);wr=ws=None;wrid=wsid=None
    for row in rows:
     s=row["values"][law]["pairs"][key];d=F(s["root_delta"])
     rs["positive" if d>0 else "negative" if d<0 else "zero"]+=1;total+=d
     for sign in ss:ss[sign]+=s["sign_counts"][sign]
     if wr is None or d<wr:wr,wrid=d,row["case_id"]
     v=F(s["worst_delta"])
     if ws is None or v<ws:ws,wsid=v,{"case_id":row["case_id"],"state_index":s["worst_state_index"]}
    pairs[key]={"worlds":len(rows),"root_sign_counts":rs,"root_delta_sum_exact":str(total),
     "root_delta_mean_exact":str(total/len(rows)),"root_delta_mean_float_for_display":float(total/len(rows)),
     "worst_root_delta_exact":str(wr),"worst_root_case_id":wrid,"all_state_sign_counts":ss,
     "worst_state_delta_exact":str(ws),"worst_state_location":wsid}
   laws[law]=pairs
  actions={}
  for a,b in PAIRS:
   key=pair_name(a,b);m=[[0]*6 for _ in range(6)]
   for row in rows:
    for i in range(6):
     for j in range(6):m[i][j]+=row["action_changes"][key]["matrix"][i][j]
   actions[key]={"rows":b,"columns":a,"matrix":m,
    "changed":sum(m[i][j] for i in range(6) for j in range(6) if i!=j)}
  out[group]={"worlds":len(rows),"states":sum(r["states"] for r in rows),"laws":laws,"action_changes":actions}
 return out
