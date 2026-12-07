"""Audit all stored communication-matched heads and choices without fitting."""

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

SOURCE_FREEZE = "89266015a2a99bfd76ed90f2460b6abf0d71d344"
FIT_COMMIT = "2d29eb9b16916ced738e873e4640cc3de0044298"
FIT_SEAL = "eab70d3d9c75f661a7e13614b26047874300fe10188f1bf27723b0cac768061f"
SOURCE_HASHES = {
    "run_study.py": "6cf1fe618dd636b3a4cd2fb62730a1a2acbe425d264c8df2a657493e1e4f598c",
    "PROTOCOL.md": "acca36cd60e7b1f4b28b9779aa72b288bfe9c49e35673b7cecbfe7e23ac6418d",
    "PARENT.json": "e5d2b53ac88ceec7a5e36c3865c58b2691148d0a67896ab4a47a6c81281f4ab6"}
STRIDES = (1, 2, 4, 8)
CALIBRATION_SEAL = "5e2d8f56bb5499d89b9cabc3eb4b73d56ba8d24b310e560aab452d4c2719ae65"
FLOAT64_DOTS = []


def counts(n):
    return {"forward64": 0, "forward32": 2*n, "episodes64": 0, "episodes32": 192*n,
            "backward": 0, "head_fits": n, "reference_forward32": 0, "reference_episodes32": 0}


def seal(directory, expected=None):
    if expected:
        A.check(str(directory)+" manifest identity", A.sha(directory/"CANDIDATES.json") == expected)
    manifest = A.js(directory/"CANDIDATES.json")
    for name, value in manifest.items():
        A.check(str(directory)+" sealed "+name, Path(name).name == name and A.sha(directory/name) == value)
    return manifest


def dot64(label, d, w, saved):
    local = d @ w
    high_d, high_w = d.astype(np.longdouble), w.astype(np.longdouble)
    reference = np.sum(high_d*high_w, axis=1)
    magnitude = np.sum(abs(high_d*high_w), axis=1)
    unit = np.finfo(np.float64).eps/2
    bound = 8*unit/(1-8*unit)*magnitude + 32*np.finfo(np.longdouble).eps*(1+magnitude)
    A.check(label+" saved FP64 dot envelope", np.all(abs(saved.astype(np.longdouble)-reference) <= bound))
    A.check(label+" local FP64 dot envelope", np.all(abs(local.astype(np.longdouble)-reference) <= bound))
    FLOAT64_DOTS.append({"label": label, "bitwise_equal": bool(np.array_equal(local, saved)),
                        "maximum_difference": float(np.max(abs(local-saved)))})


