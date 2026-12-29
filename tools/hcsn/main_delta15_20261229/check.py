"""Recompute Q48 mass, moment and policy diagnostics from a pinned tree."""
from pathlib import Path
import sys,json
from fractions import Fraction as R
import numpy as np
from ..main_delta11_20261229.check import check,blob
from ..main_delta13_20261229.check import read,identity,sources
from ..main_delta14_20261229.check import HEAD as BASE

HEAD="31d260c8bfb49391f11be8cf73d928e331c7e391"
HERE=Path(__file__).resolve().parents[3]/"research/hcsn_main_delta15_20261229"
AN="tools/hcsn/analytic_target_20261229/RESULTS.portable_v2.json"
P="tools/hcsn/positive_weight_q48_20261229"
M="experiments/multimodal_output_portfolio"
Q=2**48


def quantize(v):
    f=[R(x) for x in v]
    target=[Q*a/sum(f) for a in f]
    b=[int(t) for t in target]
    # Independent comparison of all winners against the sorted cutoff.
    k=Q-sum(b)
    cut=sorted((t-i,-j) for j,(t,i) in enumerate(zip(target,b)))[len(b)-k] if k else (2,0)
    return [i+int((t-i,-j)>=cut) for j,(t,i) in enumerate(zip(target,b))]


def check_run(root,out):
    s=read(HERE/"SOURCES.json")
    check(s["base"]==BASE and s["commit"]==HEAD and s["commits"][-1]==HEAD and len(set(s["commits"]))==7,"history")
    check(len(s["changes"])==len({r["filename"] for r in s["changes"]})==57,"path count")
    n=sum(len(blob(root,r["filename"],r["sha"])) for r in s["changes"])
    for k,v in s["additional"].items():
        blob(root,k,v)
    check(len(s["additional"])==3,"closure")
    q=read(out/"q48_a.json")
    sources(root/P,q)
    check(q["checked"]==q["passed"]==195 and q["all_checks_passed"] and
          all(v["passed"] for v in q["checks"]),"Q48")
    check(q["input_result_sha256"]==identity(root/AN),"analytic input")
    prev=read(root/P/"RESULTS.local.v1.json")
    a=read(root/AN)["weights"]
    b=q["integer_weights"]
    check(len(b)==151 and min(b)>0 and sum(b)==Q and b==prev["integer_weights"]==quantize(a["final_positive"]),"row")
    d=sum(abs(R(x,Q)-R(y)) for x,y in zip(b,a["final_positive"]))
    check(d==R(q["metadata"]["exact_l1_distance"])<R(1,10**12),"distance")
    check(q["maximum_observed_abs_accumulator"]==q["proved_abs_accumulator_bound"]==2**112,"tight")
    g=root/M/"one_sided_moment_bounds_20261229"
    x=read(out/"one_a/QUALIFICATION.json")
    check(x["source_freeze_sha256"]==identity(g/"SOURCE_FREEZE.json") and x["all_passed"]
          and len(x["boundary_cases"])==380 and x["invalid_joint_moment_cases"]==100,"bound")
    neg=x["coefficient_counterexample"]
    check(neg["incorrect_unit_coefficient_bound"]<neg["absolute_value_error"]<=neg["correct_Lm_bound"],"example")
    f=root/M/"residual_controller_20261229"
    r=read(out/"res_a/QUALIFICATION.json")
    sources(f,r)
    check(r["all_passed"] and r["scalar_brent_values"]==48 and r["independent_linear_programs"]==144
          and r["quantized_policies"]==192 and r["finite_difference_coordinates"]==960,"residual")
    base=f/"results_rog_v1/results/assess"
    result=read(base/"ASSESSMENT.json")
    check(result["execution_complete"] and not result["all_raw_primary_gates_passed"] and
          result["all_triggered_refinement_targets_passed"],"two gates")
    with np.load(base/"ACTOR_EVALUATION.npz",allow_pickle=False) as before, np.load(
                base/"SCORED_POLICIES.npz",allow_pickle=False) as after:
        check(len(before.files)==18 and all(np.array_equal(before[k],after[k]) for k in before.files),"frozen")
        regret=after["oracle_value"][None,:,:,None]-after["integer_value"]
        check(regret.shape==(4,37,2,2) and np.array_equal(regret,after["integer_regret"]),"regret")
        check(result["known_regression_index"]==36,"exclude old regression")
        avg=regret[:,:36].mean((0,1))
        check(np.allclose(avg,result["heldout_integer_regret_mean_by_K_and_method"],rtol=0,atol=1e-14),"means")
        b0=before["raw_observed_root_budgeted_gap"][:,:36]
        b1=before["refined_observed_root_budgeted_gap"][:,:36]
        flagged=b0>0.005
        check(int(flagged.sum())==113 and float(b1[flagged].max())<=1e-6,"triggers")
        check(np.array_equal(before["raw_q"][:,:36][~flagged],before["refined_q"][:,:36][~flagged]),"inactive")
    return dict(head=HEAD,bytes_checked=n,paths=57,additional=3,passed=195,q48={
        "minimum":min(b),"exact_l1":str(d),"tight_bits":112},boundary=380,invalid=100,counterexample=neg,
        rerun={k:r[k] for k in ("scalar_brent_values","independent_linear_programs","finite_difference_coordinates",
                              "max_gradient_error","max_independent_value_error","quantized_policies")},
        archived_assessment=dict(raw_failed_count=int(flagged.sum()),n=144,active_peak=float(b1[flagged].max()),
                                 inactive_peak=float(b1[~flagged].max()),mean_regret_k12_k24=avg.tolist(),
                                 raw_qualified=False,retrained=False))


if __name__=="__main__":
    print(json.dumps(check_run(*map(Path,sys.argv[1:])),indent=2))
