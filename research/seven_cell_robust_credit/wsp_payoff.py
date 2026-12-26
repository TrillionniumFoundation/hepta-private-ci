"""Reconcile public receipts and their rounded payoff projections, with no hidden world input."""
from decimal import Decimal
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

from sense_prepare import HERE,check,digest,pin

HEAD = "da9e4800954dba524804a4e5ad93ca60c29af66e"
FILES = ["research/wsp_continuation_20261225_3b67/e6_fresh_holdout_prepare_v1/actual_public_v1/PUBLIC_RESULT.json","research/wsp_continuation_20261225_3b67/native_bias3_owned_roundtrip_context_recovery_v3/public_actual_q1/PUBLIC_RESULT.json"]
PRICE = Decimal("0.01")
TOL = Decimal("1e-13")


def verify(repo):
    raw = [subprocess.check_output(["git","-C",str(repo),"--no-lazy-fetch","show",HEAD+":"+k]) for k in FILES]
    quality,recovery = [json.loads(v,parse_float=Decimal) for v in raw]
    observed = recovery["actual_owned"]
    candidate = quality["candidate_identity"]
    check(candidate==recovery["candidate_identity"]["candidate4"]==observed["forward_candidate_bytes"]
          and candidate["bytes"]==32,"same candidate")
    check(recovery["passed"] and observed["complete32_restore_passed"] and
          observed["forward_byte_gate_passed"] and observed["confirmed_native_returns"]==2 and
          observed["forward_status"]==observed["inverse_status"]==observed["active_leases_after"]==0 and
          observed["cleanup_confirmed"] and not observed["pending_invocations_after"],"roundtrip")
    check(quality["passed"] and quality["confirmation_status"]=="INCONCLUSIVE"
          and not quality["production_adoption"] and not quality["candidate_changed_after_TEST"]
          and quality["all_inputs_unchanged"],"audit vs decision")
    n = quality["pairs"]
    counters = quality["original_scientific_execution"]["counters"]
    check(quality["PMFs"]==4*quality["worlds"]==8*n==8192,"populations")
    check(counters["policy_callback_attempts"]==counters["policy_callback_returns"]==25384,"forward")
    data = {(d["cohort"],d["law"]):d for d in quality["display_differences"]}
    bounds = {(d["cohort"],d["law"]):d for d in quality["simultaneous_improvement_bounds"]}
    expected = set(product(("iid","ood","pooled"),("learned","independent")))
    check(set(data)==set(bounds)==expected and len(quality["display_differences"])==
          len(quality["simultaneous_improvement_bounds"])==6,"joint labels")
    result = []
    for cohort,law in sorted(expected):
        point = data[cohort,law]["candidate_minus_parent"]
        lower = bounds[cohort,law]["improvement_lower_bounds"]
        residual = point["J"]-point["mean"]+point["risk"]/4+PRICE*point["calls"]
        lower_residual = lower["J"]-lower["mean"]-lower["risk"]/4-PRICE*lower["calls"]
        check(abs(residual)<TOL and abs(lower_residual)<TOL,"projected objective identities")
        check(point["calls"]<0 and point["risk"]<0 and point["mean"]<0,"directions")
        ok = all(lower[k]>=0 for k in ("mean","risk","calls")) and lower["J"]>0
        check(ok==bounds[cohort,law]["all_components_pass"] and not ok,"unqualified")
        zero_price = (point["mean"]-point["risk"]/4)/point["calls"]
        result.append(dict(cohort=cohort,law=law,point=point,improvement_lower=lower,
                 equal_J_call_price=zero_price,point_residual=residual,
                 lower_residual=lower_residual,qualified=ok))
    nonlinear = {}
    for law in ("learned","independent"):
        gaps = {}
        for k in ("mean","risk","calls","J"):
            values = [data[c,law]["candidate_minus_parent"][k] for c in ("iid","ood","pooled")]
            gaps[k] = values[2]-(values[0]+values[1])/2
        check(abs(gaps["mean"])<TOL and abs(gaps["calls"])<TOL and
              abs(gaps["risk"])>TOL and abs(gaps["J"]+gaps["risk"]/4)<TOL,"nonlinear risk")
        nonlinear[law] = gaps
    return dict(head=HEAD,code=digest(HERE/"wsp_payoff.py"),public=dict(zip(FILES,map(pin,raw),strict=True)),
                candidate=candidate,restored=observed["restored_parent_bytes"],pmfs=quality["PMFs"],
                counts=dict(pairs=n,forwards=counters["policy_callback_returns"],checks=len(result)*2),
                groups=result,pooled_less_stratum_average=nonlinear,adoption=False)


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True,indent=2,default=str))
