"""Recount the eight complete observations and preserve the initial failed batch."""
import json

from cache_tasks import require
from deferred_compare import read,scope,receipt,PINS

SCHEDULE = [("value","default"),("value","two"),("clock","two"),("clock","default"),
            ("clock","default"),("clock","two"),("value","two"),("value","default")]


def check():
    image = read("opt2_build")["sha"]
    fail = read("arena3_failure")
    require(fail["slot"]==fail["index"]==3 and fail["exit"]==101 and not fail["complete_report"]
            and fail["arm"]=="default" and fail["mode"]=="clock","initial failure")
    for mode in PINS:
        receipt(mode)
    summary = {}
    slow = []
    for i,(mode,config) in enumerate(SCHEDULE):
        name = "arena"+str(i)+("retry" if i==3 else "")
        a = scope(name,mode,image)
        r = read(name)
        require(r["arm"]==config and r["libc"].startswith("glibc "),"configuration")
        row = summary.setdefault(mode+"_"+config,dict(cpu_us=0,wall_ns=0,worst_ns=0,passed=0,n=0))
        row["n"] += 8
        row["passed"] += a["timely"]
        row["cpu_us"] += a["cpu_us"]
        row["wall_ns"] += a["sum_ns"]
        row["worst_ns"] = max(row["worst_ns"],a["available_ns"][1])
        for slot,reading in zip(r["slots"],r["external"],strict=True):
            v = dict(zip(r["columns"],reading,strict=True))
            require(v["wall_ns"]>=slot["available_ns"] and len(v)==10,"interval")
            if not slot["on_time"]:
                slow.append(dict(batch=i,slot=slot["slot"],arm=config,mode=mode,ns=slot["available_ns"],
                                 cpu_us=slot["scope_us"],cpu_some=v["cpu_some_us"],io_some=v["io_some_us"],
                                 memory_some=v["memory_some_us"],throttles=slot["throttles"]))
    require(len(summary)==4 and all(a["n"]==16 for a in summary.values()),"comparison")
    cost = all(summary[m+"_two"][k]<summary[m+"_default"][k]
               for m in PINS for k in ["cpu_us","worst_ns"])
    timely = sum(summary[m+"_two"]["passed"] for m in PINS)==32
    return dict(incomplete=[fail],completed_comparison=summary,late=slow,
                all_two_on_time=timely,paired_cost_comparison=cost,passed=timely,
                supports_reduced_cost=timely and cost and fail["complete_report"])


if __name__=="__main__":
    print(json.dumps(check(),sort_keys=True,indent=2))
