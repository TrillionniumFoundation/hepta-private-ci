"""Balanced fresh processes, using Linux wait4 for CPU, RSS and exit accounting."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryFile
from time import perf_counter_ns

from lineage_source import check,wire

ORDER=("ENR","ERN","NER","NRE","REN","RNE")


def timed(mode,params,stream=False):
    worker="nyc_stream_worker.py" if stream else "nyc_worker.py"
    with TemporaryFile() as out,TemporaryFile() as err:
        start=perf_counter_ns()
        with subprocess.Popen([sys.executable,"-B",worker,mode,*params],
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


def run(params,order_set=ORDER,stream=False):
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
            result,timing=timed(kind,params,stream)
            check(result==meta.setdefault(kind,result))
            runs.append([kind,timing])
    return dict(cpu=cpu,results=meta,runs=runs)


if __name__=="__main__":
    stream=sys.argv[1:2]==["--stream"]
    sys.stdout.buffer.write(wire(run(sys.argv[2 if stream else 1:],stream=stream)))
