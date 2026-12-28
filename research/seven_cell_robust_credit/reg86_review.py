"""Pair the fixed shared-template measurements. Keep failures and use process-group CPU."""
from fractions import Fraction as F
import json,sys
from pathlib import Path
from lineage_source import check,digest,wire
from reg76_launch import ORDER,CAP

ROOT=Path(__file__).resolve().parent


def get(k):
    return json.loads((ROOT/("reg86_"+k+".json")).read_bytes())


def interpret(rows,pins,order):
    check([z["mode"] for z in rows]==order and len(order)%2==0)
    runs=[]
    for row in rows:
        mode=row["mode"]
        data=row["reading"]
        check(data["cap"]==CAP and data["shared"]==1 and data["size"]==901136)
        check(row["binary"]==pins[("pool","one")[mode]]["program"])
        check(len(data["stats"])==16)
        check(all(len(x)==10 and min(x)>0 and sum(x[:-1])<=x[-1] for x in data["stats"]))
        check(not any(int(s) for d in data["events"].values() for s in d.values()))
        peak=data["peaks"]
        check(peak["memory.swap.peak"]==0 and peak["memory.peak"]<=2**31 and peak["pids.peak"]<=256)
        work=[sum(line) for line in zip(*data["stats"],strict=True)]
        cpu=data["after"]["usage_usec"]-data["before"]["usage_usec"]
        check(cpu>0 and data["ns"]>0)
        runs.append(dict(cpu_us=cpu,wall_ns=data["ns"],memory_ns=work[3]+work[6],
                         actor_ns=work[3],observer_ns=work[6],workers_ns=work[-1]))
    out={}
    for k in runs[0]:
        pairs=[]
        for i in range(0,len(rows),2):
            check(set(order[i:i+2])=={0,1})
            pair=[v[k] for v in runs[i:i+2]]
            pairs.append(pair[::-1] if order[i] else pair)
        x,y=map(sum,zip(*pairs,strict=True))
        leave=[F(x-a-(y-b),x-a) for a,b in pairs] if len(pairs)>1 else []
        out[k]=dict(before=x,after=y,decrease=str(F(x-y,x)),wins=sum(b<a for a,b in pairs),
                    leave=[str(min(leave)),str(max(leave))] if leave else [])
    return dict(rows=digest(rows),n=len(order)//2,paired=out,
                pass_time=[sum(z["wall_ns"]<=4*10**9 for z,k in zip(runs,order,strict=True) if k==v)
                           for v in range(2)],
                within_cpu=[sum(z["cpu_us"]<=1025000 for z,k in zip(runs,order,strict=True) if k==v)
                            for v in range(2)],
                data=runs)


if __name__=="__main__":
    pins=get("build")
    check(pins["one"]["deps"]==pins["pool"]["deps"])
    check(pins["one"]["fixture"]==pins["pool"]["fixture"])
    sys.stdout.buffer.write(wire(dict(pilot=interpret(get("pilot"),pins,ORDER[:2]),
                                      full=interpret(get("full"),pins,ORDER))))
