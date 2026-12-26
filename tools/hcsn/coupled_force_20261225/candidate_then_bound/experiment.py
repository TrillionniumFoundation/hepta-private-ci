"""Fresh paired timings on exactly the original20 frozen local edit designs."""
import os
for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[name]="1"
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import sys
from time import perf_counter
import numpy as np
import scipy
import mpmath
from fast import solve_fast,Problem
from problem import ContinuousRate
from dual import solve
from oracle import solve_oracle

HERE=Path(__file__).resolve().parent
BASE=HERE.parent/"rate_floor_edit"
PROTOCOL=json.loads((HERE/"PROTOCOL.json").read_text())
spec=importlib.util.spec_from_file_location("rate_floor_validation_helper",BASE/"experiment.py")
helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)


def run():
    output=HERE/"RESULTS_CPU3.json"
    if output.exists():
        raise FileExistsError("fresh paired panel required")
    os.sched_setaffinity(0,{3})
    started=perf_counter()
    setup=perf_counter()
    original=json.loads((BASE/"RESULTS_CPU3.json").read_text())
    designs=[r["design"] for r in original["rows"]]
    assert len(designs)==20
    operator=ContinuousRate(**PROTOCOL["operator"])
    operators=[operator]+[ContinuousRate(**{**PROTOCOL["operator"],"order":n}) for n in [96,192]]
    setup_seconds=perf_counter()-setup
    rng=np.random.default_rng(PROTOCOL["method_order_seed"])
    files=["fast.py","experiment.py","PROTOCOL.json","CHECKS.json"]
    dependencies=["problem.py","dual.py","oracle.py","interval_bound.py","experiment.py","RESULTS_CPU3.json"]
    report=dict(schema="hepta.hcsn.candidate-then-bound.panel.v1",status="running",rows=[],protocol=PROTOCOL,
        setup_seconds=setup_seconds,environment=dict(python=sys.version,numpy=np.__version__,scipy=scipy.__version__,
            mpmath=mpmath.__version__,platform=platform.platform(),affinity=sorted(os.sched_getaffinity(0)),threads=1),
        source_sha256={n:hashlib.sha256((HERE/n).read_bytes()).hexdigest() for n in files},
        dependency_sha256={n:hashlib.sha256((BASE/n).read_bytes()).hexdigest() for n in dependencies},
        numerical_dependency_sha256={n:hashlib.sha256((HERE.parent/"continuous_rate"/n).read_bytes()).hexdigest()
            for n in ["fields.py","rate.py","check.py"]})
    helper.persist(output,report)
    for design in designs:
        order=rng.permutation(PROTOCOL["methods"]).tolist()
        row=dict(design=design,method_order=order,methods={},validation={})
        for method in order:
            prep=perf_counter()
            start=design["start"]
            problem=Problem(operator,start["parameters"],start["cost_diagonal"],original["protocol"]["lower"],
                original["protocol"]["upper"],design["target"])
            prep_seconds=perf_counter()-prep
            budget={k:PROTOCOL[k] for k in ["tolerance","max_calls","max_seconds"]}
            if method=="scalar_dual":
                answer=solve(problem,**budget)
            elif method=="fast_kkt":
                answer=solve_fast(problem,**budget)
            else:
                answer=solve_oracle(problem,max_calls=budget["max_calls"],max_seconds=budget["max_seconds"])
            answer["problem_setup_seconds"]=prep_seconds
            answer["interval_seconds"]=sum(h["call_seconds"] for h in answer["history"] if h["kind"]=="interval")
            answer["search_seconds"]=answer["seconds"]-answer["interval_seconds"]
            row["methods"][method]=answer
            if answer.get("parameters") is not None:
                validation=perf_counter()
                try:
                    row["validation"][method]=helper.validate(answer["parameters"],design["target"],operators)
                except Exception as error:
                    row["validation"][method]=dict(status="failed",type=type(error).__name__,message=str(error))
                row["validation"][method]["seconds"]=perf_counter()-validation
            answer["end_to_end_seconds"]=prep_seconds+answer["seconds"]+row["validation"].get(method,{}).get("seconds",0.)
        report["rows"].append(row)
        helper.persist(output,report)
        print(json.dumps({"case":design["name"],"statuses":{m:a["status"] for m,a in row["methods"].items()},
            "seconds":{m:a["seconds"] for m,a in row["methods"].items()},"fast_gap":row["methods"]["fast_kkt"].get("gap")}),flush=True)
    allowed={"qualified","qualified_near_corner","maximum_corner","already_feasible","infeasible"}
    report.update(status="passed" if all(a["status"] in allowed for r in report["rows"] for a in r["methods"].values()) else "unqualified_cases_retained",
                  seconds=perf_counter()-started)
    helper.persist(output,report)


if __name__=="__main__":
    run()