def main():
    parser = argparse.ArgumentParser()
    for name in ("fit", "sources", "parent-fit", "calibration-fit", "upstream", "outer", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    args = parser.parse_args()
    wall, cpu = time.perf_counter(), time.process_time()
    args.output.mkdir(parents=True, exist_ok=False)
    manifest = seal(args.fit, FIT_SEAL)
    A.check("1186 sealed files", len(manifest) == 1186)
    A.check("seal exact file coverage including receipt", set(manifest) == {p.name for p in args.fit.iterdir() if p.is_file()}-{"CANDIDATES.json"})
    source, result, calibration, execution, outer = (A.js(p) for p in (args.fit/"SOURCE.json", args.fit/"FIT.json",
        args.fit/"CALIBRATION.json", args.fit/"EXECUTION.json", args.outer))
    A.check("fixed source identities", source["files"] == SOURCE_HASHES)
    A.check("source publication identity/phase", source["source_commit"] == SOURCE_FREEZE and source["phase"] == "fit")
    for name, expected in SOURCE_HASHES.items():
        A.check("actual source "+name, A.sha(args.sources/name) == expected)
    pins = A.js(args.sources/"PARENT.json")
    for name, expected in pins["parent_fit_files"].items():
        A.check("pinned parent "+name, A.sha(args.parent_fit/name) == expected)
    parent_manifest = seal(args.parent_fit)
    original_source = args.sources.parent/"ingress_edit"
    for name, expected in pins["parent_source_files"].items():
        A.check("imported parent source "+name, A.sha(original_source/name) == expected)
    parent_archive = args.parent_fit.parent/(args.parent_fit.name+".tar.gz")
    A.check("original parent published archive", A.sha(parent_archive) == pins["parent_archive_sha256"])
    for row in A.js(original_source/"UPSTREAM.json")["files"]:
        content = (args.upstream/row["path"]).read_bytes()
        A.check("upstream source "+row["path"], hashlib.sha256(content).hexdigest() == row["sha256"] and hashlib.sha1(b"blob "+str(len(content)).encode()+b"\0"+content).hexdigest() == row["git_blob"])
    comparison_manifest = seal(args.calibration_fit, CALIBRATION_SEAL)
    A.check("fit complete and fresh unused", result["complete"] is True and calibration["complete"] is True and result["fresh_access"] is False)
    expected_keys = {(seed, stride, method, index) for seed in A.SEEDS for stride in STRIDES
                     for method in ("frozen",)+A.METHODS for index in ((-1,) if method == "frozen" else range(16))}
    keys = [(r["seed"], r["stride"], r["method"], r["index"]) for r in calibration["rows"]]
    A.check("all 1176 distinct candidate records", len(keys) == len(set(keys)) == 1176 and set(keys) == expected_keys)
    expected_order = []
    for slot, seed in enumerate(A.SEEDS):
        for stride_slot, stride in enumerate(STRIDES):
            rotation = (slot+stride_slot) % 3
            for method in ("frozen",)+A.METHODS[rotation:]+A.METHODS[:rotation]:
                expected_order += [(seed, stride, method, index) for index in ((-1,) if method == "frozen" else range(16))]
    A.check("method rotation and stable candidate order", keys == expected_order)
    datasets, bases = {}, {}
    for seed in A.SEEDS:
        data, parent_data = A.arrays(args.fit/f"{seed}_development.npz"), A.arrays(args.parent_fit/f"{seed}_development.npz")
        for name in ("x", "y", "xv", "yv"):
            A.exact(str(seed)+" same development "+name, data[name], parent_data[name])
        datasets[seed], bases[seed] = data, A.arrays(args.parent_fit/f"{seed}_frozen.npz")
    diagnostics, cross_study, index_rows = [], [], {}
    for row in calibration["rows"]:
        seed, stride, method, index = (row[k] for k in ("seed", "stride", "method", "index"))
        label = row["artifact"]
        expected_parent = f"{seed}_frozen.npz" if method == "frozen" else f"{seed}_{method}_{index:02d}.npz"
        A.check(label+" original artifact identity", row["parent_artifact"] == expected_parent and row["parent_sha256"] == parent_manifest[expected_parent])
        A.check(label+" saved artifact identity", label == f"s{stride}_{expected_parent}" and A.sha(args.fit/label) == row["sha256"])
        z, parent, base, data = A.arrays(args.fit/label), A.arrays(args.parent_fit/expected_parent), bases[seed], datasets[seed]
        for k in ("theta", "center32", "scale32"):
            A.exact(label+" unchanged "+k, z[k], parent[k])
        for k in ("center32", "scale32"):
            A.exact(label+" shared baseline "+k, z[k], base[k])
        A.exact(label+" declared theta", z["theta"], row["theta"])
        for k in [k for k in parent if k.startswith("param_")]:
            A.exact(label+" unchanged hidden "+k, z[k], parent[k])
            A.check(label+" hidden finite FP32 "+k, z[k].dtype == np.float32 and np.all(np.isfinite(z[k])))
        for k, shape, dtype in (("weights64", (8,), np.float64), ("weights32", (8,), np.float32),
                ("train_features32", (128, 3), np.float32), ("validation_features32", (64, 3), np.float32),
                ("train_design32", (128, 8), np.float32), ("validation_design32", (64, 8), np.float32),
                ("train_prediction32", (128,), np.float32), ("validation_prediction32", (64,), np.float32),
                ("train_prediction64", (128,), np.float64), ("validation_prediction64", (64,), np.float64)):
            A.check(label+" shape/type/finite "+k, z[k].shape == shape and z[k].dtype == dtype and np.all(np.isfinite(z[k])))
        A.exact(label+" head cast", z["weights32"], z["weights64"].astype(np.float32))
        dt = A.design(z["train_features32"], data["x"][:, -1, 4], z["center32"], z["scale32"])
        dv = A.design(z["validation_features32"], data["xv"][:, -1, 4], z["center32"], z["scale32"])
        A.exact(label+" train FP32 design", dt, z["train_design32"])
        A.exact(label+" validation FP32 design", dv, z["validation_design32"])
        d, w, y = dt.astype(np.float64), z["weights64"], data["y"]
        error = d@w-y
        denominator = 1+np.max(abs(d.T@y))
        stationarity = float(np.max(abs(d.T@error + len(y)*A.RIDGE*A.PENALTY*w))/denominator)
        deployed = z["weights32"].astype(np.float64)
        deployed_stationarity = float(np.max(abs(d.T@(d@deployed-y)+len(y)*A.RIDGE*A.PENALTY*deployed))/denominator)
        objective = .5*(float(error@error)/len(y)+A.RIDGE*float((A.PENALTY*w)@w))
        augmented = np.vstack([d, np.diag(np.sqrt(len(y)*A.RIDGE*A.PENALTY))])
        singular = np.linalg.svd(augmented, compute_uv=False)
        rank = int(np.count_nonzero(singular > singular[0]*np.finfo(np.float64).eps*max(augmented.shape)))
        A.check(label+" ridge stationary", stationarity <= 1e-7)
        A.close(label+" saved stationarity64", stationarity, row["head64"]["stationarity"])
        A.close(label+" saved deployed stationarity", deployed_stationarity, row["deployed_stationarity"])
        A.close(label+" saved ridge objective", objective, row["head64"]["objective"])
        A.close(label+" saved singular values", singular, row["head64"]["singular_values"], atol=1e-10, rtol=1e-10)
        A.check(label+" full rank and recorded rank", rank == 8 == row["head64"]["rank"])
        for prefix, design, target, query, stored_metrics in (("train", dt, y, data["x"][:, -1, 4], row["train_metrics"]),
                ("validation", dv, data["yv"], data["xv"][:, -1, 4], row)):
            A.check_prediction(label+" "+prefix, design, z["weights32"], z[prefix+"_prediction32"])
            dot64(label+" "+prefix, design.astype(np.float64), w, z[prefix+"_prediction64"])
            for metric, value in A.metrics(z[prefix+"_prediction32"], target, query).items():
                A.exact(label+" "+prefix+" "+metric, value, stored_metrics[metric])
            invariant = row["state_invariants"][prefix]
            A.check(label+" recorded state gate "+prefix, np.isfinite(invariant["mass_error"]) and 0 <= invariant["mass_error"] <= 1e-4 and np.isfinite(invariant["minimum_state"]) and -1e-7 <= invariant["minimum_state"] <= 0)
        A.check(label+" candidate operation counts", row["counts"] == counts(1))
        A.check(label+" nonnegative separate costs", all(np.isfinite(row[k]) and row[k] >= 0 for k in ("numerical_wall_seconds", "numerical_cpu_seconds", "artifact_write_wall_seconds")))
        if stride == 1:
            previous_name = f"{seed}_matched_frozen.npz" if method == "frozen" else expected_parent
            previous = A.arrays(args.calibration_fit/previous_name)
            common = ("theta", "center32", "scale32", "weights64", "weights32", "train_features32",
                      "validation_features32", "train_prediction32", "validation_prediction32")+tuple(k for k in z if k.startswith("param_"))
            identical = all(z[k].dtype == previous[k].dtype and z[k].shape == previous[k].shape and z[k].tobytes() == previous[k].tobytes() for k in common)
            A.check(label+" stride1 cross-study exact bytes", identical)
            cross_study.append({"artifact": label, "sha256": row["sha256"], "previous_artifact": previous_name,
                "previous_sha256": comparison_manifest[previous_name], "all_fields_byte_equal": identical})
        diagnostic = {"seed": seed, "stride": stride, "method": method, "index": index,
            "stationarity64": stationarity, "deployed_stationarity": deployed_stationarity, "rank": rank,
            "maximum_head_abs": float(np.max(abs(w))), "condition_augmented": float(singular[0]/singular[-1]),
            "objective": objective, "mse": row["mse"], "a_mse": row["a_mse"], "b_mse": row["b_mse"],
            "numerical_wall_seconds": row["numerical_wall_seconds"], "artifact_write_wall_seconds": row["artifact_write_wall_seconds"]}
        diagnostics.append(diagnostic)
        index_rows[(seed, stride, method, index)] = row
    expected_selection = list(dict.fromkeys(k[:3] for k in expected_order))
    A.check("all 96 ordered choices", [(r["seed"], r["stride"], r["method"]) for r in result["selected"]] == expected_selection)
    selection_rows = []
    for selected in result["selected"]:
        seed, stride, method = (selected[k] for k in ("seed", "stride", "method"))
        baseline = index_rows[(seed, stride, "frozen", -1)]
        best, eligible = baseline, 0
        indices = (-1,) if method == "frozen" else range(16)
        for index in indices:
            row = index_rows[(seed, stride, method, index)]
            admitted = row["b_mse"] <= baseline["b_mse"]+.005
            A.check(row["artifact"]+" eligibility", row["retention_eligible"] == admitted)
            eligible += int(admitted)
            if admitted and row["mse"] < best["mse"]:
                best = row
        A.check(f"{seed} s{stride} {method} exact selection", selected["selected_index"] == best["index"] and selected["selected_artifact"] == best["artifact"] and selected["selected_sha256"] == best["sha256"])
        A.check(f"{seed} s{stride} {method} candidate/eligible counts", selected["candidate_count"] == len(indices) and selected["eligible_cached_candidates"] == eligible)
        A.exact(f"{seed} s{stride} {method} reference B", selected["baseline_b_validation_mse"], baseline["b_mse"])
        for metric in ("mse", "a_mse", "b_mse"):
            A.exact(f"{seed} s{stride} {method} selected "+metric, selected["validation"][metric], best[metric])
        A.check(f"{seed} s{stride} {method} operation counts", selected["counts"] == counts(len(indices)))
        A.check(f"{seed} s{stride} {method} method times", selected["wall_seconds"] >= 0 and selected["cpu_seconds"] >= 0)
        selection_rows.append({"seed": seed, "stride": stride, "method": method, "index": best["index"],
            "eligible_cached_candidates": eligible, "theta": best["theta"], **selected["validation"],
            "wall_seconds": selected["wall_seconds"]})
    A.check("all incremental operation counts", result["counts"] == execution["counts"] == counts(1176))
    A.check("parent cost history unchanged", execution["inherited_parent_costs"] == pins["parent_fit_execution"])
    A.check("successful complete receipts", execution["status"] == "complete" and execution["error"] is None and outer["exit_code"] == 0)
    A.check("outer published source", outer["source_commit"] == SOURCE_FREEZE)
    A.check("outer contains imports", outer["wall_seconds_including_imports"] >= execution["wall_seconds_after_imports"] >= 0)
    A.check("no new hidden/GPU/external calls", execution["hidden_candidates_generated"] == 0 and execution["gpu_used"] is False and execution["external_model_calls"] == 0)
    report = {"status": "pass" if all(r["passed"] for r in A.CHECKS) else "mismatch",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Independent stored fit audit: zero head solves/refits, zero model forward/adjoint, no original experiment imports, no fresh data read.",
        "limitations": ["Physical trajectories are not re-executed; state invariants are recorded-summary checks.",
            "FP32 deployed stationarity is a diagnostic, not a post hoc added rejection gate.",
            "Source review occurred after fitting but before fresh; numeric audit uses the published frozen fit."],
        "source_freeze": SOURCE_FREEZE, "published_fit_commit": FIT_COMMIT, "candidate_seal_sha256": FIT_SEAL,
        "source_hashes": SOURCE_HASHES, "audit_script_sha256": A.sha(__file__), "helper_sha256": A.sha(Path(A.__file__)),
        "fit_json_sha256": A.sha(args.fit/"FIT.json"), "calibration_json_sha256": A.sha(args.fit/"CALIBRATION.json"),
        "outer_receipt_sha256": A.sha(args.outer),
        "counts": {"checks": len(A.CHECKS), "failures": sum(not r["passed"] for r in A.CHECKS),
            "stored_heads": len(diagnostics), "selections": len(selection_rows), "cross_study_pairs": len(cross_study),
            "prediction32_batches": len(A.ARITHMETIC), "prediction64_batches": len(FLOAT64_DOTS),
            "refits": 0, "model_forwards": 0, "fresh_access": False},
        "max_stationarity64": max(r["stationarity64"] for r in diagnostics),
        "max_deployed_stationarity": max(r["deployed_stationarity"] for r in diagnostics),
        "max_head_abs": max(r["maximum_head_abs"] for r in diagnostics),
        "prediction32_bitwise_mismatches": sum(not r["bitwise_identical"] for r in A.ARITHMETIC),
        "prediction64_bitwise_mismatches": sum(not r["bitwise_equal"] for r in FLOAT64_DOTS),
        "cross_study_byte_mismatches": sum(not r["all_fields_byte_equal"] for r in cross_study),
        "candidate_diagnostics": diagnostics, "selected": selection_rows, "cross_study": cross_study,
        "prediction32_arithmetic": A.ARITHMETIC, "prediction64_arithmetic": FLOAT64_DOTS,
        "execution": execution, "outer_execution": outer, "checks": A.CHECKS,
        "failures": [r for r in A.CHECKS if not r["passed"]],
        "audit_wall_seconds": time.perf_counter()-wall, "audit_cpu_seconds": time.process_time()-cpu}
    encoded = (json.dumps(report, indent=2, allow_nan=False)+"\n").encode()
    (args.output/"COMMUNICATION_FIT_AUDIT.json").write_bytes(encoded)
    (args.output/"COMMUNICATION_FIT_AUDIT.json.gz").write_bytes(gzip.compress(encoded, mtime=0))
    small = {k: v for k, v in report.items() if k not in ("candidate_diagnostics", "selected", "cross_study",
        "prediction32_arithmetic", "prediction64_arithmetic", "checks")}
    small["complete_json_sha256"] = hashlib.sha256(encoded).hexdigest()
    (args.output/"AUDIT_SUMMARY.json").write_text(json.dumps(small, indent=2, allow_nan=False)+"\n")
    for name, rows in (("candidate_diagnostics.csv", diagnostics), ("selected.csv", selection_rows), ("cross_study.csv", cross_study)):
        with (args.output/name).open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader();writer.writerows(rows)
    print(json.dumps({k: report[k] for k in ("status", "counts", "max_stationarity64", "max_deployed_stationarity", "max_head_abs", "prediction32_bitwise_mismatches", "prediction64_bitwise_mismatches", "cross_study_byte_mismatches")}))
    print(json.dumps(report["failures"][:20], indent=2))
    return int(report["status"] != "pass")


if __name__ == "__main__":
    raise SystemExit(main())
