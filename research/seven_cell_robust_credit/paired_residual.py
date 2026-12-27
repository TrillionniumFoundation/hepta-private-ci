"""Retrospective timing arithmetic only. Keep every original failure in the count."""
from paired_report import report,wire,MAX,check
from panel_compare import load
import sys


def isolate(r):
    table = dict(commit=lambda v:v["commit"],payment=lambda v:v["payment"],
                 both=lambda v:v["commit"]+v["payment"],exchange=lambda v:v["exchange"])
    rows = r["late"]
    result = {}
    for k,cost in table.items():
        residual = [[v["year"],v["slot"],v["total"]-cost(v)] for v in rows if v["total"]-cost(v)>MAX]
        result[k] = dict(left=len(residual),where=residual)
    check(len(rows)+r["sums"]["on_time"]==96)
    result["late_paid"] = sum(v["payment"]>0 for v in rows)
    result["late_abstain"] = len(rows)-result["late_paid"]
    result["throttled_during_b_settlement_us"] = r["sums"]["cgroup_throttle_us"]
    cpus = r["network"]["endpoints"]
    use = cpus["ac"]["cpu_us"]+cpus["b"]["cpu_us"]
    # An ideal fluid quota for six waves of 16, including all costs only
    # if the same total CPU work is required in the measured window.
    result["conditional_shared_cpu_us"] = dict(measured_year_jobs=use,fluid=6000000,
                                               permissible_ac=6000000,
                                               ac_alone=cpus["ac"]["cpu_us"])
    return result


if __name__=="__main__":
    observed = report()
    check(wire(observed)==wire(load("paired_result")))
    sys.stdout.buffer.write(wire({k:isolate(r) for k,r in observed["arms"].items()}))
