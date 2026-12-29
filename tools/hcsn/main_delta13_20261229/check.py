"""Reconcile four R2 weight records and verify NDU and renewal CPU reruns."""
from pathlib import Path
import sys
import json
import zipfile
from hashlib import sha256
import numpy as np
from ..main_delta11_20261229.check import blob,check
from ..analytic_q42_20261229.plan import nearest,PUB
from ..main_delta12_20261229.check import HEAD as BASE

HERE=Path(__file__).resolve().parents[3]/"research/hcsn_main_delta13_20261229"
HEAD="47bb63e2d91d9511447086115368cbf6d1381b4c"
AN="tools/hcsn/analytic_target_20261229"
DYN="experiments/multimodal_output_portfolio"


def read(p):
    return json.loads(p.read_bytes())


def identity(path):
    return sha256(path.read_bytes()).hexdigest()


def sources(root,section):
    for name,pin in section["source_sha256"].items():
        check(identity(root/name)==pin,name)


def reconcile(records,scope):
    lock=read(PUB/"LOCK.json")
    first=records[0]
    rows=[]
    for r in records:
        check(r["qualification_revision"]==2 and r["all_checks_passed"] and r["passed"]==r["checked"]==41,"R2")
        check(first["source_sha256"]==r["source_sha256"],"sources")
        w=r["weights"]
        check(w["rates"]==first["weights"]["rates"] and w["baseline"]==first["weights"]["baseline"],"input")
        u=np.asarray(w["final_positive"],dtype="<f8")
        q=nearest(u)[0]
        check(np.array_equal(u,first["weights"]["final_positive"]) and q==lock["coefficients"],"F64 and Q42")
        rows.append(dict(environment=r["environment"],f64=sha256(u.tobytes()).hexdigest(),
                         max_abs=float(np.max(abs(u-first["weights"]["final_positive"]))),
                         q42_equal_to_lock=q==lock["coefficients"],drift=r["construction"]["constraints"]["maximum_absolute_anchor_drift"]))
    return dict(scope=scope,runs=rows)


def verify(root,num,out):
    s=read(HERE/"SOURCES.json")
    check(s["base"]==BASE and s["commit"]==HEAD and s["commits"][-1]==HEAD and len(set(s["commits"]))==10,"range")
    check(len(s["changes"])==len({x["filename"] for x in s["changes"]})==69,"count")
    n=sum(len(blob(root,x["filename"],x["sha"])) for x in s["changes"])
    h={k:sha256(blob(num,k,b)).hexdigest() for k,b in s["num"].items()}
    cpu=read(HERE/"CPU_a.json")
    check(cpu["pass"] is True and cpu["exit"]==0 and len(h)==cpu["untouched"]==40,"package")
    check(cpu["runner"]==h["tools/hcsn/qualification_20261229/run_cpu.py"] and
          len(cpu["manifest"])==18 and all(h[n]==v for n,v in cpu["manifest"].items()),"bindings")
    check(len(cpu["details"])==6 and all(v["passed"] for v in cpu["details"].values()),"sections")
    for k,v in [("analytic_target",41),("theta_memory",42)]:
        x=cpu["details"][k]
        check(x["checks_n"]==x["record_passed"]==x["record_checked"]==v,k)
    check(cpu["details"]["torch_long_duration"]["tests"]==4,"torch")
    local=read(out/"analytic_a.json")
    cloud=read(root/"research/hcsn_rollover_theta_20261229/cloud_analytic_portable/RESULTS.json")
    check(cloud["source_unchanged_after"] and cloud["all_checks_passed"] and cloud["section"]["passed"],"cloud")
    sources(num,cloud)
    sources(num/AN,local)
    compared=reconcile([local,read(root/AN/"RESULTS.portable_v2.json"),cloud["section"]["result"]],
                       ["current CPU","upstream CPU","archived Colab CPU"])
    stochastic=read(out/"stochastic_a.json")
    sources(num,stochastic)
    check(stochastic["checked"]==stochastic["passed"]==1195 and stochastic["all_passed"]
          and not stochastic["failures"] and all(stochastic["source_unchanged"].values())
          and stochastic["qualifier_sha256"]==identity(num/"tools/hcsn/stochastic_renewal_20261229/qualify.py"),"lift")
    model=read(out/"moment_a/QUALIFICATION.json")
    sources(root/DYN/"moment_ndu_risk_20261229",model)
    cases=model["cases"]
    check(len(cases)==128 and model["all_passed"] and all(x["passed"] for x in cases),"moment")
    z=model["unrestricted_monotonicity_counterexample"]
    check(z["passed"] and z["rare_high_outcome_gradient"]<0 and z["range_four_factor"]<1<z["global_factor"],"negative")
    guard=root/DYN/"hia_budget_guard_20261229"
    execution=read(guard/"NATIVE_EXECUTION_V2.json")["result"]
    check(execution["planned_workload_complete"] and not execution["adopted"],"budget")
    return dict(commit=HEAD,changes=69,bytes=n,cpu_sections=len(cpu["details"]),compared=compared,
                renewal=stochastic["passed"],counterexample=stochastic["pathwise_N_le_T_counterexample"],
                moment_cases=len(cases),moment_peak_root=max(t["matrix_root_difference"] for t in cases),
                moment_peak_derivative=max(t["gradient_error"] for t in cases),counterexample_risk=z,
                archived_budget_cases=len(read(guard/"workload.json")["cases"]),budget_outcome=execution["outcome"])


if __name__=="__main__":
    print(json.dumps(verify(*map(Path,sys.argv[1:])),indent=2))
