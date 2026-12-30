"""Reconstruct all 47 physical 4 x 8 parameter states from the causal sequence of costs."""
from hashlib import sha256
from pathlib import Path
from struct import pack
import json

HERE=Path(__file__).resolve().parent
MODES=("left","right","center","outer","exposed","unexposed","alternate","fixed_shuffle")


def need(x,why):
    if not x:
        raise ValueError(why)


def choose(costs):
    return min(range(8),key=lambda i:(costs[i],i))


def verify(d=None):
    if d is None:
        d=json.loads((HERE/"order_results.json").read_bytes())
    need(d["freeze"]==sha256((HERE/"ORDER_FROZEN.sha256").read_bytes()).hexdigest(),"wrong lock")
    log=d["rows"]
    need([r["n"] for r in log]==[64]*46+[35] and len({r["domain"] for r in log})==47,"partition")
    active=[0]*8
    per=[[0]*8 for _ in range(4)]
    t=[[0]*8 for _ in range(4)]
    changes=0
    compare=[]
    hits=0
    for i,row in enumerate(log):
        k=max(0,min(3,2*row["edges"]//row["n"]-1))
        need(row["context"]==k,"context")
        if i==15:
            checkpoint=t
            need(t==d["warm15"],"checkpoint")
        expect=choose(t[k])
        f=choose(checkpoint[k]) if i>=15 else expect
        need(row["pick"]==expect and row["global_prior"]==choose(active) and row["frozen"]==f,"future leakage")
        arms=row["replay"]
        need(len(arms)==9 and all(0<=q<=min(5*row["n"],row["edges"]) and 0<=u<=q for q,u in arms),"probes")
        need([row["readings"],row["rows"]]==arms[expect],"selected costs")
        ids=dict(zip(MODES,range(8)),newton=8,online=expect,reset=0,frozen15=f,
                 best_per_case=choose([x[0] for x in arms[:8]]))
        ids["global"]=choose(active)
        compare.append({key:arms[j] for key,j in ids.items()})
        for j in range(8):
            regret=arms[j][0]-arms[ids["best_per_case"]][0]
            active[j]+=regret
            per[k][j]+=regret
        new=[[a+3*x for a,x in zip(active,v)] for v in per]
        changed=sum(a!=b for left,right in zip(new,t) for a,b in zip(left,right))
        hits+=int(changed>0)
        changes+=changed
        t=new
        raw=pack("<32f",*(x for r in t for x in r))
        receipt=row["physical"]
        need(receipt["table_sha256"]==sha256(raw).hexdigest() and changed==receipt["changed"] and
             0<=receipt["maximum_error"]<.25,"physical write")
    need(t==d["table"] and hits==d["updates"] and d["replay"]["table_sha256"]==receipt["table_sha256"],"end")
    for panel,start in [("all_trials",0),("last32",15)]:
        series=compare[start:]
        for label in compare[0]:
            q=[r[label][0] for r in series]
            a=dict(extra=sum(q),including_degrees=sum(q)+sum(r["n"] for r in log[start:]),
                   rows=sum(v[label][1] for v in series),better=sum(r["online"][0]<r[label][0] for r in series),
                   worse=sum(r["online"][0]>r[label][0] for r in series))
            need(a==d[panel][label],"cost "+panel+" "+label)
    costs=d["last32"]
    c=costs["online"]["extra"]
    best=min(costs[x]["extra"] for x in MODES)
    need(d["gates"]==dict(beat_reset=c<costs["reset"]["extra"],beat_frozen=c<costs["frozen15"]["extra"],
                          beat_best_fixed=c<best,all_topologies_exact=True,restored=True),"outcome")
    old=json.loads((HERE/"sparse_results.json").read_bytes())["editions"][-1]["replay"]
    v=d["retention"]
    need(v["action"]["output_sha256"]==old["action"]["output_sha256"] and
        not v["old_lexical"]["mismatch"] and not v["action"]["mismatch"] and
        all(v["groups"][k]["readout_sha256"]==old["groups"][k]["readout_sha256"]
            for k in ("wordnet","county")),"retention")
    return dict(tables=hits,coefficients=changes,best_minus_oracle=best-costs["best_per_case"]["extra"],
                online_excess=c-best)


if __name__=="__main__":
    print(verify())
