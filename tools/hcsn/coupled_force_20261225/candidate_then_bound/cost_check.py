"""Compare full global-bound qualification with a truly minimal primal-only check."""
import hashlib
import json
import os
from pathlib import Path
from statistics import median
from time import perf_counter,process_time
import numpy as np
from fast import Problem
from problem import ContinuousRate
from interval_bound import evaluate as full
from primal_interval import evaluate as primal


def run():
    here=Path(__file__).resolve().parent
    output=here/"COST_CHECKS.json"
    if output.exists():
        raise FileExistsError("fresh cost evidence required")
    os.sched_setaffinity(0,{3})
    protocol=json.loads((here/"COST_PROTOCOL.json").read_text())
    panel=json.loads((here/"RESULTS_CPU3.json").read_text())
    selected=[r for r in panel["rows"] if r["design"].get("fraction") in [.1,.95]]
    assert len(selected)==8
    operator=ContinuousRate(order=48)
    rng=np.random.default_rng(protocol["order_seed"])
    rows=[]
    for row in selected:
        design=row["design"];start=design["start"];candidate=row["methods"]["fast_kkt"]
        problem=Problem(operator,start["parameters"],start["cost_diagonal"],[0,0,0],[.8,1,1],design["target"])
        x=np.array(candidate["parameters"])
        for repeat in range(protocol["repeats"]):
            measurements={}
            answers={}
            order=rng.permutation(protocol["methods"]).tolist()
            for method in order:
                wall,cpu=perf_counter(),process_time()
                answer=(full(problem,x,multiplier=candidate["multiplier"]) if method=="full_primal_dual_interval" else primal(problem,x))
                measurements[method]=dict(seconds=perf_counter()-wall,cpu_seconds=process_time()-cpu)
                answers[method]=answer
            a,b=answers["full_primal_dual_interval"],answers["minimal_primal_only_interval"]
            assert all(a[key]==b[key] for key in ["psi","constraint","quadratic","feasible"])
            rows.append(dict(case=design["name"],repeat=repeat,order=order,measurements=measurements,
                identical_primal_ranges=True,ratio=measurements["full_primal_dual_interval"]["seconds"]/measurements["minimal_primal_only_interval"]["seconds"]))
    result=dict(status="passed",protocol=protocol,rows=rows,
        median_full_to_primal_wall_ratio=median(r["ratio"] for r in rows),
        median_full_seconds=median(r["measurements"]["full_primal_dual_interval"]["seconds"] for r in rows),
        median_primal_only_seconds=median(r["measurements"]["minimal_primal_only_interval"]["seconds"] for r in rows),
        source_sha256={name:hashlib.sha256((here/name).read_bytes()).hexdigest()
            for name in ["primal_interval.py","cost_check.py","COST_PROTOCOL.json","RESULTS_CPU3.json"]})
    output.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ["rows","source_sha256","protocol"]},indent=2))


if __name__=="__main__":
    run()
