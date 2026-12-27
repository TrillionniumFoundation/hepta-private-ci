"""Separate process per method, per repetition. Time inference and calendar updates only."""
import json
from pathlib import Path
import resource
from statistics import median
import subprocess
import sys
import time

from delay_stream import Blend,Kernel,check,decide,fingerprint,inputs,measure,wire

METHODS=["L","direct","stream","blend"]
ORDERS=[[0,1,3,2],[1,2,0,3],[2,3,1,0],[3,0,2,1]]


def once(method,native,other,ab,c):
    groups=list(inputs(ab,c))
    long=Kernel(native)
    mix=Blend(other) if method=="blend" else None
    check(method in METHODS and len(groups)==32)
    test="auto" if method=="L" else "auto.28.16"
    wall=time.perf_counter_ns()
    cpu=time.process_time_ns()
    res={n:decide(long,mix,fit,batch,method) for n,fit,batch,_,_ in groups}
    cpu=time.process_time_ns()-cpu
    wall=time.perf_counter_ns()-wall
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    checks={}
    for n,_,_,data,expected in groups:
        v=measure(data,res[n])
        check(v==expected[test])
        checks[n]=v
    return dict(method=method,cpu_ns=cpu,wall_ns=wall,process_kib=peak,center=long.calls,
                blend=mix.calls if mix else 0,receipt=fingerprint(checks),
                labels=sum(r["labels"] for r in checks.values()))


def summarize(rows):
    check([r["method"] for r in rows]==[METHODS[i] for o in ORDERS for i in o])
    info={}
    for name in METHODS:
        sub=[row for row in rows if row["method"]==name]
        valid={k:sub[0][k] for k in ("center","blend","receipt","labels")}
        check(all(all(r[k]==v for k,v in valid.items()) for r in sub))
        for metric in ("cpu_ns","wall_ns","process_kib"):
            v=[r[metric] for r in sub]
            valid[metric]=[min(v),median(v),max(v)]
        info[name]=valid
    check(len({info[n]["receipt"] for n in METHODS[1:]})==1)
    check(len({info[n]["labels"] for n in METHODS})==1)
    check(info["L"]["center"]==info["blend"]["center"]==info["L"]["labels"])
    check(info["stream"]["center"]==info["direct"]["center"]==
          info["blend"]["center"]+info["blend"]["blend"])
    return info


def run(argv):
    rows=[]
    for seq in ORDERS:
        for j in seq:
            result=subprocess.check_output([sys.executable,"-B",__file__,METHODS[j],*argv],timeout=120)
            rows.append(json.loads(result))
    return dict(rows=rows,summary=summarize(rows))


if __name__=="__main__":
    report=once(sys.argv[1],*map(Path,sys.argv[2:])) if len(sys.argv)==6 else run(sys.argv[1:])
    sys.stdout.buffer.write(wire(report))
