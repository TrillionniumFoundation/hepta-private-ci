"""Read-only numerical review of saved actual-model evidence; no model execution."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import time
import numpy as np


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def array_digest(value):
    return hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()


def target_logs(logits, targets):
    result = []
    for row, target in zip(np.asarray(logits, dtype=np.float64), targets):
        differences = row - row[int(target)]
        maximum = float(np.max(differences))
        total = math.fsum(math.exp(float(x) - maximum) for x in differences)
        result.append(-maximum - math.log(total))
    return result


def head_from_checkpoint(path):
    with path.open("rb") as stream:
        header_length = struct.unpack("<Q", stream.read(8))[0]
        header = json.loads(stream.read(header_length))
        spec = header["embed_out.weight"]
        if spec["dtype"] not in ("F16", "F32"):
            raise ValueError("unregistered checkpoint storage dtype")
        lo, hi = spec["data_offsets"]
        stream.seek(8 + header_length + lo)
        data = stream.read(hi - lo)
    value = np.frombuffer(data, dtype="<f2" if spec["dtype"] == "F16" else "<f4")
    return value.astype(np.float32).reshape(spec["shape"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("review output already exists")
    started = time.monotonic()
    source = args.source.resolve()
    protocol = json.loads((source / "PROTOCOL.json").read_text())
    freeze = json.loads((source / "SOURCE_FREEZE.json").read_text())
    freeze_sha = digest(source / "SOURCE_FREEZE.json")
    checks = {}
    def check(name, condition):
        checks[name] = bool(condition)
    check("all_source_bytes_still_frozen", all(digest(source / p) == h for p, h in freeze["files"].items()))
    check("all_input_bytes_still_frozen", all(digest(source / p) == h for p, h in freeze["input_files"].items()))
    check("all_model_bytes_still_frozen", all(digest(args.model / p) == h for p, h in freeze["model"].items()))
    parent_head = head_from_checkpoint(args.model / "model.safetensors")
    with np.load(source / protocol["input_archive"], allow_pickle=False) as panel_archive:
        protection_labels = panel_archive["protection_labels"]
    check("complete_parent_head_shape", parent_head.shape == (protocol["vocabulary"], protocol["hidden_width"]))
    rows = []
    for item in protocol["cases"]:
        case = item["id"]
        folder = args.runs / case
        results_path = folder / "RESULTS.json"
        result = json.loads(results_path.read_text())
        receipt = json.loads((folder / "EXECUTION_RECEIPT.json").read_text())
        arm = result["arm"]
        prefix = case + "/"
        check(prefix + "identities", all(obj["case_id"] == case and obj["source_commit"] == args.source_commit
            and obj["source_freeze_sha256"] == freeze_sha and obj["protocol"] == protocol["id"]
            for obj in (result, receipt)))
        check(prefix + "process_complete", result["complete"] and receipt["complete"] and receipt["returncode"] == 0
            and not receipt["timed_out"] and not receipt["output_budget_stop"] and not receipt["errors"])
        check(prefix + "terminal_result_digest", digest(results_path) == receipt["terminal_result"]["sha256"])
        check(prefix + "logs_and_claim_digests", all(digest(args.runs / p) == spec["sha256"]
            for p, spec in receipt["logs"].items()) and
            digest(args.runs / (case + ".run_claim.json")) == receipt["claim"]["sha256"] and
            digest(args.runs / (case + ".process_started.json")) == receipt["process_started"]["sha256"])
        check(prefix + "floor_and_reference_digests",
            digest(folder / result["floor_solver"]["path"]) == result["floor_solver"]["sha256"] and
            digest(folder / result["reference_evidence"]["path"]) == result["reference_evidence"]["sha256"])
        row = {"case_id": case, "process_complete": result["complete"],
            "scientific_success": result["scientific_success"], "model_counts": result["model_counts"],
            "scientific_wall_seconds": result["wall_seconds"], "controller_wall_seconds": receipt["controller_wall_seconds"]}
        if not result["floor_solver"]["accepted"]:
            with np.load(folder / result["reference_evidence"]["path"], allow_pickle=False) as archive:
                no_floor_update = "floor_update" not in archive.files
            check(prefix + "rejection_preserved", not arm["evaluated"] and not arm["installation_started"] and
                not result["scientific_success"] and all(x == 0 for x in result["model_counts"].values()) and
                no_floor_update and not list(folder.glob("*_path_probability_candidate.npz")))
            row["rejection"] = arm["rejection"]
            rows.append(row)
            continue
        evidence = folder / arm["evidence"]["path"]
        check(prefix + "candidate_digest_and_size", digest(evidence) == arm["evidence"]["sha256"] and
            evidence.stat().st_size == arm["evidence"]["bytes"])
        with np.load(evidence, allow_pickle=False) as archive:
            arrays = {k: archive[k] for k in archive.files}
        check(prefix + "all_saved_arrays_finite", all(np.isfinite(value).all() for value in arrays.values()))
        targets, writable = arrays["targets"], arrays["writable"]
        check(prefix + "registered_targets_and_writable_rows", targets.tolist() == item["target_tokens"] and
            writable.tolist() == item["writable_tokens"] and int(targets[-1]) == protocol["eos_token"])
        check(prefix + "parent_rows_match_checkpoint_words",
            np.array_equal(arrays["parent_rows"].view(np.uint32), parent_head[writable].view(np.uint32)))
        installed = (arrays["parent_rows"].astype(np.float64) + arrays["update"].T).astype(np.float32)
        check(prefix + "exact_registered_two_stage_write",
            np.array_equal(installed.view(np.uint32), arrays["installed_rows"].view(np.uint32)))
        reconstructed = parent_head.copy()
        reconstructed[writable] = installed
        reconstructed_sha = array_digest(reconstructed)
        check(prefix + "complete_head_recorded_hashes", reconstructed_sha ==
            arm["installed_full_head_sha256_before_observations"] ==
            arm["installed_full_head_sha256_after_observations"])
        check(prefix + "reported_restore_hashes_match_pinned_parent", array_digest(parent_head) ==
            result["parent_full_head_sha256"] == result["final_full_head_sha256"] ==
            arm["restored_full_head_sha256"] and result["final_parent_restored"] and arm["parent_restored"])
        check(prefix + "reported_non_head_state_unchanged", arm["non_head_parameters_and_all_buffers_unchanged"])
        check(prefix + "fresh_features_exact_equal",
            np.array_equal(arrays["fresh_parent_teacher_hidden"], arrays["candidate_teacher_hidden"]) and
            np.array_equal(arrays["hidden"], arrays["fresh_parent_teacher_hidden"].astype(np.float64)))
        candidate_logits = arrays["candidate_teacher_logits"]
        logs = target_logs(candidate_logits, targets)
        log_probability = math.fsum(logs)
        probability = math.exp(log_probability)
        check(prefix + "independent_full_vocabulary_path_metrics",
            abs(log_probability - arm["teacher"]["teacher_path_log_probability"]) <= 1e-12 and
            max(abs(a-b) for a, b in zip(logs, arm["teacher"]["teacher_target_log_probabilities"])) <= 1e-12)
        check(prefix + "strict_probability_and_log_gates", probability >= protocol["rho"] and
            log_probability >= math.log(protocol["rho"]) and arm["strict_path_floor_passed"])
        check(prefix + "logits_hash", array_digest(candidate_logits) == arm["teacher"]["full_vocabulary_logits_sha256"])
        check(prefix + "saved_teacher_argmax_and_recorded_greedy",
            np.argmax(candidate_logits, axis=1).tolist() == targets.tolist() ==
            arm["greedy"]["generated_tokens"] and arm["greedy"]["exact_sequence_including_eos"])
        nonwritable = np.ones(protocol["vocabulary"], dtype=bool)
        nonwritable[writable] = False
        nonwritable_equal = np.array_equal(arrays["parent_teacher_logits"][:, nonwritable],
            candidate_logits[:, nonwritable])
        parent_protected = arrays["parent_protection_logits"].astype(np.float64)
        candidate_protected = arrays["candidate_protection_logits"].astype(np.float64)
        drift = float(np.max(np.abs(candidate_protected - parent_protected)))
        top1_changes = int(np.count_nonzero(parent_protected.argmax(axis=1) != candidate_protected.argmax(axis=1)))
        check(prefix + "independent_protection_logit_and_top1_metrics", drift == arm["protection"]["max_logit_drift"]
            and top1_changes == arm["protection"]["top1_changes"])
        parent_logs = target_logs(parent_protected, protection_labels)
        candidate_logs = target_logs(candidate_protected, protection_labels)
        nll_changes = [a - b for a, b in zip(parent_logs, candidate_logs)]
        check(prefix + "independent_protection_nll_metrics",
            max(abs(a - b) for a, b in zip(nll_changes, arm["protection"]["nll_changes"])) <= 1e-12)
        check(prefix + "fixed_protection_gates", drift <= protocol["protection"]["max_logit_drift"] and
            top1_changes == protocol["protection"]["top1_changes"] and
            arm["protection"]["max_abs_nll_change"] <= protocol["protection"]["max_abs_nll_change"] and
            arm["protection_passed"])
        energy = 0.5 * math.fsum(float(x) ** 2 for x in arrays["update"].ravel())
        check(prefix + "proposal_energy", abs(energy - arm["proposal_energy"]) <= 1e-12 * max(1.0, energy))
        observation = arm["observation"]
        observed_mean = math.fsum(observation["nll_changes"]) / len(observation["nll_changes"])
        check(prefix + "recorded_observation_rows_average", abs(observed_mean - observation["mean_nll_change"]) <= 1e-12)
        row.update(independent_path_probability=probability, independent_path_log_probability=log_probability,
            independent_protection_max_logit_drift=drift, independent_proposal_energy=energy,
            teacher_nonwritable_logits_exact_equal=nonwritable_equal,
            observation_reported_mean_nll_change=observation["mean_nll_change"],
            observation_raw_logits_saved=arm["observation_raw_logits_saved"],
            original_protection_residual_max=float(np.max(np.abs(
                arrays["protection_hidden"].astype(np.float64) @ arrays["update"]))),
            greedy_was_not_rerun=True, restoration_was_not_rerun=True)
        rows.append(row)
    output = {"schema": "pft.actual-evidence-independent-readback.v1",
        "source_commit": args.source_commit, "source_freeze_sha256": freeze_sha,
        "reviewer_source_sha256": digest(Path(__file__)), "new_model_runs": 0, "new_solvers": 0,
        "new_installations": 0, "numpy": np.__version__, "all_checks_passed": all(checks.values()),
        "check_count": len(checks), "checks": checks, "cases": rows,
        "scope": "Independent re-computation on saved full teacher/protection logits, F32 writes, pinned checkpoint and file digests. Greedy execution, restoration and non-head invariance are inspected original runner evidence; no second live execution. Observation raw logits were not saved, so only recorded per-row NLL averaging is rechecked.",
        "wall_seconds": time.monotonic() - started}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"all_checks_passed": output["all_checks_passed"], "checks": len(checks),
        "failed": [key for key, value in checks.items() if not value], "output": str(args.output)}))
    return 0 if output["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
