"""Deterministic original-domain cases. Labels identify exact boundaries, not qualification claims."""
import copy
from control_prepare_plan_protocol import candidate, digest, feasibility, plan_record, prefix, reservations

MAX=(1<<63)-1
MIN=-(1<<63)
USIZE=(1<<64)-1


def raw_cases():
 rows=[]
 def add(name,value):rows.append((name,value))
 for n in (0,1,2,31,32,127,128,129,1<<32,1<<63,USIZE):
  ids=tuple("abstain" if i==0 else f"candidate-{i:03}" for i in range(n)) if n<=128 else ()
  add(f"prefix-count-{n}",prefix(tuple(reversed(ids)),count=n))
 for n in (0,1,32,33,1<<32,1<<63,USIZE):add(f"reservation-count-{n}",prefix(reservations=n))
 for now,deadline,expiry in ((0,1,1),(0,USIZE,USIZE),(USIZE-1,USIZE,USIZE),(USIZE,USIZE,USIZE),(1,1,3),(2,1,3),(1,USIZE,2)):
  add(f"time-{now}-{deadline}-{expiry}",prefix(now=now,deadline=deadline,expiry=expiry))
 for evaluation,profile,deadline in ((0,0,0),(0,1,0),(1,0,0),(1,1,0)):
  add(f"prefix-error-order-{evaluation}-{profile}-{deadline}",prefix(evaluation=evaluation,profile=profile,deadline=deadline))
 add("stable-duplicate-candidates",prefix(("work","abstain","work","A","a","A")))
 add("maximum-candidate-ID",prefix(("z"*128,"a"*127,"abstain","a"*128)))
 snapshot=tuple((f"owner-{i:02}",0) for i in range(32))
 for n in (0,1,2,31,32,33,1<<32,1<<63,USIZE):
  owners=tuple(f"owner-{i:02}" for i in range(n)) if n<=32 else ()
  add(f"owner-count-{n}",candidate(owners=tuple(reversed(owners)),snapshot=snapshot,counts=(n,1,1)))
 for n in (0,1,2,63,64,65,1<<32,1<<63,USIZE):
  payloads=tuple(range(1,n+1)) if n<=64 else ()
  add(f"payload-count-{n}",candidate(payloads=tuple(reversed(payloads)),counts=(1,n,1)))
 for n in (0,1,2,31,32,33,1<<32,1<<63,USIZE):
  costs=tuple((f"axis-{i:02}",i) for i in range(n)) if n<=32 else ()
  add(f"cost-count-{n}",candidate(costs=tuple(reversed(costs)),counts=(1,1,n)))
 for value in (MIN,MIN+1,-1,0,1,MAX-1,MAX):
  add(f"signed-cost-{value}",candidate(costs=(("cpu",value),)))
 add("plan-before-duplicate",candidate(previous="work",plan=0))
 add("duplicate-before-owner-limit",candidate(previous="work",owners=(),counts=(USIZE,1,1)))
 add("owner-limit-before-payload",candidate(owners=(),payloads=(),counts=(33,65,1)))
 add("payload-before-cost-limit",candidate(payloads=(),costs=(),counts=(1,65,33)))
 add("abstain-with-payload",candidate(name="abstain"))
 add("abstain-empty-payload",candidate(name="abstain",payloads=()))
 add("abstain-zero-payload-priority",candidate(name="abstain",payloads=(0,)))
 add("zero-payload-before-owner-duplicate",candidate(owners=("ready","ready"),payloads=(0,)))
 add("owner-duplicate",candidate(owners=("ready","ready")))
 add("payload-duplicate",candidate(payloads=(2,1,2)))
 add("cost-duplicate-before-negative",candidate(costs=(("cpu",MAX),("cpu",MIN))))
 add("negative-before-unknown-owner",candidate(owners=("absent",),costs=(("cpu",-1),)))
 add("unknown-owner-sorted-first",candidate(owners=("z","a")))
 for readiness in (0,1,2):add(f"readiness-{readiness}",candidate(snapshot=(("ready",readiness),)))
 add("ready-set-duplicate-source",candidate(snapshot=(("ready",2),("ready",0))))
 add("candidate-ID-128",candidate(name="a"*128,owners=("z"*128,),snapshot=(("z"*128,0),),costs=(("c"*128,MAX),),payloads=tuple(range(1,65))))

 for n in (1,2,31,32):
  add(f"reservation-full-{n}",reservations(tuple((f"axis-{i:02}",MAX,i) for i in reversed(range(n)))))
 for endowment in (MIN,-1,0,1,MAX):
  for floor in (MIN,-1,0,1,MAX):
   add(f"reservation-value-{endowment}-{floor}",reservations((("cpu",endowment,floor),)))
 add("reservation-duplicate-before-negative",reservations((("z",-1,0),("a",MAX,0),("a",0,0))))
 add("reservation-first-canonical-invalid",reservations((("z",0,1),("a",-1,0))))
 add("reservation-max-ID",reservations(tuple((f"{i:02}"+"a"*126,MAX,0) for i in reversed(range(32)))))
 for n in (1,2,31,128):
  for axes in (1,2,32):
   limits=tuple((f"axis-{i:02}",MAX) for i in range(axes))
   values=tuple(("abstain" if j==0 else f"candidate-{j:03}",
      tuple((axis,0 if j==0 else j) for axis,_ in limits)) for j in range(n))
   add(f"feasibility-full-{n}-{axes}",feasibility(values,limits))
 for limit in (0,1,MAX):
  for cost in (0,1,MAX):
   for abstain_cost in (0,1):
    add(f"resource-{limit}-{cost}-{abstain_cost}",feasibility(
     (("abstain",(("cpu",abstain_cost),)),("work",(("cpu",cost),))),(("cpu",limit),)))
 add("missing-before-unknown",feasibility((("abstain",(("z",0),)),),(("cpu",1),)))
 add("first-missing-axis",feasibility((("abstain",(("c",0),)),),(("a",1),("b",1),("c",1))))
 add("unknown-after-complete-axes",feasibility((("abstain",(("cpu",0),("y",0),("z",0))),),(("cpu",1),)))
 add("no-abstain",feasibility((("work",(("cpu",0),)),),(("cpu",1),)))
 add("prior-rejection-then-missing",feasibility((("abstain",(("cpu",0),)),("b",(("cpu",2),)),("c",())),(("cpu",1),)))
 add("prior-acceptance-then-unknown",feasibility((("abstain",(("cpu",0),)),("b",(("cpu",0),)),("c",(("cpu",0),("z",0)))),(("cpu",1),)))
 axes=tuple((f"{i:02}"+"x"*126,MAX) for i in range(32))
 values=tuple(("abstain" if j==0 else f"c{j:03}"+"x"*124,tuple((axis,j) for axis,_ in axes)) for j in range(128))
 add("maximum-frame-full-ID",feasibility(values,axes))
 names=tuple(f"{i:02}"+"r"*126 for i in range(32))
 add("candidate-all-fields-at-cap",candidate(name="w"*128,owners=tuple(reversed(names)),
  snapshot=tuple((name,0) for name in names),payloads=tuple(range(64,0,-1)),
  costs=tuple((name,MAX-i) for i,name in reversed(tuple(enumerate(names))))))
 assert len({name for name,_ in rows})==len(rows)
 return rows

