"""Frozen20-case local rate-floor edit panel; task-learning claims are excluded."""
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
from problem import ContinuousRate,Problem
from dual import solve
from oracle import solve_oracle

HERE=Path(__file__).resolve().parent
PROTOCOL=json.loads((HERE/"PROTOCOL.json").read_text())
spec=importlib.util.spec_from_file_location("continuous_rate_independent_check",HERE.parent/"continuous_rate/check.py")
reference=importlib.util.module_from_spec(spec);spec.loader.exec_module(reference)


def cases(operator):
    corner=np.array([PROTOCOL["lower"][0],PROTOCOL["upper"][1],PROTOCOL["upper"][2]])
    maximum=operator.evaluate(corner)["log_rate"]
    rows=[]
    starts={r["name"]:r for r in PROTOCOL["starts"]}
    for start in PROTOCOL["starts"]:
        initial=operator.evaluate(np.array(start["parameters"]))["log_rate"]
        for fraction in PROTOCOL["ordinary_target_fractions"]:
            target=(1-fraction)*initial+fraction*maximum
            rows.append(dict(name=f"{start['name']}_fraction_{fraction}",start=start,
                target=dict(kind="log_rate",value=target),fraction=fraction,category="ordinary"))
    for edge in PROTOCOL["edge_cases"]:
        start=starts[edge["start"]]
        initial=operator.evaluate(np.array(start["parameters"]))["log_rate"]
        if edge["kind"]=="maximum_corner":
            target=dict(kind="maximum_corner")
        else:
            target=dict(kind="log_rate",value=(initial+np.log(edge["rate_factor"]) if edge["kind"]=="already_feasible"
                else maximum+np.log(edge["maximum_rate_factor"])))
        rows.append(dict(name=edge["start"]+"_"+edge["kind"],start=start,target=target,category=edge["kind"]))
    assert len(rows)==PROTOCOL["cases"]
    return rows


def validate(parameters,target,operators):
    x=np.array(parameters)
    answer=[operator.evaluate(x) for operator in operators]
    bvp=reference.backward_bvp(operators[-1],x)
    target_values=[]
    for operator in operators:
        target_values.append(target["value"] if target["kind"]=="log_rate" else operator.evaluate(np.array([0.,1.,1.]))["log_rate"])
    bvp_target=target["value"] if target["kind"]=="log_rate" else -np.log(reference.backward_bvp(operators[-1],np.array([0.,1.,1.]))["mean_time"])
    residuals=[value-target_values[j] for j,value in enumerate([r["log_rate"] for r in answer])]
    bvp_residual=-np.log(bvp["mean_time"])-bvp_target
    return dict(orders=[op.order for op in operators],log_rates=[r["log_rate"] for r in answer],
        log_rate_surplus=residuals,bvp=bvp,bvp_log_rate_surplus=float(bvp_residual),
        higher_order_floor_observed=bool(residuals[-1]>=0),bvp_floor_observed=bool(bvp_residual>=0),
        absolute_log_rate_refinement=max(abs(r["log_rate"]-answer[-1]["log_rate"]) for r in answer),
        bvp_log_rate_difference=abs(-np.log(bvp["mean_time"])-answer[-1]["log_rate"]))


def persist(path,report):
    temporary=path.with_suffix(".tmp")
    temporary.write_text(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+"\n")
    temporary.replace(path)


def run():
    output=HERE/"RESULTS_CPU3.json"
    if output.exists():
        raise FileExistsError("fresh local-edit panel output required")
    os.sched_setaffinity(0,{3})
    started=perf_counter()
    setup=perf_counter()
    operator=ContinuousRate(**PROTOCOL["operator"])
    operators=[operator]+[ContinuousRate(**{**PROTOCOL["operator"],"order":order})
        for order in PROTOCOL["validation_orders"]]
    designs=cases(operator)
    setup_seconds=perf_counter()-setup
    files=["problem.py","interval_bound.py","dual.py","oracle.py","experiment.py","PROTOCOL.json","CHECKS.json"]
    report=dict(schema="hepta.hcsn.local-rate-floor-edit.panel.v1",status="running",rows=[],protocol=PROTOCOL,
        setup_seconds=setup_seconds,environment=dict(python=sys.version,numpy=np.__version__,scipy=scipy.__version__,
            mpmath=mpmath.__version__,platform=platform.platform(),affinity=sorted(os.sched_getaffinity(0)),threads=1),
        source_sha256={n:hashlib.sha256((HERE/n).read_bytes()).hexdigest() for n in files},
        dependency_sha256={n:hashlib.sha256((HERE.parent/"continuous_rate"/n).read_bytes()).hexdigest()
            for n in ["fields.py","rate.py","check.py"]},
        timing_scope="Shared immutable operator setup separately; alternating method order; all search and final interval work retained.")
    persist(output,report)
    for index,design in enumerate(designs):
        row=dict(design=design,methods={},validation={})
        order=["dual","slsqp"] if index%2==0 else ["slsqp","dual"]
        row["method_order"]=order
        for method in order:
            start=design["start"]
            current=Problem(operator,start["parameters"],start["cost_diagonal"],PROTOCOL["lower"],PROTOCOL["upper"],design["target"])
            answer=(solve(current,**PROTOCOL["dual"]) if method=="dual" else
                    solve_oracle(current,max_calls=PROTOCOL["dual"]["max_calls"],max_seconds=PROTOCOL["dual"]["max_seconds"]))
            answer["interval_seconds"]=sum(h["call_seconds"] for h in answer["history"] if h["kind"]=="interval")
            answer["search_seconds"]=answer["seconds"]-answer["interval_seconds"]
            row["methods"][method]=answer
            if answer.get("parameters") is not None:
                validation_started=perf_counter()
                try:
                    row["validation"][method]=validate(answer["parameters"],design["target"],operators)
                except Exception as error:
                    row["validation"][method]=dict(status="failed",error_type=type(error).__name__,error=str(error))
                row["validation"][method]["seconds"]=perf_counter()-validation_started
        report["rows"].append(row)
        persist(output,report)
        print(json.dumps({"case":design["name"],"dual_status":row["methods"]["dual"]["status"],
            "slsqp_status":row["methods"]["slsqp"]["status"],"gap":row["methods"]["dual"].get("gap"),
            "dual_seconds":row["methods"]["dual"]["seconds"],"slsqp_seconds":row["methods"]["slsqp"]["seconds"]}),flush=True)
    allowed={"qualified","already_feasible","infeasible","maximum_corner"}
    report.update(status="passed" if all(a["status"] in allowed for r in report["rows"] for a in r["methods"].values()) else "unqualified_cases_retained",
                  seconds=perf_counter()-started)
    persist(output,report)


if __name__=="__main__":
    run()
