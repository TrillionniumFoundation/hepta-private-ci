"""Audit the preregistered value / clock / clock / value series after the release check."""
import json

from cache_tasks import require
from deferred_compare import read,receipt,scope
from settle_release_check import IMAGE

COLUMNS = ["wall_ns","usage_us","throttled_us","periods","throttles",
           "cpu_some_us","io_some_us","memory_some_us","io_full_us","memory_full_us"]


def audit(prefix="release",image=IMAGE):
    panels = []
    late = []
    shifts = []
    for i,mode in enumerate(["value","clock","clock","value"]):
        receipt(mode)
        key = prefix+str(i)
        result = scope(key,mode,image)
        data = read(key)
        require(data["arm"]=="default" and data["libc"].startswith("glibc "),"allocator")
        require(data["columns"]==COLUMNS,"diagnostics")
        for task,values in zip(data["slots"],data["external"],strict=True):
            row = dict(zip(COLUMNS,values,strict=True))
            require(all(type(v)==int and v>=0 for v in values) and
                    row["wall_ns"]>=task["available_ns"] and row["usage_us"]>0,"interval")
            # Both CPU endpoints are sampled after the main controller counters.
            # The later interval has no containment ordering versus the first.
            shifts.append(row["usage_us"]-task["scope_us"])
            if not task["on_time"]:
                late.append(dict(batch=i,mode=mode,slot=task["slot"],elapsed_ns=task["available_ns"],
                                 cpu_us=task["scope_us"],pressure=[row[name+"_some_us"]
                                 for name in ("cpu","io","memory")]))
        require(sum(v[1] for v in data["external"])<=
                data["final"]["cpu"]["usage_usec"]-data["initial"]["cpu"]["usage_usec"],"probe CPU")
        panels.append(dict(mode=mode,**result))
    timely = sum(p["timely"] for p in panels)
    require(timely+len(late)==32,"coverage")
    return dict(image=image,probe_shift_us=[min(shifts),max(shifts)],batches=panels,late=late,timely=timely,passed=timely==32,
                total_cpu_us=sum(p["cpu_us"] for p in panels),total_ns=sum(p["sum_ns"] for p in panels))


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True,indent=2))
