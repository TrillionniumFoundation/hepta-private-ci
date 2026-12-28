"""Balanced fresh processes, using Linux wait4 for CPU, RSS and exit accounting."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryFile
from time import perf_counter_ns

from lineage_source import check,wire

ORDER=("EPVH","PHEV","HVPE","VEHP")
SPLIT=("EPKLJD","PLEDKJ","LDPJEK","DJLKPE","JKDELP","KEJPDL")


def timed(mode,params):
    with TemporaryFile() as out,TemporaryFile() as err:
        start=perf_counter_ns()
        with subprocess.Popen([sys.executable,"-B","lineage_worker.py",mode,*params],
                              stdout=out,stderr=err,stdin=subprocess.DEVNULL) as p:
            pid,status,u=os.wait4(p.pid,0)
            wall=perf_counter_ns()-start
            check(pid==p.pid)
            p.returncode=os.waitstatus_to_exitcode(status)
            if p.returncode:
                err.seek(0)
                raise ValueError(err.read().decode(errors="replace")[-1100:])
        out.seek(0)
        x=json.load(out)
    check(x["mode"]==mode)
    meter=dict(user=round(u.ru_utime*1e6),system=round(u.ru_stime*1e6),
               peak=u.ru_maxrss,wall=wall,timing=x.pop("timing"))
    return x,meter


def run(params,order_set=ORDER):
    env=os.environ
    for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
        check(env[k]=="1")
    legal=sorted(os.sched_getaffinity(0))
    cpu=legal[1] if len(legal)>1 else legal[0]
    os.sched_setaffinity(0,{cpu})
    meta={}
    runs=[]
    for order in (*order_set,*reversed(order_set)):
        for kind in order:
            result,timing=timed(kind,params)
            check(result==meta.setdefault(kind,result))
            runs.append([kind,timing])
    return dict(cpu=cpu,results=meta,runs=runs)


if __name__=="__main__":
    if sys.argv[1:2]==["--split"]:
        sys.stdout.buffer.write(wire(run(sys.argv[2:],SPLIT)))
    else:
        sys.stdout.buffer.write(wire(run(sys.argv[1:])))
