"""Independent centered-moment readback; no candidate imports or model calls."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time

ROOT = Path("/home/agent/ndu-r399-root-v4/mm_saved_case_v1")
started = time.monotonic_ns()
checks = []
def check(value, name):
    if not value:
        raise AssertionError(name)
    checks.append(name)
def fraction(x):
    if "numerator_hex" in x:
        return F(int(x["numerator_hex"], 16), int(x["denominator_hex"], 16))
    return F(int(x["numerator"]), int(x["denominator"]))
def pin(b):
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}
raw=(ROOT/"actual_v1/RESULT.json").read_bytes()
check(pin(raw)=={"bytes":162967,"sha256":"746d212a0dc747b5017009f56ff41312f57b83ec7899575c36c4c7f4f4efc4ff"}, "complete original MM result identity")
result=json.loads(raw)
check(result["status"]=="PASS" and result["first_error"] is None and not result["secondary_errors"], "owner success")
check(result["source_before"]==result["source_after"] and result["interpreter_before"]==result["interpreter_after"], "unchanged sources inputs interpreter")
saved=result["saved_evaluation"]
rows=saved["cases"]
check([r["name"] for r in rows]==["fixed_video","small_delta_truncation","strict_equality","net_fee_degradation","negative_mean_coefficient"], "five exact comparisons")
producer=json.loads((ROOT/"inputs/PRODUCER_RESULT.json").read_bytes())
old=[-F(1,4)-fraction(r["copy_mse"]) for r in producer["exact_delivered_gain"]["per_window"]]
new=[-F(1,4)-fraction(r["delivered_mse"]) for r in producer["exact_delivered_gain"]["per_window"]]
check(len(old)==len(new)==34, "fixed 34 original payoff pairs")
mu0,mu1=sum(old,F(0))/34,sum(new,F(0))/34
v0=sum(((x-mu0)**2 for x in old),F(0))/34
v1=sum(((x-mu1)**2 for x in new),F(0))/34
video=rows[0]
a=video["inputs"]
check(fraction(a["eta"])==mu0 and fraction(a["scale"])==1 and fraction(a["beta"])==F(1,4) and fraction(a["delta"])==1, "fixed common auxiliary parameters")
rlo,rhi=map(fraction,a["baseline_root"])
check(rlo>=1 and rlo*rlo<=1+v0<=rhi*rhi, "baseline outward root squares")
dmu=mu1-mu0
centered_G=dmu-(v1-v0+dmu*dmu)/8
anchor=(rhi-1)**2/8
lower=centered_G-anchor
check(tuple(map(fraction,video["result"]["surrogate_G_difference"]))==(centered_G,centered_G), "independent centered G identity")
check(fraction(video["result"]["baseline_actual_anchor_gap_upper"])==anchor, "independent anchor gap")
check(fraction(video["result"]["actual_J_gain_lower"])==lower>0, "strict finite empirical MM improvement")
prior=json.loads((ROOT/"inputs/PRIOR_NDU_RESULT.json").read_bytes())
check(lower<=fraction(prior["saved_calculation"]["difference"]["lower"]), "MM bound below full exact NDU difference")
expected=[(True,lower,F(0)),(False,-F(282117,2**30),F(0)),(False,F(15,64),F(15,64)),(False,-F(65,1024),F(0)),(False,-F(5,4),F(0))]
for row,(accept,gain,threshold) in zip(rows,expected):
    r=row["result"]
    check(r["accepted_under_declared_assumptions"] is accept and fraction(r["actual_J_gain_lower"])==gain and fraction(r["strict_threshold"])==threshold, row["name"]+": strict result")
    check(row["journal"]["checked_operations"]==48 and row["journal"]["maximum_fraction_bits"]<=256, row["name"]+": unchanged work limits")
    check(not any(r[k] for k in ("actual_coverage_admitted","cost_ledger_admitted","policy_activation","parameter_update_performed","global_policy_optimum_claimed")), row["name"]+": external gates unchanged")
check(tuple(map(fraction,rows[4]["result"]["surrogate_G_difference"]))==(-F(3,4),F(3,8)), "negative coefficient endpoint direction")
check([fraction(x["result"]["unrestricted_to_restricted_loss_upper"]) for x in saved["truncation"]]==[F(0),F(1,1024)], "two finite-scale bounds")
check(sum(x["journal"]["checked_operations"] for x in rows+saved["truncation"])==259, "total 259 checked arithmetic operations")
output={"schema":"hepta.global-ndu.mm-independent-readback.v1","passed":True,"checks":checks,"count":len(checks),"result":pin(raw),
        "gain_lower":{"numerator":str(lower.numerator),"denominator":str(lower.denominator)},
        "gain_lower_display":float(lower),"anchor_gap_display":float(anchor),"source_execution_calls":0,
        "candidate_imports":0,"isqrt_calls":0,"model_calls":0,"policy_activation":False,"elapsed_ns":time.monotonic_ns()-started}
with (ROOT/"INDEPENDENT_REVIEW.json").open("x") as f:
    json.dump(output,f,sort_keys=True,separators=(",",":"));f.write("\n")
print(json.dumps(output,sort_keys=True))
