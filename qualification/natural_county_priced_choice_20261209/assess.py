"""Verify equal input/action costs, cold recovery, and the held-out cluster comparison."""
from pathlib import Path
import sys
import numpy as np
from county import CountyCorpus,POLICIES,PRICE,read,write
out=Path(sys.argv[1]);corpus=CountyCorpus();router=read(out/"router.json");ctrl=read(out/"ordinary.json")
cs=[c for c in corpus.cases if c["fold"]=="test"];keys=[c["id"] for c in cs];gold={c["id"]:corpus.gold(c) for c in cs}
states=sorted({c["state"] for c in cs});n=len(cs)
assert n==len(keys)==len(gold) and not set(states)&{c["state"] for c in corpus.cases if c["fold"]=="train"}
panels={};retained={}
for name in POLICIES:
    rows=ctrl[name];correct=sum(r["choice"]==gold[k] for k,r in rows.items());reads=sum(r["read"] for r in rows.values())
    for k,r in rows.items():assert r["selected_record"]=={"fips":r["choice"],"rate_bps":corpus.amount[r["choice"]]}
    panels[name]=dict(correct=correct,extra=reads,utility=(correct-PRICE*reads)/n,cases=n,total_retrievals=2*n+reads,numeric_evaluations=n+reads)
for name in ("learned",router["selected_reference"]):
    a=read(out/("live-"+name+".json"));b=read(out/("cold-"+name+".json"))
    assert a["rows"]==b["rows"]==ctrl[name] and a["receipts"]==b["receipts"] and a["before"]!=a["after"]
    assert a["after"]==b["before"]==b["after"] and a["pid"]!=b["pid"]
    assert len(a["receipts"])==sum(a["calls"].values())==3*n+2*panels[name]["extra"]
    retained[name]=dict(receipts=len(a["receipts"]),calls=a["calls"],work_units=sum(r["work_units"] for r in a["receipts"]),live_pid=a["pid"],cold_pid=b["pid"],live_ns=a["elapsed_ns"],cold_ns=b["elapsed_ns"])
draws=np.random.default_rng(8265902).integers(len(states),size=(5000,len(states)));comparisons={}
for ref in [p for p in POLICIES if p!="learned"]:
    sums={s:0. for s in states};nums={s:0 for s in states};win=loss=0
    for c in cs:
        k=c["id"];a=ctrl["learned"][k];b=ctrl[ref][k]
        delta=(int(a["choice"]==gold[k])-int(b["choice"]==gold[k]))-PRICE*(int(a["read"])-int(b["read"]))
        sums[c["state"]]+=delta;nums[c["state"]]+=1;win+=delta>0;loss+=delta<0
    vals=np.array([sums[s] for s in states]);den=np.array([nums[s] for s in states]);stat=vals[draws].sum(axis=1)/den[draws].sum(axis=1)
    comparisons[ref]=dict(delta=sum(sums.values())/n,paired_wins=win,paired_losses=loss,ci95_state_cluster=np.percentile(stat,[2.5,97.5]).tolist(),state_delta_totals=sums)
summary=dict(states=len(states),cases=n,train_cases=router["count"],price=PRICE,panels=panels,retained=retained,train_reference=router["selected_reference"],primary=comparisons[router["selected_reference"]],comparisons=comparisons)
write(out/"summary.json",summary);print({k:(v["correct"],v["extra"],v["utility"]) for k,v in panels.items()})
