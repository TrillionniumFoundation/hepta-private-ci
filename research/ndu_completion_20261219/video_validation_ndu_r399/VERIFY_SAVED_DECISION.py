"""Read-only exact check of one saved NDU decision; no optimizer or model import."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

ROOT = Path("/home/agent/ndu-video-validation-ndu34-282018-r399-v1")
ABC = ROOT / "inputs/ABC_RESULT.original.json"
RESULT = ROOT / "actual_v1/RESULT.json"

def load(path, size, sha):
    raw = path.read_bytes()
    assert len(raw) == size and hashlib.sha256(raw).hexdigest() == sha
    return json.loads(raw)

def h(x):
    return F(int(x["numerator_hex"], 16), int(x["denominator_hex"], 16))

def d(x):
    return F(int(x["numerator"]), int(x["denominator"]))

abc = load(ABC, 286956, "9ffc2534b347472c5ea64eb648d3577a837249ad1dbb1a27d1e115417ff07925")
actual = load(RESULT, 222678, "0ebac3b064678074c90a346d0ac079151b24aeb97fc843e90268a484a4df13b5")
c = actual["saved_calculation"]
k, result = c["kernel"], c["result"]
assert actual["status"] == c["status"] == "PASS"
assert actual["first_error"] is c["first_error"] is k["first_error"] is None
assert actual["secondary_errors"] == []
assert actual["sources_before"] == actual["sources_used"] == actual["sources_after"]
assert actual["interpreter_before"] == actual["interpreter_after"]
assert (c["kernel_entered"], c["kernel_returned"], len(abc["rows"])) == (1, 1, 34)
assert c["producer_receipt_join_complete"] and c["actual_curve_bytes_bound"]
rows = [tuple(d(row[name]) for name in ("A", "B", "c")) for row in abc["rows"]]
for a, b, z in rows:
    assert a >= 0 and 0 <= z <= 1 and b*b <= 4*a*z and 0 <= a+b+z <= 1
mean_a = sum((a for a, _, _ in rows), F()) / 34
assert h(result["strong_concavity_lower"]) == 3*mean_a/2 > 0
left, right = map(h, result["optimizer_interval"])
weight = h(result["accepted_weight"])
assert result["decision"] == "POSITIVE_VALIDATION_NDU_IMPROVEMENT"
assert result["selected_name"] == "bracket_midpoint"
assert 0 < left <= weight <= right < 1 and weight == (left+right)/2
assert F.from_float(float(weight)) == weight
assert actual["objective_family"] == "global_terminal_empirical_quality"
assert actual["H36_recursive_improvement_claimed"] is False

def moments(w):
    ys = [-F(1,4)-(a*w*w+b*w+z) for a,b,z in rows]
    ds = [-2*a*w-b for a,b,z in rows]
    mean, prime = sum(ys,F())/34, sum(ds,F())/34
    variance = sum((y*y for y in ys),F())/34-mean*mean
    vprime = 2*sum((y*dy for y,dy in zip(ys,ds)),F())/34-2*mean*prime
    return mean, variance, prime, vprime

def derivative_sign(w):
    mean,var,prime,vprime = moments(w)
    kk, ss = vprime/8, 1+var
    sign = lambda x: (x>0)-(x<0)
    if kk == 0: return sign(prime)
    if prime == 0: return -sign(kk)
    if sign(prime) != sign(kk): return sign(prime)
    return sign(prime)*sign(prime*prime*ss-kk*kk)

assert derivative_sign(left) >= 0 and derivative_sign(right) <= 0
assert derivative_sign(F()) == 1 and derivative_sign(F(1)) == -1
values = k["values"]
for name, w in (("copy",F()),("step100",F(1)),("bracket_midpoint",weight)):
    v = values[name]
    mean,var,prime,vprime = moments(w)
    assert (h(v["mean"]),h(v["variance"]),h(v["mean_prime"]),h(v["variance_prime"])) == (mean,var,prime,vprime)
    lo,hi = h(v["root_lower"]),h(v["root_upper"])
    assert lo >= 1 and lo*lo <= 1+var <= hi*hi and hi-lo <= F(1,2**64)
    assert h(v["lower"]) == mean-(hi-1)/4
    assert h(v["upper"]) == mean-(lo-1)/4
    kk=vprime/8
    ratios = (kk/lo,kk/hi)
    assert h(v["derivative_lower"]) == prime-max(ratios)
    assert h(v["derivative_upper"]) == prime-min(ratios)
upper_bounds=[]
for row in k["tangents"]:
    v=values[row["name"]]
    w=h(v["point"])
    expected=h(v["upper"])+max(derivative*(edge-w) for derivative in (h(v["derivative_lower"]),h(v["derivative_upper"])) for edge in (left,right))
    assert h(row["objective_upper"]) == expected
    upper_bounds.append(expected)
assert h(result["objective_upper"]) == min(upper_bounds)
assert h(result["optimization_gap_upper_bound"]) == min(upper_bounds)-h(values["bracket_midpoint"]["lower"]) >= 0
gain=h(values["bracket_midpoint"]["lower"])-h(values["copy"]["upper"])
assert gain == h(result["strict_gain_over_COPY_lower"]) > 0
assert h(values["bracket_midpoint"]["lower"]) == max(h(v["lower"]) for v in values.values())
out={"schema":"hepta.video-ndu34-independent-saved-decision-check.v1","status":"PASS",
     "rows":34,"objective_points_checked":3,"bracket_derivative_signs_checked":2,
     "source_imports":0,"optimizer_calls":0,"model_calls":0,"test_reads":0,
     "weight":{"numerator":str(weight.numerator),"denominator":str(weight.denominator)},
     "weight_binary64_exact":True,
     "strict_gain_lower":{"numerator":str(gain.numerator),"denominator":str(gain.denominator)},
     "scope":"same frozen validation law; global empirical quality only"}
print(json.dumps(out,sort_keys=True,separators=(",",":")))
