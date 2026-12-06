"""Replay all frozen communication-budget predictions without fitting."""
import argparse
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import time

import numpy as np

import audit_ingress_fit as A
import audit_communication_fit as C

ARMS = ("stride1_frozen_head", "budget_frozen_head", "budget_program16", "budget_random16", "budget_adjoint16")
ID_SEEDS = (197201, 197203, 197209, 197311, 197317, 197323)
OOD_SEEDS = (207201, 207203, 207209, 207311, 207317, 207323)


def main():
    parser = argparse.ArgumentParser()
    for name in ("fit", "fresh", "outer", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    args = parser.parse_args()
    wall, cpu = time.perf_counter(), time.process_time()
    args.output.mkdir(parents=True, exist_ok=False)
    C.seal(args.fit, C.FIT_SEAL)
    fresh_manifest = C.seal(args.fresh)
    A.check("complete fresh seal coverage", set(fresh_manifest) == {p.name for p in args.fresh.iterdir() if p.is_file()}-{"CANDIDATES.json"})
    fit, fresh, source, execution, outer = (A.js(p) for p in (args.fit/"FIT.json", args.fresh/"EVALUATION.json",
        args.fresh/"SOURCE.json", args.fresh/"EXECUTION.json", args.outer))
    A.check("fresh frozen source identity", source["files"] == C.SOURCE_HASHES and source["source_commit"] == C.SOURCE_FREEZE and source["phase"] == "evaluate")
    A.check("published fit bound", fresh["fit_commit"] == C.FIT_COMMIT and fresh["fit_manifest_sha256"] == C.FIT_SEAL)
    A.check("complete fresh with no selection", fresh["complete"] is True and fresh["fresh_used_for_selection"] is False)
    selections = {(r["seed"], r["stride"], r["method"]): r for r in fit["selected"]}
    keys = [(r["seed"], r["distribution"], r["stride"], r["arm"]) for r in fresh["rows"]]
    expected = set(itertools.product(A.SEEDS, ("id", "ood"), C.STRIDES, ARMS))
    A.check("all240 unique arm rows", len(keys) == len(set(keys)) == 240 and set(keys) == expected)
    datasets, candidate_arrays = {}, {}
    for slot, seed in enumerate(A.SEEDS):
        for distribution, data_seed, amplitude in (("id", ID_SEEDS[slot], 1.), ("ood", OOD_SEEDS[slot], 1.5)):
            saved = A.arrays(args.fresh/f"{seed}_{distribution}_data.npz")
            x, y = A.independent_development(data_seed, 1024)
            x[:, :, [0, 2]] *= amplitude
            y *= amplitude
            A.exact(f"{seed} {distribution} generated inputs", saved["x"], x)
            A.exact(f"{seed} {distribution} generated targets", saved["y"], y)
            datasets[(seed, distribution)] = saved
    predictions, records, features = {}, [], {}
    for row in fresh["rows"]:
        seed, distribution, stride, arm = (row[k] for k in ("seed", "distribution", "stride", "arm"))
        key = seed, distribution, stride, arm
        calibration_stride = 1 if arm == "stride1_frozen_head" else stride
        method = "frozen" if arm in ARMS[:2] else arm.removeprefix("budget_")
        selected = selections[(seed, calibration_stride, method)]
        name = selected["selected_artifact"]
        A.check(row["artifact"]+" selected head mapping", row["selected_artifact"] == name and row["selected_index"] == selected["selected_index"] and row["head_calibration_stride"] == calibration_stride)
        A.check(row["artifact"]+" selected head immutable", A.sha(args.fit/name) == selected["selected_sha256"])
        if name not in candidate_arrays:
            candidate_arrays[name] = A.arrays(args.fit/name)
        w = candidate_arrays[name]
        path = args.fresh/row["artifact"]
        A.check(row["artifact"]+" fresh artifact hash", A.sha(path) == row["sha256"])
        z = A.arrays(path)
        data = datasets[(seed, distribution)]
        query, target = data["x"][:, -1, 4], data["y"]
        data_seed = (ID_SEEDS if distribution == "id" else OOD_SEEDS)[A.SEEDS.index(seed)]
        A.check(row["artifact"]+" fresh seed identity", row["fresh_seed"] == data_seed)
        A.exact(row["artifact"]+" query", z["query32"], query.astype(np.float32))
        A.exact(row["artifact"]+" target", z["target64"], target)
        for field, shape, dtype in (("features32", (1024, 3), np.float32), ("design32", (1024, 8), np.float32),
                ("prediction32", (1024,), np.float32), ("query32", (1024,), np.float32), ("target64", (1024,), np.float64)):
            A.check(row["artifact"]+" shape/type/finite "+field, z[field].shape == shape and z[field].dtype == dtype and np.all(np.isfinite(z[field])))
        design = A.design(z["features32"], query, w["center32"], w["scale32"])
        A.exact(row["artifact"]+" FP32 design", design, z["design32"])
        A.check_prediction(row["artifact"], design, w["weights32"], z["prediction32"])
        metrics = A.metrics(z["prediction32"], target, query)
        for metric, value in metrics.items():
            A.exact(row["artifact"]+" "+metric, value, row[metric])
        payload = 24*((40+stride-1)//stride)
        A.check(row["artifact"]+" declared payload", row["logical_cross_payload_bytes_per_episode"] == payload)
        A.check(row["artifact"]+" forward count", row["forward32_calls"] == 1 and row["forward32_episodes"] == 1024)
        A.check(row["artifact"]+" state summary gates", np.isfinite(row["mass_error"]) and 0 <= row["mass_error"] <= 1e-4 and np.isfinite(row["minimum_state"]) and -1e-7 <= row["minimum_state"] <= 0)
        A.check(row["artifact"]+" resource nonnegative", all(np.isfinite(row[k]) and row[k] >= 0 for k in ("numerical_wall_seconds", "numerical_cpu_seconds", "artifact_write_wall_seconds")))
        predictions[key], features[key] = z["prediction32"], (z["features32"], z["design32"])
        records.append({"seed": seed, "distribution": distribution, "stride": stride, "arm": arm,
            "selected_artifact": name, "selected_index": selected["selected_index"], "head_calibration_stride": calibration_stride,
            **metrics, "logical_payload_bytes": payload, "mass_error": row["mass_error"], "minimum_state": row["minimum_state"]})
    index = {(r["seed"], r["distribution"], r["stride"], r["arm"]): r for r in records}
    recalibration, retention, bandwidth, groups = [], [], [], []
    for seed, distribution, stride in itertools.product(A.SEEDS, ("id", "ood"), C.STRIDES):
        control_key, calibrated_key = (seed, distribution, stride, ARMS[0]), (seed, distribution, stride, ARMS[1])
        for field, a, b in zip(("features", "design"), features[control_key], features[calibrated_key], strict=True):
            A.exact(f"{seed} {distribution} s{stride} baseline identical physical "+field, a, b)
        if stride == 1:
            A.exact(f"{seed} {distribution} stride1 duplicate baseline predictions", predictions[control_key], predictions[calibrated_key])
        control, calibrated = index[control_key], index[calibrated_key]
        recalibration.append({"seed": seed, "distribution": distribution, "stride": stride,
            "unchanged_stride1_head_mse": control["mse"], "stride_matched_head_mse": calibrated["mse"],
            "difference": calibrated["mse"]-control["mse"]})
        for arm in ARMS[2:]:
            current = index[(seed, distribution, stride, arm)]
            retention.append({"seed": seed, "distribution": distribution, "stride": stride, "arm": arm,
                "mse_difference_vs_same_stride_baseline": current["mse"]-calibrated["mse"],
                "a_mse_difference": current["a_mse"]-calibrated["a_mse"],
                "b_mse_difference": current["b_mse"]-calibrated["b_mse"],
                "b_retention_passed": current["b_mse"] <= calibrated["b_mse"]+.005})
    for seed, distribution, arm, stride in itertools.product(A.SEEDS, ("id", "ood"), ARMS, (2, 4, 8)):
        current, original = index[(seed, distribution, stride, arm)], index[(seed, distribution, 1, arm)]
        bandwidth.append({"seed": seed, "distribution": distribution, "stride": stride, "arm": arm,
            "mse": current["mse"], "stride1_mse": original["mse"], "mse_difference": current["mse"]-original["mse"],
            "mse_ratio": current["mse"]/original["mse"], "a_mse_difference": current["a_mse"]-original["a_mse"],
            "b_mse_difference": current["b_mse"]-original["b_mse"],
            "b_within_stride1_plus_005": current["b_mse"] <= original["b_mse"]+.005,
            "logical_payload_ratio": 1/stride,
            "same_selected_artifact": current["selected_artifact"] == original["selected_artifact"]})
    for cohort, seeds in (("all6", A.SEEDS), ("earlier3", A.SEEDS[:3]), ("additional3", A.SEEDS[3:])):
        for distribution, stride, arm in itertools.product(("id", "ood"), C.STRIDES, ARMS):
            rows = [index[(seed, distribution, stride, arm)] for seed in seeds]
            groups.append({"cohort": cohort, "distribution": distribution, "stride": stride, "arm": arm,
                **{k: float(np.mean([r[k] for r in rows])) for k in ("mse", "a_mse", "b_mse")}})
    expected_counts = {"forward64": 0, "forward32": 240, "episodes64": 0, "episodes32": 245760,
        "backward": 0, "head_fits": 0, "reference_forward32": 0, "reference_episodes32": 0}
    A.check("all fresh work and zero training", fresh["counts"] == execution["counts"] == expected_counts)
    A.check("successful execution", execution["status"] == "complete" and execution["error"] is None and outer["exit_code"] == 0)
    A.check("outer source freeze", outer["source_commit"] == C.SOURCE_FREEZE)
    A.check("outer inclusive time", outer["wall_seconds_including_imports"] >= execution["wall_seconds_after_imports"] >= 0)
    report = {"status": "pass" if all(r["passed"] for r in A.CHECKS) else "mismatch",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Independent stored fresh replay. Zero model forwards, head solves/refits, adjoints, or selection changes.",
        "limitations": ["State invariants are saved-summary checks, not a physical rerun.",
            "Each budget arm may select a different cached hidden setting and head at each stride; cross-budget comparisons are policies under different budgets, not necessarily the same weights.",
            "Only six template replication units; episode reuse does not increase the model sample size.",
            "Logical payload ratios exclude real WAN costs and do not certify dynamic latency or jitter."],
        "fit_commit": C.FIT_COMMIT, "fit_manifest_sha256": C.FIT_SEAL,
        "fresh_manifest_sha256": A.sha(args.fresh/"CANDIDATES.json"),
        "audit_source_sha256": A.sha(__file__), "fit_helper_sha256": A.sha(Path(C.__file__)), "numeric_helper_sha256": A.sha(Path(A.__file__)),
        "outer_receipt_sha256": A.sha(args.outer),
        "counts": {"checks": len(A.CHECKS), "failures": sum(not r["passed"] for r in A.CHECKS),
            "fresh_rows": len(records), "same_stride_retention": len(retention), "cross_budget_comparisons": len(bandwidth),
            "head_recalibration_comparisons": len(recalibration), "refits": 0, "model_forwards": 0},
        "prediction32_bitwise_mismatches": sum(not r["bitwise_identical"] for r in A.ARITHMETIC),
        "fresh_scores": records, "group_means": groups, "same_stride_retention": retention,
        "cross_budget_comparisons": bandwidth, "head_recalibration": recalibration,
        "prediction_arithmetic": A.ARITHMETIC, "execution": execution, "outer_execution": outer,
        "checks": A.CHECKS, "failures": [r for r in A.CHECKS if not r["passed"]],
        "audit_wall_seconds": time.perf_counter()-wall, "audit_cpu_seconds": time.process_time()-cpu}
    data = (json.dumps(report, indent=2, allow_nan=False)+"\n").encode()
    (args.output/"COMMUNICATION_FRESH_AUDIT.json").write_bytes(data)
    (args.output/"COMMUNICATION_FRESH_AUDIT.json.gz").write_bytes(gzip.compress(data, mtime=0))
    summary = {k: v for k, v in report.items() if k not in ("fresh_scores", "group_means", "same_stride_retention",
        "cross_budget_comparisons", "head_recalibration", "prediction_arithmetic", "checks")}
    summary["complete_json_sha256"] = hashlib.sha256(data).hexdigest()
    (args.output/"AUDIT_SUMMARY.json").write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n")
    for name, values in (("fresh_scores.csv", records), ("group_means.csv", groups), ("same_stride_retention.csv", retention),
                         ("cross_budget_comparisons.csv", bandwidth), ("head_recalibration.csv", recalibration)):
        with (args.output/name).open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(values[0]));writer.writeheader();writer.writerows(values)
    print(json.dumps({k: report[k] for k in ("status", "counts", "prediction32_bitwise_mismatches")}))
    print(json.dumps(report["failures"][:15], indent=2))
    return int(report["status"] != "pass")


if __name__ == "__main__":
    raise SystemExit(main())
