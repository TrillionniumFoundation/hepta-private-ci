"""Independent arithmetic replay of retained draws; no sampler or production import."""
import hashlib
import json
import os
import time
from pathlib import Path
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np

ROOT = Path("/tmp/ndu-law-training-root-20261215/actual_v2")
SOURCE = ROOT.parent / "source_v2"
OUT = Path(__file__).parent / "gap_saved_draw_replay.json"
started = time.perf_counter()
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
analysis = json.loads((ROOT / "analysis.json").read_text())
summary = json.loads((ROOT / "summary.json").read_text())
manifest = json.loads((ROOT / "artifact-manifest.json").read_text())
for entry in manifest["files"]:
    p = ROOT / entry["path"]
    assert p.stat().st_size == entry["bytes"] and sha(p) == entry["sha256"]
for name, entry in analysis["source_bindings"].items():
    p = SOURCE / name
    assert p.stat().st_size == entry["bytes"] and sha(p) == entry["sha256"]
assert len(analysis["contracts"]) == 12 and all(r["rejected"] for r in analysis["contracts"])
assert len(analysis["valid_range_contracts"]) == 3 and all(r["passed"] for r in analysis["valid_range_contracts"])
assert summary["counts"]["contracts"] == 12 and summary["counts"]["valid_range_contracts"] == 3
sampling = {(r["seed"], r["eta"]): r for r in analysis["sampling"]}
ld = np.longdouble
rows, geometries, differences = [], [], {}

def check(name, actual, expected):
    actual, expected = np.asarray(actual, dtype=ld), np.asarray(expected, dtype=ld)
    difference = float(np.max(np.abs(actual - expected)))
    differences[name] = max(differences.get(name, 0.), difference)
    assert np.all(np.abs(actual - expected) <= ld("2e-12") * (1 + np.abs(expected))), (name, difference)
    return difference

