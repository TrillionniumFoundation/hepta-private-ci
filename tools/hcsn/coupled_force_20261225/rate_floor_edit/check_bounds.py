"""Audit residual lower bounds and serialized gap rounding without rewriting formal results."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import numpy as np
from problem import Problem,ContinuousRate
from interval_bound import evaluate
from dual import solve,outward_gap


def run():
    here=Path(__file__).resolve().parent
    out=here/"BOUND_AUDIT.json"
    if out.exists():
        raise FileExistsError("fresh bound audit required")
    original=json.loads((here/"RESULTS_CPU3.json").read_text())
    gap_rows=[]
    for row in original["rows"]:
        result=row["methods"]["dual"]
        if "gap" not in result:
            continue
        exact=Fraction.from_float(result["upper_bound"])-Fraction.from_float(result["lower_bound"])
        old_exact=Fraction.from_float(result["gap"])==exact
        hardened=outward_gap(result["upper_bound"],result["lower_bound"])
        assert Fraction.from_float(hardened)>=exact
        assert old_exact and hardened<=1e-8
        gap_rows.append(dict(case=row["design"]["name"],original_subtraction_exact=old_exact,
                            original_gap=result["gap"],outward_gap=hardened))
    rng=np.random.default_rng(2026122617)
    for _ in range(100):
        a,b=np.sort(np.exp(rng.uniform(-40,20,2)))
        exact=Fraction.from_float(float(b))-Fraction.from_float(float(a))
        assert Fraction.from_float(outward_gap(float(b),float(a)))>=exact
    operator=ContinuousRate(order=16)
    base=np.array([.5,.3,.6]);corner=np.array([0.,1.,1.]);diagonal=np.array([1.,2.,.5])
    target=(operator.evaluate(base)["log_rate"]+operator.evaluate(corner)["log_rate"])/2
    problem=Problem(operator,base,diagonal,[0,0,0],[.8,1,1],dict(kind="log_rate",value=target))
    problem.initialize(operator.evaluate(corner))
    poor_inner=evaluate(problem,base,multiplier=1.)
    oracle=json.loads((here/"CHECKS.json").read_text())["independent_oracle"]["objective"]
    assert poor_inner["lagrangian"][0]>oracle
    assert poor_inner["residual_adjusted_lower"]<=oracle
    near=np.array([1e-14,.3,.6])
    near_audit=evaluate(problem,near,multiplier=1.)
    assert near_audit["normal_cone_residual"][0][0]>0
    hardened=solve(problem)
    assert hardened["status"]=="qualified" and hardened["gap"]<=1e-8
    result=dict(status="passed",original_panel_unchanged=True,original_gaps=gap_rows,
        random_rounding_pairs=100,poor_inner_point=poor_inner,
        near_boundary_interior_point=near_audit,hardened_solver_real_edit=hardened,
        oracle_objective=oracle,
        interpretation="A raw approximate Lagrangian can exceed the primal optimum; the residual correction is essential. Near-boundary interior points are not treated as exact bound-active coordinates.",
        source_sha256={name:hashlib.sha256((here/name).read_bytes()).hexdigest()
            for name in ["dual.py","interval_bound.py","check_bounds.py","RESULTS_CPU3.json"]})
    out.write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print(json.dumps({"status":"passed","original_gap_count":len(gap_rows),
        "raw_poor_inner_lagrangian":poor_inner["lagrangian"],"adjusted_lower":poor_inner["residual_adjusted_lower"],
        "oracle_objective":oracle,"hardened_gap":hardened["gap"]}))


if __name__=="__main__":
    run()
