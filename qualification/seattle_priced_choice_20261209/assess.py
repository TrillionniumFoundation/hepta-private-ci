from collections import Counter
from pathlib import Path
import sys
import numpy as np
from study import OWNER_POLICIES, POLICIES, Weather, load, write

w=Weather();out=Path(sys.argv[1]);arms=load(out/"ordinary.json");cases=[c for c in w.cases if c["fold"]=="test"];n=len(cases);months=sorted({c["month"] for c in cases})
assert n==144 and len(months)==24
truth={}
for c in cases:
    a,b=c["first"],c["second"];x,y=w.values[a],w.values[b]
    truth[c["case_id"]]=min(a,b) if x==y else a if (x>y)==(c["direction"]=="higher") else b
panels={};retained={}
for name in POLICIES:
    rows=arms[name];assert set(rows)==set(truth)
    counts=Counter()
    for key,v in rows.items():
        correct=v["choice"]==truth[key];before=v["stop"]==truth[key]
        counts.update(correct=int(correct),reads=int(v["read"]),stop_correct=int(before),corrected=int(correct and not before),
                      harmed=int(not correct and before),unnecessary=int(v["read"] and before))
        assert v["record"]==w.terminal[v["choice"]]
    assert counts["harmed"]==0
    panels[name]={**counts,"utility":(counts["correct"]-.2*counts["reads"])/n}
for name in OWNER_POLICIES:
    live=load(out/("live-"+name+".json"));cold=load(out/("cold-"+name+".json"));reads=panels[name]["reads"]
    assert live["rows"]==cold["rows"]==arms[name] and live["receipts"]==cold["receipts"]
    assert live["before"]!=live["after"]==cold["before"]==cold["after"] and live["pid"]!=cold["pid"]
    assert live["calls"]==cold["calls"] and len(live["receipts"])==3*n+2*reads
    retained[name]=dict(committed=len(live["receipts"]),replayed=len(cold["receipts"]),calls=live["calls"],live_ns=live["elapsed_ns"],cold_ns=cold["elapsed_ns"],live_pid=live["pid"],cold_pid=cold["pid"],work_units=sum(r["work_units"] for r in live["receipts"]))
indexes=np.random.default_rng(82690221).integers(len(months),size=(5000,len(months)))
def compare(a,b):
    by={m:0 for m in months};ws=ls=0;terms={}
    for c in cases:
        k=c["case_id"];u,v=arms[a][k],arms[b][k]
        plus=int(u["choice"]==truth[k])-int(v["choice"]==truth[k]);reads=int(u["read"])-int(v["read"])
        delta=5*plus-reads;ws+=delta>0;ls+=delta<0;by[c["month"]]+=delta
        group=("both_read" if u["read"] else "both_stop") if u["read"]==v["read"] else ("first_only_read" if u["read"] else "second_only_read")
        d=terms.setdefault(group,Counter());d.update(n=1,correct_delta=plus,read_delta=reads,fifth_units=delta)
    scores=np.array([by[m] for m in months]);result=scores[indexes].sum(axis=1)/(5*n)
    return dict(first=a,second=b,utility_delta=sum(by.values())/(5*n),wins=ws,losses=ls,
                ci95_month_cluster=np.percentile(result,[2.5,97.5]).tolist(),paired_decomposition=terms)
summary=dict(cases=n,months=len(months),price=.2,utility=panels,retained=retained,
             primary=compare("empirical_midpoint","uniform_midpoint"),
             secondary=[compare(a,b) for a,b in (("empirical_map","empirical_midpoint"),("uniform_map","uniform_midpoint"),("empirical_map","uniform_map"),("quarter_map","empirical_map"))])
write(out/"summary.json",summary);print({k:(v["correct"],v["reads"],v["utility"]) for k,v in panels.items()})