def plans():
 rows=[]
 def add(name,plan):rows.append((name,plan_record(plan)))
 def base(count=3,axes=2,owners=1,payloads=1,long=False):
  axis_names=[f"{i:02}"+("a"*126 if long else "") for i in range(axes)]
  owner_names=[f"owner-{i:02}" for i in range(owners)]
  return dict(required=owner_names,candidates=[
   dict(name="abstain" if j==0 else f"c{j:03}"+("x"*124 if long else ""),
    costs=[(axis,0 if j==0 else j) for axis in reversed(axis_names)],
    owners=list(reversed(owner_names)),payloads=[] if j==0 else list(range(payloads,0,-1)))
   for j in reversed(range(count))],
   reservations=[(axis,MAX,0) for axis in reversed(axis_names)])
 for count in (1,2,17,128):
  for axes in (1,7,32):
   for owners in (0,1,32):
    add(f"whole-{count}-{axes}-{owners}",base(count,axes,owners,64))
 add("whole-all-max-identifiers",base(128,32,32,64,True))
 source=base()
 edits=[
  ("eval-zero",lambda p:p.update(evaluation=0)),
  ("profile-zero",lambda p:p.update(profile=0)),
  ("both-digest-zero",lambda p:p.update(evaluation=0,profile=0,deadline=0)),
  ("deadline-equal",lambda p:p.update(deadline=100)),
  ("clock-before-snapshot",lambda p:p.update(now=99,evaluation=0)),
  ("clock-expired",lambda p:p.update(now=USIZE)),
  ("empty-candidates",lambda p:p.update(candidates=[])),
  ("candidate-limit",lambda p:p.update(candidates=[copy.deepcopy(p["candidates"][0]) for _ in range(129)])),
  ("empty-reservations",lambda p:p.update(reservations=[])),
  ("reservation-limit",lambda p:p.update(reservations=p["reservations"]*17)),
  ("plan-zero",lambda p:p["candidates"][0].update(plan=0)),
  ("duplicate-candidate",lambda p:p["candidates"].append(copy.deepcopy(p["candidates"][0]))),
  ("owner-limit",lambda p:p["candidates"][0].update(owners=["owner-00"]*33)),
  ("payload-limit",lambda p:p["candidates"][0].update(payloads=[1]*65)),
  ("cost-limit",lambda p:p["candidates"][0].update(costs=[("00",0)]*33)),
  ("abstain-payload",lambda p:p["candidates"][-1].update(payloads=[1])),
  ("zero-payload",lambda p:p["candidates"][0].update(payloads=[0])),
  ("duplicate-owner",lambda p:p["candidates"][0].update(owners=["owner-00"]*2)),
  ("duplicate-payload-public-error",lambda p:p["candidates"][0].update(payloads=[1,1])),
  ("duplicate-cost-before-negative",lambda p:p["candidates"][0].update(costs=[("00",MIN),("00",MAX)])),
  ("negative-cost",lambda p:p["candidates"][0].update(costs=[("00",MIN),("01",0)])),
  ("unknown-owner",lambda p:p["candidates"][0].update(owners=["unknown"])),
  ("duplicate-reservation",lambda p:p["reservations"].append(p["reservations"][0])),
  ("negative-endowment",lambda p:p.update(reservations=[("00",MIN,0),("01",MAX,0)])),
  ("negative-floor",lambda p:p.update(reservations=[("00",MAX,MIN),("01",MAX,0)])),
  ("floor-exceeds",lambda p:p.update(reservations=[("00",0,1),("01",MAX,0)])),
  ("missing-before-unknown",lambda p:p["candidates"][0].update(costs=[("z",0)])),
  ("unknown-resource",lambda p:p["candidates"][0]["costs"].append(("z",0))),
  ("no-abstain",lambda p:p["candidates"].pop()),
  ("all-resources-exhausted",lambda p:p.update(reservations=[("00",MAX,MAX),("01",MAX,MAX)])),
  ("missing-snapshot-owner",lambda p:p.update(summaries=[])),
  ("stale-snapshot-owner",lambda p:p.update(summaries=[("owner-00",0,0,USIZE)],maximum_age=1)),
  ("degraded-snapshot-owner",lambda p:p.update(summaries=[("owner-00",1,99,USIZE)])),
  ("unavailable-snapshot-owner",lambda p:p.update(summaries=[("owner-00",2,99,USIZE)])),
 ]
 for name,edit in edits:
  plan=copy.deepcopy(source);edit(plan);add("whole-"+name,plan)
 assert len({name for name,_ in rows})==len(rows)
 return rows