for geom in analysis["sample_geometries"]:
    seed = geom["seed"]
    path = ROOT / f"joint_draws_{seed}.npz"
    with np.load(path, allow_pickle=False) as data:
        n = data["count"].copy()
        u = data["gap"].astype(ld)
        stored_score = data["score"].astype(ld)
        stored_voltage = data["voltage"].astype(ld)
        endpoint = data["endpoint"].astype(ld)
        maximum = data["maximum"].astype(ld)
    v, mu, sigma, b, t = map(ld, geom["physical"])
    size = len(n)
    assert size == 65536 and stored_score.shape == (size, 5)
    assert np.all(n >= 0) and np.all(u > 0) and np.all(maximum >= np.maximum(v, endpoint))
    check("voltage_gap_identity", stored_voltage, b - u)
    check("reset_endpoint_identity", stored_voltage, endpoint - b * n)
    assert np.array_equal(n, np.maximum(0, np.floor(maximum / b)).astype("int64"))
    # Re-derive the log-density score in higher precision without production code.
    variance = sigma * sigma * t
    d0, dn = n * b - v, (n + 1) * b - v
    z = dn - u - mu * t
    negative = (n > 0) & (u > b)
    cc = np.where(negative, 2 * d0 * (u - b) / variance, 0)
    kk = np.where(negative, 2 * b * (u + d0) / variance, 2 * dn * u / variance)
    image = kk / np.expm1(kk)
    normal = np.stack([z / variance, z / (sigma * sigma), (z * z / variance - 1) / sigma,
                       -(n + 1) * z / variance, mu * z / variance + (z * z / variance - 1) / (2 * t)], 1)
    dc = np.stack([-2 * (u - b) / variance, np.zeros(size), -2 * cc / sigma,
                   2 * (n * (u - b) - d0) / variance, -cc / t], 1)
    dc[~negative] = 0
    selected = np.where(negative, u + d0, dn)
    dk = np.stack([-1 / selected, np.zeros(size), np.full(size, -2 / sigma),
                   np.where(negative, 1 / b + n / selected, (n + 1) / dn), np.full(size, -1 / t)], 1)
    independent_score = normal - dc + image[:, None] * dk
    score_difference = check("saved_score_vs_independent_formula", independent_score, stored_score)
    score = stored_score
    observed = np.bincount(np.minimum(n, 8), minlength=9) / size
    check("count_histogram", observed, geom["observed"])
    score_mean = score.mean(0)
    score_se = np.sqrt(((score - score_mean) ** 2).sum(0) / ((size - 1) * size))
    check("score_mean", score_mean, geom["score_mean"])
    check("score_standard_error", score_se, geom["score_standard_error"])
    gap_log_derivative = z / variance - np.where(negative, 2 * d0 / variance, 0) + image / np.where(negative, u + d0, u)
    check("fixed_voltage_empirical_second_moment", ((score[:, 3] + gap_log_derivative) ** 2).mean(),
          geom["empirical_fixed_voltage_barrier_second_moment"])
    check("fixed_gap_empirical_second_moment", (score[:, 3] ** 2).mean(),
          geom["empirical_gap_barrier_second_moment"])
    reward = ld(.35) * n + ld(.4) * (b - u)
    payoff = np.zeros((size, 5), dtype=ld)
    payoff[:, 3] = ld(.4)
    geometries.append({"seed": seed, "samples": size, "npz_sha256": sha(path),
                       "score_max_abs_difference": score_difference})
    for eta in (0., .7, 3.):
        target = sampling[(seed, eta)]
        if eta == 0:
            weight = np.ones(size, dtype=ld)
            term = payoff + reward[:, None] * score
            value = reward.mean()
        else:
            weight = np.exp(-ld(eta) * reward)
            term = weight[:, None] * payoff + ((1 - weight) / ld(eta))[:, None] * score
            value = -np.log(weight.mean()) / ld(eta)
        den = weight.mean()
        grad = term.mean(0) / den
        influence = (term - weight[:, None] * grad) / den
        influence -= influence.mean(0)
        covariance = influence.T @ influence / (size * (size - 1))
        se = np.sqrt(np.diag(covariance))
        ess = weight.sum() ** 2 / (weight * weight).sum()
        recomputed = {"value": value, "gradient": grad, "standard_error": se,
                      "covariance": covariance, "effective_sample_size": ess}
        deltas = {name: check("estimate_" + name, actual, target["estimate"][name])
                  for name, actual in recomputed.items()}
        error = np.abs(grad - np.asarray(target["reference"], dtype=ld))
        allowance = 6 * se + ld(3e-4)
        check("recorded_gradient_error", error, target["errors"])
        check("recorded_sampling_allowance", allowance, target["allowance"])
        assert bool(np.all(error <= allowance)) == target["passed"]
        assert target["estimate"]["finite_sample_unbiased"] == (eta == 0)
        rows.append({"seed": seed, "eta": eta, "maximum_differences": deltas,
                     "recomputed_value": float(value), "recomputed_gradient": np.asarray(grad, dtype=float).tolist(),
                     "original_sampling_gate_reproduced": True})
assert len(rows) == 9 and len(geometries) == 3
receipt = {"complete": True, "scope": "independent retained-draw replay; no sampler or production estimator import",
           "audit_source_sha256": sha(Path(__file__)), "analysis_sha256": sha(ROOT / "analysis.json"),
           "artifact_manifest_sha256": sha(ROOT / "artifact-manifest.json"),
           "all_manifest_members_verified": len(manifest["files"]),
           "all_source_bindings_verified": len(analysis["source_bindings"]),
           "invalid_contracts_recorded": 12, "valid_range_contracts_recorded": 3,
           "contract_count_scope": "source and recorded result counts checked; contract calls not repeated",
           "draws_reused": 196608, "new_draws": 0, "new_scientific_verification_runs": 0,
           "geometries": geometries, "rows": rows, "maximum_absolute_differences": differences,
           "arithmetic": {"dtype": str(np.dtype(ld)), "mantissa_bits": int(np.finfo(ld).nmant),
                          "comparison_tolerance": "2e-12*(1+abs(recorded))"},
           "elapsed_seconds": time.perf_counter() - started,
           "limitations": ["Not a floating-point error enclosure", "No neural training or quality claim",
                           "Finite empirical naive-score moments do not contradict infinite population second moment",
                           "IID delta-method SE is not a finite-sample confidence bound"]}
OUT.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
print(json.dumps({"complete": True, "geometries": len(geometries), "rows": len(rows),
                  "maximum_absolute_differences": differences, "elapsed_seconds": receipt["elapsed_seconds"],
                  "output": str(OUT)}, indent=2))
