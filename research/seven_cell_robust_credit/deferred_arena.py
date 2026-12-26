"""Instrument outside each original elapsed interval, retaining all original exit checks."""
import json
import os
from pathlib import Path
import sys

from cache_tasks import require
from deferred_meter import measure
from deferred_pressure import snapshot,COLUMNS


def capture(binary,source,kernel,mode,arm):
    libc = os.confstr("CS_GNU_LIBC_VERSION")
    require(libc.startswith("glibc ") and "malloc.arena_max" not in os.getenv("GLIBC_TUNABLES",""),"C library")
    require(arm in ["default","two"] and os.environ.get("MALLOC_ARENA_MAX")==
            ("2" if arm=="two" else None),"configuration")
    data = []
    def probe():
        data.append(snapshot())
    result = measure(binary,source,kernel,mode,True,probe)
    require(len(data)==18,"two readings per slot")
    rows = []
    for i,row in enumerate(result["slots"]):
        a,b = data[1+2*i:3+2*i]
        delta = [v-u for u,v in zip(a,b,strict=True)]
        require(len(delta)==len(COLUMNS) and delta[0]>=row["available_ns"],"covered interval")
        rows.append(delta)
    result.update(arm=arm,libc=libc,columns=COLUMNS,external=rows)
    return result


if __name__=="__main__":
    os.umask(0o077)
    report = capture(*map(Path,sys.argv[1:4]),*sys.argv[4:])
    print(json.dumps(report,sort_keys=True,separators=(",",":")))
