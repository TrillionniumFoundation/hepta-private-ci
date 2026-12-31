"""Read-only numerical review of the single frozen WSP v1 result; no fitting."""
import argparse
import hashlib
import json
import math
from pathlib import Path

RAW_SHA = "c86a33dd51547e8402a0121466c82b767636e784980d8e2f5b5776b1a8e00d2f"
GRID = sorted({k / 16 for k in range(17)} | {2.**-k for k in range(5, 13)})


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def original_F(image, speech):
    y = [-.25 - v for v in image] + [-.25 - .5 * v for v in speech]
    mean = math.fsum(y) / 128
    variance = math.fsum((v - mean)**2 for v in y) / 128
    return mean - .1 * (math.sqrt(1 + variance) - 1)


def review(raw, receipt, repo):
    r = json.loads(raw.read_text())
    checks, differences = [], {"F_reduction_maxabs": 0., "U_equation_maxabs": 0., "MSE_mean_maxabs": 0.}
    def check(name, condition):
        checks.append({"name": name, "passed": bool(condition)})
    check("raw_identity", digest(raw) == RAW_SHA)
    write = json.loads(receipt.read_text())
    check("write_receipt", write["output_sha256"] == RAW_SHA and write["output_bytes"] == raw.stat().st_size and write["exit_code"] == 0)
    check("completed", r["status"] == "COMPLETED")
    base = repo / "tools/hcsn/wsp_speech_line_20261230"
    for filename, key in (("runner.py", "runner_sha256"), ("PROTOCOL.json", "machine_protocol_sha256")):
        check("source_" + filename, digest(base / filename) == r["provenance"][key])
    check("theory_protocol", digest(raw.parent / "WSP_SPEECH_EDIT_PROTOCOL.zh.md") == r["provenance"]["theory_protocol_sha256"])
    methods = {"parent": r["parent"], **r["methods"]}
    metrics, selections = {}, {}
    for name, method in methods.items():
        metrics[name] = {}
        for split, entry in method["splits"].items():
            speech, image = entry["speech_MSE"]["per_example"], entry["image_MSE"]["per_example"]
            ndu = entry["NDU"]
            check(name + "." + split + ".atoms", len(speech) == len(image) == 64 and ndu["atoms"] == 128)
            check(name + "." + split + ".fixed_image", image == r["parent"]["splits"][split]["image_MSE"]["per_example"])
            f_error = abs(original_F(image, speech) - ndu["rhs"])
            u = ndu["value"]
            u_error = abs(1.02 * u + .005 * math.log1p(2 * math.sinh(.5 * u)**2) - ndu["rhs"])
            mse_error = abs(math.fsum(speech) / 64 - entry["speech_MSE"]["mean"])
            differences["F_reduction_maxabs"] = max(differences["F_reduction_maxabs"], f_error)
            differences["U_equation_maxabs"] = max(differences["U_equation_maxabs"], u_error)
            differences["MSE_mean_maxabs"] = max(differences["MSE_mean_maxabs"], mse_error)
            check(name + "." + split + ".original_objective", max(f_error, u_error, mse_error) <= 2e-12)
            parent = r["parent"]["splits"][split]
            zero = r["methods"]["zero"]["splits"][split]
            p, z, value = parent["speech_MSE"]["mean"], zero["speech_MSE"]["mean"], entry["speech_MSE"]["mean"]
            metrics[name][split] = {"speech_MSE": {k:v for k,v in entry["speech_MSE"].items() if k != "per_example"},
                "F": ndu["rhs"], "U": ndu["value"], "delta_F_from_parent": ndu["rhs"] - parent["NDU"]["rhs"],
                "delta_U_from_parent": ndu["value"] - parent["NDU"]["value"],
                "MSE_reduction_from_parent_fraction": 1 - value / p, "MSE_excess_over_zero_fraction": value / z - 1,
                "examples_better_equal_worse_than_zero": [sum(a < b for a,b in zip(speech, zero["speech_MSE"]["per_example"])),
                    sum(a == b for a,b in zip(speech, zero["speech_MSE"]["per_example"])), sum(a > b for a,b in zip(speech, zero["speech_MSE"]["per_example"]))],
                "valid_logits": entry["valid_logits"]}
    for name in ("ridge", "gd"):
        method, cost = r["methods"][name], r["costs"][name]["counts"]
        current = r["parent"]["splits"]["train"]["NDU"]["rhs"]
        selections[name], trial_count, zero_hits, rejected = [], 0, 0, 0
        for i, step in enumerate(method["steps"]):
            prefix = name + ".step" + str(i)
            trials = step["trials"]
            expected = sorted(set(step["alpha_max"] * a for a in GRID))
            check(prefix + ".grid", [t["alpha"] for t in trials] == expected)
            check(prefix + ".chain", step["parent_F"] == current)
            scored = [t for t in trials if t["status"] == "SCORED"]
            best = min(scored, key=lambda t: (-t["F"], t["alpha"]))
            gain = best["F"] - current
            chosen = best["alpha"] if best["alpha"] > 0 and gain >= 8e-12 else 0.
            check(prefix + ".choice", best["alpha"] == step["best_observed_alpha"] and chosen == step["chosen_alpha"] and gain == step["best_observed_delta_F"])
            for j, trial in enumerate(scored):
                f_error = abs(original_F(r["parent"]["splits"]["train"]["image_MSE"]["per_example"], trial["speech_MSE"]["per_example"]) - trial["F"])
                differences["F_reduction_maxabs"] = max(differences["F_reduction_maxabs"], f_error)
                check(prefix + ".trial" + str(j) + ".objective", f_error <= 2e-12 and trial["F"] == trial["NDU_moments"]["rhs"])
            selected = next(t for t in scored if t["alpha"] == chosen)
            check(prefix + ".slab", all(t.get("post_cast_slab_margin", 0) >= 0 for t in scored))
            selections[name].append({"step": i, "chosen_alpha": chosen, "alpha_max": step["alpha_max"],
                                     "delta_F": selected["F"] - current, "trial_count": len(trials)})
            current = selected["F"]
            trial_count += len(trials)
            zero_hits += sum(t.get("score_reused", False) for t in trials)
            rejected += len(trials) - len(scored)
        check(name + ".final_F", current == method["splits"]["train"]["NDU"]["rhs"])
        check(name + ".trial_accounting", trial_count == cost["trial_points_considered"] and zero_hits == cost["zero_step_score_cache_hits"] and rejected == 0)
        check(name + ".frozen_recheck", method["recheck"]["identity_exact"] and method["recheck"]["repeat_F_difference"] == 0 and not method["failures"])
        check(name + ".head_calls", cost["head_batch_forward_calls"] == cost["head_batch_forward_completed"])
    locked = {name: (method["parameter_identity"] if name in ("ridge", "gd") else method["prediction_vector_identity"]) for name,method in r["methods"].items()}
    check("training_selection_lock", hashlib.sha256(canonical(locked)).hexdigest() == r["training_selection_lock_sha256"] and r["all_training_choices_frozen_before_development"])
    trace = r["original_implicit_trace"]
    check("root_accounting", len(trace) == 15 and sum(x["scalar_iterations"] for x in trace) == 1200 and all(x["status"] == "SUCCEEDED" for x in trace))
    check("parent_replay", all(v == 0 for x in r["parent_replay"].values() for v in x.values()))
    zero_energy = {s: metrics["zero"][s]["speech_MSE"]["mean"] for s in ("train", "val", "test")}
    ratio = r["costs"]["gd"]["phases"]["training_arm_total"]["wall_seconds"] / r["costs"]["ridge"]["phases"]["training_arm_total"]["wall_seconds"]
    return {"schema": "hepta.wsp.speech-result-review.v1", "raw_sha256": RAW_SHA,
        "analysis_only_no_fitting": True, "status": "PASSED" if all(x["passed"] for x in checks) else "FAILED",
        "check_count": len(checks), "failures": [x for x in checks if not x["passed"]], "checks": checks,
        "floating_reduction_diagnostics_not_outward_bounds": differences, "metrics": metrics, "selections": selections,
        "zero_prediction_target_energy": {"per_utterance_mean_energy": zero_energy,
            "train_over_val": zero_energy["train"] / zero_energy["val"], "train_over_test": zero_energy["train"] / zero_energy["test"]},
        "parameter_changes": {n:r["methods"][n]["parameter_change"] for n in ("ridge", "gd")},
        "ridge_over_gd_head_edit_norm": r["methods"]["ridge"]["parameter_change"]["relative_parent_head_l2"] / r["methods"]["gd"]["parameter_change"]["relative_parent_head_l2"],
        "GD_over_ridge_training_arm_wall_ratio": ratio, "costs": r["costs"], "total_cost": r["total_cost"],
        "write_receipt": write, "provenance": r["provenance"], "candidate_hashes": {n:r["methods"][n]["private_candidate"] for n in ("ridge", "gd")}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    directory = Path(__file__).resolve().parent
    raw = directory / "WSP_SPEECH_RESULTS.v1.json"
    result = review(raw, raw.with_name(raw.name + ".write.json"), directory.parents[1])
    result["review_source_sha256"] = digest(__file__)
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"status": result["status"], "checks": result["check_count"], "failures": result["failures"],
                      "diagnostics": result["floating_reduction_diagnostics_not_outward_bounds"]}))
    return 0 if result["status"] == "PASSED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
