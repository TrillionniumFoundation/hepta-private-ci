"""Summarize every local edit and retain the negative timing comparison."""
from collections import Counter
import hashlib
import json
from pathlib import Path
from statistics import median
import numpy as np


def run():
    here=Path(__file__).resolve().parent
    source=here/"RESULTS_CPU3.json"
    report=json.loads(source.read_text())
    ordinary=[r for r in report["rows"] if r["design"]["category"]=="ordinary"]
    pairs=[]
    for row in ordinary:
        a,b=row["methods"]["dual"],row["methods"]["slsqp"]
        pairs.append(dict(case=row["design"]["name"],gap=a["gap"],
            objective_difference=a["quadratic"]-b["quadratic"],
            raw_oracle_objective_difference=a["quadratic"]-b["raw_quadratic"],
            parameter_difference=float(np.linalg.norm(np.array(a["parameters"])-b["parameters"])),
            total_time_ratio=a["seconds"]/b["seconds"],search_time_ratio=a["search_seconds"]/b["search_seconds"],
            dual_calls=a["evaluation_attempts"],oracle_calls=b["evaluation_attempts"]))
    methods={}
    for method in ["dual","slsqp"]:
        methods[method]=dict(statuses=dict(Counter(r["methods"][method]["status"] for r in report["rows"])),
            median_total_seconds=median(r["methods"][method]["seconds"] for r in ordinary),
            median_search_seconds=median(r["methods"][method]["search_seconds"] for r in ordinary),
            median_interval_seconds=median(r["methods"][method]["interval_seconds"] for r in ordinary),
            median_evaluation_calls=median(r["methods"][method]["evaluation_attempts"] for r in ordinary))
    validation=[v for r in report["rows"] for v in r["validation"].values()]
    result=dict(status=report["status"],cases=len(report["rows"]),ordinary_cases=len(ordinary),
        methods=methods,pairs=pairs,setup_seconds=report["setup_seconds"],panel_seconds=report["seconds"],
        max_gap=max(p["gap"] for p in pairs),
        max_abs_objective_difference=max(abs(p["objective_difference"]) for p in pairs),
        max_parameter_difference=max(p["parameter_difference"] for p in pairs),
        median_dual_to_slsqp_total_ratio=median(p["total_time_ratio"] for p in pairs),
        median_dual_to_slsqp_search_ratio=median(p["search_time_ratio"] for p in pairs),
        dual_faster_cases=sum(p["total_time_ratio"]<1 for p in pairs),
        validation_outputs=len(validation),higher_order_floor_failures=sum(not v["higher_order_floor_observed"] for v in validation),
        bvp_floor_failures=sum(not v["bvp_floor_observed"] for v in validation),
        max_log_rate_refinement=max(v["absolute_log_rate_refinement"] for v in validation),
        max_bvp_log_rate_difference=max(v["bvp_log_rate_difference"] for v in validation),
        source_sha256={"RESULTS_CPU3.json":hashlib.sha256(source.read_bytes()).hexdigest(),
            "summarize.py":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},
        scope="Local three-parameter convex rate-floor edit; exact stored quadrature surrogate bounds, numerical continuum checks; no task learning or speed advantage established.")
    (here/"SUMMARY_CPU3.json").write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ["pairs","source_sha256"]},indent=2))


if __name__=="__main__":
    run()
