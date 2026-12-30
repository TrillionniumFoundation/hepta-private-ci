"""Independent integer checks for already committed Calls4 slots; no graph/solver execution."""
from fractions import Fraction
KINDS=("text","image","speech","video")
AXES=("dense_macs","neural_calls","events","output_bytes")
MAX=(32,2,2,8)
LIMITS=(4726272,4,619,68688)
COST={"text.initialize":(1048576,1,64,0),"text.advance":(16384,1,1,0),"text.readout":(0,0,0,1),
 "image.initialize":(254464,1,28,0),"image.readout":(58368,1,0,3136),
 "speech.initialize":(655360,1,64,0),"speech.readout":(270336,1,0,16384),
 "video.initialize":(729088,1,256,0),"video.advance":(182272,1,64,0),"video.readout":(229376,1,0,12288),
 "wait":(0,0,0,0)}
PRICE=(100,1000000,100000,100)
def vec(d):return tuple(d[k] for k in AXES)
def action(kind,p):
 if p==MAX[KINDS.index(kind)]:return None
 return kind+"."+("initialize" if p==0 else "advance" if kind in ("text","video") and p%2==0 else "readout")
def spent(p):
 out=[0,0,0,0]
 for k,n in zip(KINDS,p):
  for i in range(n):
   for a,v in enumerate(COST[action(k,i)]):out[a]+=v
 return tuple(out)
def holding(p):
 total=0
 for k,n,m in zip(KINDS,p,MAX):
  for i in range(n,m):
   x=Fraction.from_float(.02)*sum(a*b for a,b in zip(COST[action(k,i)],PRICE))
   total+=-(-x.numerator//x.denominator)+256
 return total
def slot_fee(p,label):return 1000000+holding(p)+sum(a*b for a,b in zip(COST[label],PRICE))
def audit_slots(state,check,prefix):
 p=[0,0,0,0];tail=False;fees=0
 for i,row in enumerate(state["slots"]):
  label=row["action"];expected=slot_fee(p,label)
  check(prefix+"/slot/"+str(i),row["slot"]==i and row["progress_before"]==p and row["fee_ticks"]==expected)
  fees+=expected
  if label!="wait":
   k,operation=label.split(".");j=KINDS.index(k)
   check(prefix+"/legal/"+str(i),not tail and action(k,p[j])==label)
   p[j]+=1;record=row["physical_records"][0]
   check(prefix+"/physical/"+str(i),len(row["physical_records"])==1
     and record["process_id"]==k and record["action"]==operation
     and vec(record["quoted_cost"])==vec(record["observed_cost"])==COST[label]
     and record["outcome"]==("stopped" if p[j]==MAX[j] else "succeeded"))
  else:
   tail=True;check(prefix+"/empty-wait/"+str(i),not row["physical_records"])
  check(prefix+"/post/"+str(i),row["progress_after"]==p and row["tail_mode"]==tail
    and row["tail_remaining"]==(35-i if tail else 0) and all(a<=b for a,b in zip(spent(p),LIMITS)))
 check(prefix+"/totals",state["progress"]==p and state["slot"]==len(state["slots"])
    and state["slot_fee_ticks"]==fees and state["tail_mode"]==tail
    and state["tail_remaining"]==(36-len(state["slots"]) if tail else 0))
 return dict(progress=p,fees=fees,spent=dict(zip(AXES,spent(p))))
