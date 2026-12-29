"""Read frozen upstream bytes and compare saved outcomes; run no experiment."""
import argparse
import ast
import hashlib
import json
import math
from pathlib import Path
import time

HERE = Path(__file__).resolve().parent
PREFIX = "experiments/multimodal_output_portfolio/"
SAMPLING = PREFIX + "initial_state_hcsn_sampling_20261228/"
ROOT = PREFIX + "sampled_root_training_20261228/"


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def differences(a, b, path=""):
    if isinstance(a, dict):
        need(isinstance(b, dict) and a.keys() == b.keys(), "key mismatch: " + path)
        return [row for key in sorted(a) for row in differences(a[key], b[key], path + "." + key)]
    if isinstance(a, list):
        need(isinstance(b, list) and len(a) == len(b), "shape mismatch: " + path)
        return [row for i, (x, y) in enumerate(zip(a, b))
                for row in differences(x, y, path + "[" + str(i) + "]")]
    if a == b:
        return []
    need(type(a) in (float, int) and type(b) in (float, int), "nonnumeric difference: " + path)
    need(math.isfinite(a) and math.isfinite(b), "nonfinite difference: " + path)
    return [{"path": path, "local": a, "colab": b,
             "within_2e_12": math.isclose(a, b, rel_tol=2e-12, abs_tol=2e-12)}]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, default=HERE.parents[2])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    started = time.perf_counter()
    spec_path = HERE / "UPSTREAM_6BB85878_89D163D_REVIEW_INPUTS.json"
    spec = json.loads(spec_path.read_bytes())
    entries = {row["path"]: row for row in spec["entries"]}
    need(len(entries) == len(spec["entries"]) == 31, "31 distinct upstream paths")
    need(all(row["type"] == "blob" and row["mode"] == "100644" and row["size"] <= 512000
             for row in entries.values()), "regular bounded upstream objects")
    need(not any(path.startswith("codex-rs/") for path in entries), "no Rust change in this delta")
    identities = {}
    for path in spec["reviewed_paths"]:
        raw = (args.input_root / path).read_bytes()
        expected = entries[path]
        git_sha = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        need(git_sha == expected["sha"] and len(raw) == expected["size"], "Git byte identity: " + path)
        identities[path] = {"bytes": len(raw), "sha256": sha(raw), "git_blob_sha1": git_sha}
        if path.endswith(".py"):
            ast.parse(raw, filename=path)
    need(len(identities) == 29, "29 source, prose and result files read")
    def doc(path):
        return json.loads((args.input_root / path).read_bytes())
    for prefix in (SAMPLING, ROOT):
        manifest = doc(prefix + "ARTIFACTS_SHA256.json")
        for name, identity in manifest["files"].items():
            path = prefix + name
            if path in identities:
                need(all(identities[path][key] == identity[key] for key in ("bytes", "sha256")),
                     "upstream manifest identity: " + path)
    qualification = doc(SAMPLING + "QUALIFICATION.json")
    for path, expected in qualification["source_sha256"].items():
        need(sha((args.input_root / path).read_bytes()) == expected, "HCSN dependency identity: " + path)
    local, cloud = doc(ROOT + "results_local.json"), doc(ROOT + "results_colab.json")
    comparison = doc(ROOT + "cloud_comparison.json")
    for label, result in (("local", local), ("colab", cloud)):
        q = doc(ROOT + "qualification_" + label + ".json")
        need(q["all_passed"] is True and all(row["exit_code"] == 0 for row in q["commands"]),
             "saved qualification exits: " + label)
        need(q["source_sha256"] == result["sources_sha256"], "source/results binding: " + label)
        for name, expected in q["source_sha256"].items():
            need(identities[ROOT + name]["sha256"] == expected, "sampled-root source: " + name)
        log = (args.input_root / (ROOT + "tests_" + label + ".log")).read_text()
        need(log.count(" ... ok\n") == 8 and "Ran 8 tests" in log and log.rstrip().endswith("OK"),
             "eight saved test successes: " + label)
        need(len(result["ratio_conditions"]) == 3 and len(result["roulette"]["conditions"]) == 3,
             "fixed experiment conditions")
        for row in result["ratio_conditions"]:
            need([x["batch"] for x in row["sample_size_conditions"]] == [1, 8, 64, 512, 4096], "batch plan")
            need(row["oracle"]["root_gradient"] > 0 > row["exact_n1_gradient_expectation"], "direction reversal retained")
        runs = result["training"]["runs"]
        need(len(runs) == 8, "all eight adaptive traces retained")
        for run in runs:
            need(len(run["exact_loss_trace"]) == 61 and len(run["gradient_trace"]) == 60, "complete trace")
            up = sum(b > a for a, b in zip(run["exact_loss_trace"], run["exact_loss_trace"][1:]))
            need(up == run["updates_increasing_exact_loss"], "nonmonotone updates retained")
            improved = run["exact_final_root_loss"] < run["exact_initial_root_loss"]
            need(improved == (run["mode"] == "full_score_and_pathwise"), "saved ablation direction")
    scientific_local = {key: value for key, value in local.items() if key not in ("runtime", "elapsed_seconds")}
    scientific_cloud = {key: value for key, value in cloud.items() if key not in ("runtime", "elapsed_seconds")}
    delta = differences(scientific_local, scientific_cloud)
    need(delta == comparison["scientific_field_differences"], "independent complete field differences")
    fixed = [row for row in delta if row["path"].startswith((".ratio_conditions", ".roulette"))]
    adaptive = [row for row in delta if row["path"].startswith(".training")]
    need(len(delta) == len(fixed) + len(adaptive) == 712, "all scientific differences classified")
    need(len(fixed) == 224 and all(row["within_2e_12"] for row in fixed), "fixed-theta difference scope")
    need(len(adaptive) == 488 and sum(not row["within_2e_12"] for row in adaptive) == 355,
         "adaptive discrepancy retained")
    for name, expected in comparison["source_results_sha256"].items():
        need(identities[ROOT + name]["sha256"] == expected, "comparison source identity")
    need(qualification["actual_four_step_training_update"]["gradient_tensors"] == 29
         and qualification["actual_four_step_training_update"]["gradient_missing_names"] == [], "all tensors connected")
    need(qualification["long_horizon"]["horizon"] == 32
         and qualification["long_horizon"]["forced_steps"] == [32, 7], "actual horizon, not request count")
    receipt_path = "research/ndu_portfolio_audit_20261228/R3_HCSN_PUBLIC_EXECUTION_RECEIPT.json"
    receipt = doc(receipt_path)
    need(receipt["state"] == "COLLECTED" and receipt["release_phase"] == "released"
         and receipt["outcome"]["compute_succeeded"] is True
         and receipt["bundle_all_passed"] is True, "actual Colab outcome and release")
    need(all(row["exit_code"] == 0 and row["timed_out"] is False for row in receipt["qualification_steps"]),
         "actual bundle child exits")
    need(identities[receipt_path]["sha256"] == doc(SAMPLING + "CLOUD_VERIFICATION.json")["execution_receipt"]["sha256"],
         "execution receipt source binding")
    result = {
        "schema": "hepta.upstream-sampled-training.saved-evidence-review.v1", "passed": True,
        "base": spec["base"], "head": spec["head"], "commits": spec["commits"],
        "upstream_paths": 31, "upstream_bytes": sum(row["size"] for row in entries.values()),
        "maximum_blob_bytes": max(row["size"] for row in entries.values()),
        "new_rust_files": 0, "byte_verified_files": identities,
        "object_identity_only_assets": [row for path, row in entries.items() if path not in identities],
        "source_dependency_hashes": qualification["source_sha256"],
        "fixed_theta_differences": {"count": len(fixed), "all_isclose": True,
                                    "max_absolute": max(abs(row["local"] - row["colab"]) for row in fixed)},
        "adaptive_differences": {"count": len(adaptive), "not_isclose": 355,
                                  "max_absolute": max(abs(row["local"] - row["colab"]) for row in adaptive)},
        "upstream_qualifications": {
            "local_tests": 8, "colab_tests": 8,
            "hcsn_actual_horizons": [2, 4, 32], "hcsn_gradient_tensors": 29,
            "hcsn_actual_update_samples": 128,
            "hcsn_parameter_displacement": qualification["actual_four_step_training_update"]["parameter_displacement_norm"],
            "local_root_seconds": doc(ROOT + "qualification_local.json")["elapsed_seconds"],
            "colab_root_seconds": doc(ROOT + "qualification_colab.json")["elapsed_seconds"],
            "hcsn_internal_seconds": qualification["elapsed_seconds"],
            "plan_execute_collect_seconds": sum(receipt["phase_elapsed_seconds"].values()),
        },
        "review_scope": "Original source/formula review and independent saved-byte comparison; no new experiment",
        "new_training_runs": 0, "new_native_calls": 0, "new_independent_evaluation_samples": 0,
        "reviewer_source_sha256": sha(Path(__file__).read_bytes()),
        "review_input_sha256": sha(spec_path.read_bytes()),
        "limitations": [
            "Finite-horizon synthetic feature and binomial qualification is not natural-media quality or RSI.",
            "Fixed parameter snapshots, common support, derivative interchange and valid cost/derivative bounds remain assumptions.",
            "Finite-batch normalized root gradients are biased; partition gradients have a different optimization scale.",
            "Randomized reciprocal real-arithmetic unbiasedness requires independence and no selective numerical rejection; hard caps retain bias.",
            "Different adaptive traces across two environments remain visible; no bitwise reproducibility claim.",
            "Saved public cloud receipts were checked; private runtime preimages and plot pixels were not independently re-executed.",
        ],
        "elapsed_seconds": time.perf_counter() - started,
    }
    encoded = json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(encoded, encoding="utf-8")
    print(encoded)


if __name__ == "__main__":
    main()
