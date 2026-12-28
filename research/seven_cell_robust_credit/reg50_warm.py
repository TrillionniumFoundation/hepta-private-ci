"""Paired resident runs. Counters and all output maps are reconstructed on every call."""
from pathlib import Path
import os
import sys

from lineage_source import GEN,check,digest,wire
from reg50_source import SITES,sample
from reg50_timer import ORDER
from reg50_worker import clockbook,execute,setup


def run(ab,c,wheel,native,extra,lib,sig):
    legal=sorted(os.sched_getaffinity(0))
    cpu=legal[1] if len(legal)>1 else legal[0]
    os.sched_setaffinity(0,{cpu})
    bindings={k:setup(k,wheel,native,extra,lib,sig) for k in "ENR"}
    shared={(s,g):sample(ab,s,g,c)[0] for s in SITES for g in GEN}
    original=digest(list(shared.values()))
    results={}
    runs=[]
    for order in (*ORDER,*reversed(ORDER)):
        for k in order:
            t=clockbook()
            answer=execute(k,bindings[k],lambda s,g:shared[s,g],t)
            check(results.setdefault(k,answer)==answer)
            runs.append([k,{p:t[p] for p in ("fit","query","update","output")}])
    check(original==digest(list(shared.values())))
    return dict(cpu=cpu,outputs=digest(results),inputs=original,runs=runs)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:7]),sys.argv[7])))
