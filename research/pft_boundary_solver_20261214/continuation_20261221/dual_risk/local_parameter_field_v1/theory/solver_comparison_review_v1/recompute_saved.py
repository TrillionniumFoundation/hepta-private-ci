"""Read-only independent recomputation of saved solver comparison points."""
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import time
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
COMPARE = ROOT / "solver_comparison_v1"
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
start = time.perf_counter()
manifest_path = COMPARE / "SOURCE_MANIFEST.json"
result_path = COMPARE / "run_v1" / "RESULTS.json"
assert sha(manifest_path) == "3dbe27e7c6f17b7fce46e6286cf33caedc5f10fe327a285ed66d7d3cd9d4ed52"
assert sha(result_path) == "9a85eaa9f663e82cbbe42f41372130fc7e80e25330ef56da96f0f51a35fde7f0"
manifest = json.loads(manifest_path.read_text())
for name, expected in manifest["source_sha256"].items():
    assert sha(COMPARE / name) == expected, name
result = json.loads(result_path.read_text())
candidate = ROOT / "cloud_fit_v1/run_v1/FIELD.npz"
fit_result = ROOT / "cloud_fit_v1/run_v1/RESULTS.json"
assert sha(candidate) == result["inputs"]["candidate_sha256"]
assert sha(fit_result) == result["inputs"]["fit_results_sha256"]
assert sha(ROOT / "field.py") == result["inputs"]["field_source_sha256"]
with np.load(candidate, allow_pickle=False) as pack:
    q = np.asarray(pack["norms2"], dtype=np.float64)
    s = np.asarray(pack["margins"], dtype=np.float64)
d = np.sqrt(q)
alpha = float(result["inputs"]["alpha"])
assert q.shape == s.shape == (33,)
sp = lambda x: max(x, 0.0) + math.log1p(math.exp(-abs(x)))
sig = lambda x: 1.0/(1.0+math.exp(-x)) if x >= 0 else math.exp(x)/(1.0+math.exp(x))
rows = []
for entry in result["methods"]:
    name = entry["method"]
    separate = json.loads((COMPARE / "run_v1" / (name + ".json")).read_text())
    assert separate == entry
    b = [float(x) for x in entry["scaled_coefficients_b"]]
    lam = float(entry["assessment"]["multiplier"])
    z = [float(si)-float(di)*bi for si,di,bi in zip(s,d,b)]
    rr = [float(di)*sig(zi) for di,zi in zip(d,z)]
    resid = [bi-lam*ri for bi,ri in zip(b,rr)]
    loss = math.fsum(sp(zi) for zi in z)
    energy = .5*math.fsum(bi*bi for bi in b)
    lower = energy+lam*(loss-alpha)-.5*math.fsum(x*x for x in resid)
    check = {"energy":energy, "loss":loss, "stationarity_inf":max(map(abs,resid)),
             "floating_dual_lower":lower, "floating_primal_dual_gap":energy-lower}
    errors = {k:abs(v-entry["assessment"][k]) for k,v in check.items()}
    assert max(errors.values()) <= 1e-12, (name, errors)
    saved_strict = entry["assessment"]["loss"] <= alpha
    assert saved_strict == entry["assessment"]["strict_loss_feasible"]
    ls = max(0.0, math.fsum(x*y for x,y in zip(b,rr))/math.fsum(x*x for x in rr))
    if name != "monotone_dual":
        assert abs(ls-lam) <= 1e-12
    rows.append({"method":name, "recomputed":check, "errors":errors,
                 "saved_strict_loss_feasible":saved_strict,
                 "fsum_recomputed_strict_loss_feasible":loss<=alpha,
                 "saved_loss_minus_alpha":entry["assessment"]["loss_minus_alpha"],
                 "least_squares_multiplier":ls})
ad = next(x for x in result["methods"] if x["method"]=="slsqp_autograd")
assert ad["autograd_gradient_calls"] == 212
assert result["warmup"]["autograd_gradient_calls"] == 1
assert all(result["inputs_unchanged"].values())
assert result["backbone_evaluations"] == result["model_parameter_writes"] == result["third_panel_reads"] == 0
fq = [Fraction.from_float(float(v)) for v in q]
fd = [Fraction.from_float(float(v)) for v in d]
sqrt_error = max(abs(x*x-y)/y for x,y in zip(fd,fq))
a = result["methods"][1]["scaled_coefficients_b"]
b = result["methods"][2]["scaled_coefficients_b"]
out = {"schema":"pft.saved-solver-independent-recompute.v1", "all_checks_passed":True,
       "manifest_sha256":sha(manifest_path), "results_sha256":sha(result_path),
       "candidate_sha256":sha(candidate), "source_sha256":sha(Path(__file__)),
       "rows":rows, "max_relative_rounded_sqrt_square_error":float(sqrt_error),
       "analytic_vs_ad_max_coefficient_difference":max(abs(x-y) for x,y in zip(a,b)),
       "ad_calls_fit_212_plus_warmup_1":213,
       "optimizer_calls":0, "model_calls":0, "new_panel_reads":0,
       "elapsed_seconds":time.perf_counter()-start,
       "scope":"Ordinary F64 saved-point recomputation; no exact-real interval claim, no solve or candidate modification."}
with (HERE/"RECOMPUTE.json").open("x") as stream:
    json.dump(out, stream, indent=2, sort_keys=True, allow_nan=False)
    stream.write("\n")
print(json.dumps(out, sort_keys=True, allow_nan=False))
