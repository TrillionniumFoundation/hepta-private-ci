"""Per-stage repeated measurements. Bind the parent and both sets of generated weights."""
from pathlib import Path
from collections import defaultdict
import sys,os,resource
from time import process_time_ns as cpu,monotonic_ns as mono
import json
import numpy as np
from reg93_memory import restore
from reg93_run import reference
from reg95_core import train
from reg98_core import FRESH,STAGES,update,sample,state
from lineage_source import digest,check,wire


def profile():
    out=[]
    expected={row[0]:row[3] for i in range(4)
              for row in json.loads(Path(f"reg98_fresh{i}.json").read_bytes())}
    check(sorted(expected)==list(FRESH))
    data={s:sample(s) for s in FRESH}
    before={s:restore(train(data[s][:24],s,8)) for s in FRESH}
    for turn in range(3):
        timings=defaultdict(lambda:[0,0,0,0,0,0])
        totals=defaultdict(list)
        pins=[]
        for j in range(len(FRESH)):
            seed=FRESH[(31*j+43*turn)%len(FRESH)]
            rows=data[seed]
            a=b=before[seed]
            result=[]
            for idx,n in enumerate(STAGES):
                table=rows[:n]
                batch=table[-8:] if idx else table
                clock=timings[n]
                for arm in ((0,1) if (j+idx+turn)%2 else (1,0)):
                    if arm==1 and not idx:
                        continue
                    t0,t1=cpu(),mono()
                    if arm:
                        b=train(table,seed,8,b)
                    else:
                        a,m=update(a,batch,seed,not idx)
                    dt,wall=cpu()-t0,mono()-t1
                    check(dt>0 and wall>0)
                    clock[3*arm]+=dt
                    clock[3*arm+1]+=wall
                    clock[3*arm+2]=max(clock[3*arm+2],dt)
                    totals[(n,arm)].append(dt)
                a,b=restore(a),restore(b)
                result.append([state(a),state(b),digest(json.loads(reference(table)))])
            check(digest(result)==expected[seed])
            pins.append([seed,digest(result)])
        for n in STAGES:
            for arm in (0,1):
                values=sorted(totals[n,arm])
                check(len(values)==(0 if n==24 and arm==1 else 128))
                timings[n]+=([values[63],values[121],values[126]] if values else [0,0,0])
        out.append(dict(stage=dict(timings),pins=digest(sorted(pins))))
    check(len({r["pins"] for r in out})==1)
    r=resource.getrusage(resource.RUSAGE_SELF)
    return dict(runs=out,numpy=np.__version__,threads=len(list(Path("/proc/self/task").iterdir())),
                context=[r.ru_nvcsw,r.ru_nivcsw],faults=[r.ru_minflt,r.ru_majflt])


if __name__=="__main__":
    sys.stdout.buffer.write(wire(profile()))
