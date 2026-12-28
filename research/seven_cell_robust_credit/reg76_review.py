"""Reconcile scope counters, per-process intervals and paired CPU changes."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys
from lineage_source import check,digest,wire
from reg76_launch import CAP,ORDER

HERE=Path(__file__).resolve().parent
STAGES=("prepare","install","witness","actor","evidence","frontier","observer","close","drop","all")


def audit(log,order,pin):
    check(log["binary"]==pin and [r["shared"] for r in log["rows"]]==order)
    totals=[]
    for r in log["rows"]:
        check(len(r["stats"])==16 and r["cap"]==CAP)
        check(all(len(row)==10 and min(row)>0 and row[-1]>=sum(row[:-1]) for row in r["stats"]))
        check(r["size"]==901136*r["shared"])
        check(not any(int(x) for d in r["events"].values() for x in d.values()))
        check(r["peaks"]["pids.peak"]<=256 and r["peaks"]["memory.peak"]<=1<<31)
        check(r["peaks"]["memory.swap.peak"]==0)
        us=r["after"]["usage_usec"]-r["before"]["usage_usec"]
        check(us>0 and r["ns"]>0)
        sums=list(map(sum,zip(*r["stats"],strict=True)))
        totals.append(dict(mode=r["shared"],ns=r["ns"],us=us,workers=sums,
                           other_ns=1000*us-sums[-1]))
    by_mode=[]
    for mode in (0,1):
        selected=[v for v in totals if v["mode"]==mode]
        cpu=[v["us"] for v in selected]
        wall=[v["ns"] for v in selected]
        ticks=[v["workers"] for v in selected]
        peaks=[v["peaks"] for v in log["rows"] if v["shared"]==mode]
        by_mode.append(dict(n=len(cpu),cpu_us=[sum(cpu),min(cpu),max(cpu)],
                            wall_ns=[sum(wall),min(wall),max(wall)],
                            peaks={k:max(v[k] for v in peaks) for k in peaks[0]},
                            budget_ok=sum(x<=1025000 for x in cpu),seconds_ok=sum(x<=4*10**9 for x in wall),
                            workers_ns=dict(zip(STAGES,map(sum,zip(*ticks,strict=True)),strict=True)),
                            other_ns=sum(v["other_ns"] for v in selected)))
    changes=[]
    for i in range(0,len(totals),2):
        p,q=sorted(totals[i:i+2],key=lambda x:x["mode"])
        check((p["mode"],q["mode"])==(0,1))
        changes.append([p["us"]-q["us"],p["ns"]-q["ns"]])
    check(sum(v[0] for v in changes)==by_mode[0]["cpu_us"][0]-by_mode[1]["cpu_us"][0])
    return dict(source=digest(log),modes=by_mode,changes=changes,
                reduction=str(F(sum(v[0] for v in changes),by_mode[0]["cpu_us"][0])))


if __name__=="__main__":
    build=json.loads((HERE/"reg76_build.json").read_bytes())
    pin=dict(build["paths"])["meter"]
    run={}
    for name,order in (("pilot",ORDER[:2]),("full",ORDER)):
        data=json.loads((HERE/("reg76_"+name+".json")).read_bytes())
        run[name]=audit(data,order,pin)
    sys.stdout.buffer.write(wire(run))
