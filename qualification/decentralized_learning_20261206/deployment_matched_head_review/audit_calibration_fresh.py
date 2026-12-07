"""Stored-evidence calibration-fresh audit; no model, solve, or refit."""

import argparse
import csv
from datetime import datetime, timezone
import itertools
import json
from pathlib import Path
import time

import numpy as np

import audit_ingress_fit as A

FIT_COMMIT = "a110273fcac49b3cf68551689c8ac6844043878e"
FIT_SEAL = "5e2d8f56bb5499d89b9cabc3eb4b73d56ba8d24b310e560aab452d4c2719ae65"
ID_SEEDS = (196201, 196203, 196209, 196311, 196317, 196323)
OOD_SEEDS = (206201, 206203, 206209, 206311, 206317, 206323)
METHODS = ("original_frozen", "matched_frozen")+A.METHODS
EXPECTED_IDENTITY = {"local": {
    "run_calibration.py": "24632b0f5f474522e30bbe3f580b509384fa4af43e974b6df3e3802e2f1d6104",
    "PROTOCOL.md": "db1d222e32c0251d5cdbbc23a1f8bc15aa457dc7e20d8cfe4a00f7165b3a69a6"},
    "parent": A.SOURCE_HASHES}
STRIDES = (1, 2, 4, 8)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fit", type=Path, required=True)
    parser.add_argument("--fresh", type=Path, required=True)
    parser.add_argument("--outer", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started, cpu = time.perf_counter(), time.process_time()
    args.output.mkdir(parents=True, exist_ok=False)
    A.check("fixed parent candidate seal", A.sha(args.fit/"CANDIDATES.json") == FIT_SEAL)
    for name, expected in A.js(args.fit/"CANDIDATES.json").items():
        A.check("parent artifact "+name, Path(name).name == name and A.sha(args.fit/name) == expected)
    fit, fresh = A.js(args.fit/"FIT.json"), A.js(args.fresh/"EVALUATION.json")
    source, execution, outer = (A.js(p) for p in (args.fresh/"SOURCE.json", args.fresh/"EXECUTION.json", args.outer))
    A.check("fresh frozen sources", source["files"] == EXPECTED_IDENTITY)
    A.check("fresh source freeze", source["source_commit"] == "70eb20423e8a5dacd222c0c867fb09b5478dcca4")
    A.check("fresh explicit fit seal", fresh["fit_candidates_sha256"] == FIT_SEAL)
    A.check("fresh published fit identity", fresh["fit_commit"] == FIT_COMMIT)
    A.check("fresh complete", fresh["complete"] is True)
    target_keys = set(itertools.product(A.SEEDS, ("id", "ood"), METHODS, STRIDES))
    keys = [(r["seed"], r["distribution"], r["method"], r["stride"]) for r in fresh["rows"]]
    A.check("240 unique score rows", len(keys) == len(set(keys)) == 240 and set(keys) == target_keys)
    data, selected, errors, scores = {}, {}, {}, []
    for slot, seed in enumerate(A.SEEDS):
        for distribution, data_seed, amplitude in (("id", ID_SEEDS[slot], 1.), ("ood", OOD_SEEDS[slot], 1.5)):
            z = A.arrays(args.fresh/f"{seed}_{distribution}_data.npz")
            x, y = A.independent_development(data_seed, 1024)
            x[:, :, [0, 2]] *= amplitude
            y *= amplitude
            A.exact(f"{seed} {distribution} independently regenerated inputs", z["x"], x)
            A.exact(f"{seed} {distribution} independently regenerated targets", z["y"], y)
            data[(seed, distribution)] = z
        for method in METHODS:
            row = next(r for r in fit["records"] if r["seed"] == seed and r["method"] == method)
            name = row.get("selected_artifact", row.get("artifact"))
            expected = row.get("selected_sha256", row.get("sha256"))
            A.check(f"{seed} {method} selected frozen candidate hash", A.sha(args.fit/name) == expected)
            selected[(seed, method)] = (name, A.arrays(args.fit/name))
    for row in fresh["rows"]:
        seed, distribution, method, stride = (row[k] for k in ("seed", "distribution", "method", "stride"))
        key = seed, distribution, method, stride
        name = row["artifact"]
        A.check(name+" artifact hash", A.sha(args.fresh/name) == row["sha256"])
        z = A.arrays(args.fresh/name)
        name_fit, w = selected[(seed, method)]
        A.check(name+" explicit selected identity", row["selected_artifact"] == name_fit and row["selected_sha256"] == A.sha(args.fit/name_fit))
        dset = data[(seed, distribution)]
        query, target = dset["x"][:, -1, 4], dset["y"]
        A.exact(name+" exact target", z["target64"], target)
        A.exact(name+" exact query", z["query32"], query.astype(np.float32))
        for field, shape, dtype in (("features32", (1024, 3), np.float32), ("prediction32", (1024,), np.float32),
                                   ("query32", (1024,), np.float32), ("target64", (1024,), np.float64)):
            A.check(name+" "+field+" shape/type/finite", z[field].shape == shape and z[field].dtype == dtype and np.all(np.isfinite(z[field])))
        d = A.design(z["features32"], query, w["center32"], w["scale32"])
        A.check_prediction(name, d, w["weights32"], z["prediction32"])
        metrics = A.metrics(z["prediction32"], target, query)
        for label, value in metrics.items():
            A.exact(name+" metric "+label, value, row[label])
        payload = 24*((40+stride-1)//stride)
        A.check(name+" payload count", row["logical_cross_payload_bytes"] == payload)
        A.check(name+" recorded state gates", np.isfinite(row["mass_error"]) and 0 <= row["mass_error"] <= 1e-4
                and np.isfinite(row["minimum_state"]) and -1e-7 <= row["minimum_state"] <= 0)
        errors[key] = (z["prediction32"].astype(np.float64)-target)**2
        scores.append({"seed": seed, "distribution": distribution, "method": method, "stride": stride,
            "selected_artifact": name_fit, **metrics, "logical_cross_payload_bytes": payload,
            "mass_error": row["mass_error"], "minimum_state": row["minimum_state"]})
    indexed = {(r["seed"], r["distribution"], r["method"], r["stride"]): r for r in scores}
    retention, paired, staleness, means = [], [], [], []
    for seed, distribution, method, stride in itertools.product(A.SEEDS, ("id", "ood"), A.METHODS, STRIDES):
        current, baseline = indexed[(seed, distribution, method, stride)], indexed[(seed, distribution, "matched_frozen", stride)]
        retention.append({"seed": seed, "distribution": distribution, "method": method, "stride": stride,
            "candidate_b_mse": current["b_mse"], "matched_baseline_b_mse_same_stride": baseline["b_mse"],
            "difference": current["b_mse"]-baseline["b_mse"], "threshold": .005,
            "retention_passed": current["b_mse"] <= baseline["b_mse"]+.005})
        difference = errors[(seed, distribution, method, stride)]-errors[(seed, distribution, "matched_frozen", stride)]
        mean, se = float(difference.mean()), float(difference.std(ddof=1)/np.sqrt(len(difference)))
        paired.append({"seed": seed, "distribution": distribution, "method": method, "stride": stride,
            "mean_squared_error_difference": mean, "episode_standard_error": se,
            "descriptive_normal_95_low": mean-1.959963984540054*se,
            "descriptive_normal_95_high": mean+1.959963984540054*se})
    for seed, distribution, method, stride in itertools.product(A.SEEDS, ("id", "ood"), METHODS, (2, 4, 8)):
        current, stride1 = indexed[(seed, distribution, method, stride)], indexed[(seed, distribution, method, 1)]
        staleness.append({"seed": seed, "distribution": distribution, "method": method, "stride": stride,
            "mse": current["mse"], "stride1_mse": stride1["mse"], "mse_increase": current["mse"]-stride1["mse"],
            "mse_ratio_to_stride1": current["mse"]/stride1["mse"]})
    for cohort, seeds in (("all6", A.SEEDS), ("earlier3", A.SEEDS[:3]), ("additional3", A.SEEDS[3:])):
        for distribution, method, stride in itertools.product(("id", "ood"), METHODS, STRIDES):
            rows = [indexed[(seed, distribution, method, stride)] for seed in seeds]
            means.append({"cohort": cohort, "distribution": distribution, "method": method, "stride": stride,
                **{k: float(np.mean([r[k] for r in rows])) for k in ("mse", "a_mse", "b_mse")}})
    calibration_effect = []
    for seed, distribution, stride in itertools.product(A.SEEDS, ("id", "ood"), STRIDES):
        original, matched = indexed[(seed, distribution, "original_frozen", stride)], indexed[(seed, distribution, "matched_frozen", stride)]
        calibration_effect.append({"seed": seed, "distribution": distribution, "stride": stride,
            "original_frozen_mse": original["mse"], "matched_frozen_mse": matched["mse"],
            "matched_minus_original_mse": matched["mse"]-original["mse"],
            "matched_minus_original_a_mse": matched["a_mse"]-original["a_mse"],
            "matched_minus_original_b_mse": matched["b_mse"]-original["b_mse"]})
    expected_counts = {"forward64": 0, "forward32": 240, "episodes64": 0, "episodes32": 245760,
        "backward": 0, "head_fits": 0, "reference_forward32": 0, "reference_episodes32": 0}
    A.check("fresh operation counts and no training", fresh["counts"] == execution["counts"] == expected_counts)
    A.check("successful fresh execution", execution["status"] == "complete" and execution["error"] is None and outer["exit_code"] == 0)
    A.check("fresh outer contains inner time", outer["wall_seconds_including_imports"] >= execution["wall_seconds_after_imports"] >= 0)
    A.check("no GPU/external model calls", execution["gpu_used"] is False and execution["external_model_calls"] == 0)
    report = {"generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "pass" if all(r["passed"] for r in A.CHECKS) else "mismatch",
        "scope": "Stored fresh replay only. No model forward, original experiment import, head solve, refit, or selection change.",
        "limitations": ["State invariants are checked as reported summaries; full physical fresh states were not stored and were not independently re-executed.",
            "Normal intervals are descriptive within a fixed template; six templates do not establish a population scaling law.",
            "Fresh retention and stale-message losses are outcomes, not correctness gates or reasons to select a new candidate."],
        "fit_commit": FIT_COMMIT, "fit_seal_sha256": FIT_SEAL,
        "audit_script_sha256": A.sha(__file__), "audit_helper_sha256": A.sha(Path(A.__file__)),
        "fresh_file_sha256": {p.name: A.sha(p) for p in sorted(args.fresh.iterdir()) if p.is_file()},
        "outer_receipt_sha256": A.sha(args.outer),
        "counts": {"checks": len(A.CHECKS), "failures": sum(not c["passed"] for c in A.CHECKS),
            "fresh_scores": len(scores), "retention_outcomes": len(retention), "paired_differences": len(paired),
            "staleness_comparisons": len(staleness), "refits": 0, "model_forward_calls": 0},
        "bitwise_prediction_mismatches": sum(not r["bitwise_identical"] for r in A.ARITHMETIC),
        "max_prediction_difference": max(r["maximum_prediction_difference"] for r in A.ARITHMETIC),
        "fresh_retention_failures": [r for r in retention if not r["retention_passed"]],
        "group_means": means, "fresh_scores": scores, "retention": retention,
        "paired_differences": paired, "staleness": staleness, "calibration_effect": calibration_effect, "prediction_arithmetic": A.ARITHMETIC,
        "execution": execution, "outer_execution": outer, "checks": A.CHECKS,
        "failures": [r for r in A.CHECKS if not r["passed"]],
        "audit_wall_seconds": time.perf_counter()-started, "audit_cpu_seconds": time.process_time()-cpu}
    (args.output/"CALIBRATION_FRESH_AUDIT.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    for name, rows in (("fresh_scores.csv", scores), ("retention.csv", retention), ("paired_differences.csv", paired),
                       ("staleness.csv", staleness), ("group_means.csv", means), ("calibration_effect.csv", calibration_effect)):
        with (args.output/name).open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print(json.dumps({k: report[k] for k in ("status", "counts", "bitwise_prediction_mismatches", "max_prediction_difference", "fresh_retention_failures")}))
    print(json.dumps(report["failures"][:10], indent=2))
    return int(report["status"] != "pass")


if __name__ == "__main__":
    raise SystemExit(main())
