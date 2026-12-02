"""One fixed131 native terminal-permutation qualification; no retries or raw-law run."""
import time
CPU_SELF0, WALL0 = time.process_time(), time.monotonic()
from fractions import Fraction as F
from pathlib import Path
import ctypes
import hashlib
import json
import os
import resource
import signal
import shutil
import stat
import subprocess
import sys
import traceback

CHILD0 = resource.getrusage(resource.RUSAGE_CHILDREN)
import numpy as np
import audit
import preparation as prep

IMPORT_CPU = time.process_time() - CPU_SELF0
IMPORT_WALL = time.monotonic() - WALL0


def total_cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return (time.process_time() - CPU_SELF0 + usage.ru_utime + usage.ru_stime
            - CHILD0.ru_utime - CHILD0.ru_stime)


def interval_mean(values):
    return (sum((band[0] for band in values), F(0)) / len(values),
            sum((band[1] for band in values), F(0)) / len(values))


def artifact_audit(prepared, first, reused, protocol, guard=None):
    store = prepared["state_dir"] / "weight-program-artifacts-v1"
    store_metadata = store.lstat()
    assert stat.S_ISDIR(store_metadata.st_mode) and not store.is_symlink()
    assert store_metadata.st_uid == os.geteuid() and stat.S_IMODE(store_metadata.st_mode) == 0o700
    ids = [prepared["baseline_program_id"], prepared["candidate_program_id"]]
    assert len(set(ids)) == 2
    assert sorted(path.name for path in store.iterdir()) == sorted(ids)
    expected_fields = {
        "schema", "artifact_id", "creator_profile", "creator_implementation_sha256",
        "program_kind", "semantic_profile", "operator_implementation_sha256", "base_path",
        "base_sha256", "checkpoint_sha256", "model_sha256", "byte_length", "layout_version",
        "network_words", "changed_network_words", "network_payload_sha256",
        "target_contract_sha256", "control_arithmetic_profile", "restoration_artifact_id"}
    records = []
    for index, name in enumerate(("restoration", "candidate")):
        source = first[name]
        artifact_id = ids[index]
        directory = store / artifact_id
        directory_metadata = directory.lstat()
        assert stat.S_ISDIR(directory_metadata.st_mode) and not directory.is_symlink()
        assert directory_metadata.st_uid == os.geteuid() and stat.S_IMODE(directory_metadata.st_mode) == 0o700
        assert sorted(path.name for path in directory.iterdir()) == ["manifest.json", "model.safetensors"]
        artifact_path, manifest_path = directory / "model.safetensors", directory / "manifest.json"
        assert str(artifact_path) == source["artifact_path"] and str(manifest_path) == source["manifest_path"]
        for path in (artifact_path, manifest_path):
            metadata = path.lstat()
            assert stat.S_ISREG(metadata.st_mode) and metadata.st_nlink == 1
            assert metadata.st_uid == os.geteuid() and stat.S_IMODE(metadata.st_mode) == 0o600
        raw = artifact_path.read_bytes()
        assert raw == prepared["base_raw"]
        manifest_raw = manifest_path.read_bytes()
        manifest = prep.loads(manifest_raw)
        assert set(manifest) == expected_fields
        assert manifest["artifact_id"] == source["artifact_id"] == artifact_id
        content = dict(manifest)
        del content["artifact_id"]
        canonical = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()
        derived = "wsp1_" + prep.sha(b"hepta.compiled-structural-program-manifest.v1\0" + canonical)
        assert derived == artifact_id
        assert manifest["schema"] == "hepta.weight.structural-program.v1"
        assert manifest["creator_profile"] == prep.CREATOR_PROFILE
        assert manifest["creator_implementation_sha256"] == protocol["creator_implementation_sha256"]
        assert manifest["operator_implementation_sha256"] == protocol["implementation_sha256"]
        assert manifest["base_path"] == str(prepared["inputs"] / "base4324.safetensors")
        assert manifest["base_sha256"] == manifest["model_sha256"] == protocol["inputs"]["base_sha256"]
        assert manifest["checkpoint_sha256"] == protocol["inputs"]["checkpoint_sha256"]
        assert manifest["byte_length"] == len(raw)
        assert manifest["layout_version"] == "unchanged-original85-48-4-container.v1"
        assert manifest["network_words"] == 4324 and manifest["changed_network_words"] == 0
        assert manifest["network_payload_sha256"] == prep.sha(prepared["network_payload"])
        assert manifest["target_contract_sha256"] == protocol["target_contract_sha256"]
        if name == "restoration":
            assert manifest["program_kind"] == "baseline_decoder_v1"
            assert manifest["semantic_profile"] == "hepta.joint-renewal.original-decoder.v1"
            assert manifest["control_arithmetic_profile"] == "hepta.joint-renewal.original-f64-decoder.v1"
            assert manifest["restoration_artifact_id"] is None
        else:
            assert manifest["program_kind"] == "normalized_terminal_permutation_v1"
            assert manifest["semantic_profile"] == prep.PROFILE
            assert manifest["control_arithmetic_profile"] == prep.ARITHMETIC
            assert manifest["restoration_artifact_id"] == ids[0]
        assert reused[name] == source
        if guard is not None:
            assert guard[name] == source
        records.append({"kind": name, "artifact_id": artifact_id, "model_bytes": len(raw),
                        "model_sha256": prep.sha(raw), "manifest_sha256": prep.sha(manifest_raw),
                        "canonical_manifest_id_independently_recomputed": True,
                        "mode": "0600", "nlink": 1})
    assert first["baseline_reused"] is False and first["candidate_reused"] is False
    assert reused["baseline_reused"] is True and reused["candidate_reused"] is True
    for receipt in (first, reused):
        assert receipt["schema"] == "hepta.weight.structural-program-create-receipt.v1"
        assert receipt["profile"] == prep.CREATOR_PROFILE
        assert receipt["implementation_sha256"] == protocol["creator_implementation_sha256"]
        assert receipt["native_construction"] is True and receipt["model_forward_calls"] == 0
        assert receipt["original_model_bytes_preserved"] is True
        assert receipt["program_restoration_artifact_verified"] is True
        assert receipt["candidate_program_artifact_id"] == ids[1]
        assert receipt["baseline_program_artifact_id"] == ids[0]
        assert receipt["changed_network_words"] == 0 and receipt["tensor_patch_used"] is False
        assert receipt["active_model_pointer_changed"] is False and receipt["behavior_evaluated"] is False
        assert receipt["base_sha256"] == protocol["inputs"]["base_sha256"]
        assert receipt["checkpoint_sha256"] == protocol["inputs"]["checkpoint_sha256"]
        expected_pair = prep.sha(("hepta.structural-program-pair.v1\0" + ids[0] + "\0" + ids[1]).encode())
        assert receipt["pair_digest"] == expected_pair
    if guard is not None:
        assert guard["schema"] == "hepta.weight.terminal-permutation-guard.v1"
        assert guard["profile"] == prep.PROFILE and guard["operation"] == "roundtrip"
        assert guard["implementation_sha256"] == protocol["implementation_sha256"]
        assert guard["creator_implementation_sha256"] == protocol["creator_implementation_sha256"]
        assert guard["candidate_program_artifact_id"] == ids[1] and guard["baseline_program_artifact_id"] == ids[0]
        assert guard["native_program_owner_verified"] is True
        assert guard["program_restoration_artifact_verified"] is True
        assert guard["original_model_bytes_preserved"] is True
        assert guard["changed_network_words"] == 0 and guard["tensor_patch_used"] is False
        assert guard["artifacts_published"] is False and guard["active_model_pointer_changed"] is False
        assert guard["base_sha256"] == protocol["inputs"]["base_sha256"]
        assert guard["checkpoint_sha256"] == protocol["inputs"]["checkpoint_sha256"]
        assert guard["control_arithmetic_profile"] == prep.ARITHMETIC
    assert (prepared["inputs"] / "base4324.safetensors").read_bytes() == prepared["base_raw"]
    assert (prepared["inputs"] / "original_checkpoint.json").read_bytes() == prepared["checkpoint_raw"]
    return {"passed": True, "records": records, "program_artifacts": 2,
            "source_complete_original_container_preserved": True, "original4324_words_preserved": True,
            "native_create_then_same_intent_reuse_verified": True,
            "serving_program_or_pointer_was_not_switched": True,
            "online_pointer_rollback_experiment_claimed": False,
            "restoration_scope": "Bound original decoder artifact verified; no active pointer was changed."}


def quality_summary(guard, prepared, comparisons, out):
    if not isinstance(guard, dict) or not isinstance(guard.get("quality"), dict):
        return {"present": False, "accepted": False, "complete": False}
    quality = guard["quality"]
    rows = quality.get("worlds", [])
    joint_checks, cohorts = [], []
    for ordinal, row in enumerate(rows):
        assert row["public_sha256"] == prepared["worlds"][ordinal]["expected_public_sha256"]
        assert row["closed_nonnegative_delta_proof"] is True
        assert row["changed_stop_or_continuation_actions"] == 0
        assert row["changed_network_words"] == row["native_additional_head_calls"] == 0
        if ordinal < len(comparisons) and comparisons[ordinal].get("comparison_completed"):
            report = comparisons[ordinal]
            counts = report["native_internal_counts"]
            assert row["states_checked"] == row["states_enumerated"] == report["native_rows"]
            assert row["actual_policy_endpoint_calls"] == row["policy_gate_eligible"] == counts["policy_gate_calls"]
            assert row["actual_verifier_endpoint_calls"] == counts["verifier_endpoint_calls"]
            assert row["shared_endpoint_reuse_count"] == 0
            assert row["changed_actions"] == counts["swapped"]
            exact = prep.loads((out / "comparisons" / report["root_exact_witness"]).read_bytes())
            independent = tuple(F(x) for x in exact["gross_delta"])
            native = (F(row["root_gross_gain"]["lo"]), F(row["root_gross_gain"]["hi"]))
            common = audit.intersect(independent, native)
            joint_checks.append({"world": ordinal, "intersection": audit.floats(common)})
    for label, lo, hi in (("IID", 0, 64), ("OOD", 64, 128), ("POOLED", 0, 128)):
        selected = rows[lo:hi]
        if not selected:
            continue
        band = interval_mean([(F(row["root_gross_gain"]["lo"]), F(row["root_gross_gain"]["hi"])) for row in selected])
        cohorts.append({"domain": label, "worlds_checked": len(selected), "complete": len(selected) == hi - lo,
                        "mean_gross_gain": audit.floats(band),
                        "native_exact_zero_root_intervals": sum(row["root_gross_gain"]["lo"] == row["root_gross_gain"]["hi"] == 0 for row in selected),
                        "all_checked_states_gross_noninferior": all(row["all_state_gross_noninferiority"] for row in selected)})
    complete = quality.get("complete_requested_cohort_evaluated") is True and len(rows) == 128
    if quality.get("accepted") is True:
        assert complete and quality["all_state_gross_noninferiority"] is True
        assert all(row["accepted"] is True and row["certified_negative_states"] == row["unresolved_states"] == 0 for row in rows)
    if complete:
        assert quality["declared_edit_cost"] == prepared["common_params"]["declared_edit_cost"]
        assert quality["minimum_net_gain"] == prepared["common_params"]["minimum_net_gain"]
    if complete:
        exact_mean = interval_mean([(F(row["root_gross_gain"]["lo"]), F(row["root_gross_gain"]["hi"])) for row in rows])
        native_mean = quality["uniform_cohort_mean_gross_gain"]
        assert F(native_mean["lo"]) <= exact_mean[0] <= exact_mean[1] <= F(native_mean["hi"])
        assert quality["inference_cost_independently_calibrated"] is False
        assert quality["all_state_net_noninferiority_claimed"] is False
    return {"present": True, "accepted": quality.get("accepted") is True, "verdict": quality.get("verdict"),
            "complete": complete, "worlds_checked": len(rows), "states_enumerated": quality.get("states_enumerated"),
            "all_state_gross_noninferiority": quality.get("all_state_gross_noninferiority") is True,
            "joint_root_intervals_checked": len(joint_checks), "joint_root_checks": joint_checks,
            "cohorts": cohorts, "mean_gross_gain": quality.get("uniform_cohort_mean_gross_gain"),
            "declared_edit_cost": quality.get("declared_edit_cost"), "minimum_net_gain": quality.get("minimum_net_gain"),
            "mean_net_at_declared_edit_cost_only": quality.get("uniform_cohort_mean_net_gain")}


def cost_frontier(comparisons, out, threshold):
    if len(comparisons) != 128 or not all(row.get("comparison_completed") for row in comparisons):
        return {"complete": False, "inference_cost_calibrated": False}
    witnesses = [prep.loads((out / "comparisons" / row["root_exact_witness"]).read_bytes()) for row in comparisons]
    cohorts = []
    for label, lo, hi in (("IID", 0, 64), ("OOD", 64, 128), ("POOLED", 0, 128)):
        selected = witnesses[lo:hi]
        means = {key: interval_mean([tuple(F(x) for x in row[key]) for row in selected])
                 for key in ("gross_delta", "restricted_oracle_gap", "decision_checks", "policy_endpoint_calls", "word_swaps")}
        cohorts.append({"domain": label, "worlds": hi-lo,
                        "mean_gross_gain": audit.floats(means["gross_delta"]),
                        "mean_restricted_oracle_gap": audit.floats(means["restricted_oracle_gap"]),
                        "mean_decision_checks": audit.floats(means["decision_checks"]),
                        "mean_policy_endpoint_calls": audit.floats(means["policy_endpoint_calls"]),
                        "mean_word_swaps": audit.floats(means["word_swaps"]),
                        "gross_lower_minus_threshold": audit.bound(means["gross_delta"][0] - F(threshold), False)})
    zero_roots = sum(tuple(F(x) for x in row["gross_delta"]) == (F(0), F(0)) for row in witnesses)
    return {"complete": True, "cohorts": cohorts, "zero_gross_root_intervals": zero_roots,
            "sufficient_uniform_frontier": "amortized_setup + k_check*E_checks_upper + k_gate*E_gate_upper + k_swap*E_swaps_upper < G_lower - tau; all costs nonnegative and expressed in the same task-utility units",
            "inference_cost_calibrated": False, "shared_body_logical_visits_cancel": True,
            "verifier_endpoint_work_is_offline_and_separately_counted": True,
            "all_state_net_NI_impossible_if_any_check_cost_positive_and_zero_gross_root": zero_roots > 0,
            "extra_head_calls": 0, "all_state_net_noninferiority_claimed": False,
            "restricted_family": "Only permutations of the original terminal score pair, fixed Q/STOP/network/law/tie order.",
            "restricted_family_all_state_gross_optimal_certified": all(row["all_eligible_terminal_bands_decisive"] for row in comparisons)}


def run(root):
    protocol = prep.loads((root / "PROTOCOL.json").read_bytes())
    assert shutil.disk_usage(root).free >= protocol["resources"]["minimum_free_bytes"]
    out = root / "execution_v1"
    out.mkdir(exist_ok=False)
    (out / "native").mkdir()
    (out / "comparisons").mkdir()
    attempts, comparisons = [], []
    prepared = first = reused = guard = final = None
    phase = "source_admission"
    source_capture = {}
    source_capture_complete = False
    source_changes = []
    process_cleanup_unresolved = False

    def source_drift():
        changes = []
        for name, expected in source_capture.items():
            for scope, path in (("live", root / name), ("captured", out / "source" / name)):
                try:
                    metadata = path.lstat()
                    if not stat.S_ISREG(metadata.st_mode) or path.is_symlink():
                        raise ValueError("source is not a regular nonsymlink path")
                    digest = prep.file_sha(path)
                    if metadata.st_size != expected["bytes"] or digest != expected["sha256"]:
                        changes.append({"name": name, "scope": scope, "actual_bytes": metadata.st_size,
                                        "actual_sha256": digest, "expected": expected})
                except BaseException as exception:
                    changes.append({"name": name, "scope": scope, "error": str(exception)})
        return changes

    def budget():
        if process_cleanup_unresolved:
            raise RuntimeError("owned native process group cleanup unresolved; no further requests")
        evidence_bytes = sum(path.stat().st_size for path in out.rglob("*") if path.is_file())
        inputs = root / "inputs"
        if inputs.exists():
            evidence_bytes += sum(path.stat().st_size for path in inputs.iterdir() if path.is_file())
        if evidence_bytes > protocol["resources"]["max_evidence_bytes"]:
            raise MemoryError("fixed total evidence byte budget")
        if total_cpu() > protocol["resources"]["self_and_children_cpu_seconds"] or time.monotonic()-WALL0 > protocol["resources"]["wall_seconds"]:
            raise TimeoutError("fixed total300-second science budget")

    def invoke(label, request):
        nonlocal process_cleanup_unresolved
        budget()
        assert len(attempts) < 131
        remaining = protocol["resources"]["wall_seconds"] - (time.monotonic() - WALL0)
        if remaining <= 5:
            raise TimeoutError("science deadline leaves no reserved cleanup window")
        timeout = min(protocol["resources"]["child_timeout_seconds"], remaining - 5)
        assert timeout > 0
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        wall_before = time.monotonic()
        stdout_path, stderr_path = out / "native" / (label + ".json"), out / "native" / (label + ".stderr")
        returncode, error, child = None, None, None
        cleanup = {"owned_new_session": True, "process_id": None, "killpg_requested": False,
                   "killpg_signal_delivered": False, "process_group_already_absent": False,
                   "leader_wait_completed": False, "owned_process_group_disappeared": None, "error": None}
        child_env = dict(os.environ)
        child_env.pop("LD_LIBRARY_PATH", None)
        child_env.pop("LD_PRELOAD", None)
        command = [str(prepared["binary"]), str(prepared["inputs"] / "RUNTIME_CONFIG.json"), str(request)]
        intent = {"label": label, "ordinal": len(attempts) + 1, "requested_calls": 1,
                  "request_sha256": prep.file_sha(request), "binary_sha256": protocol["binary_sha256"],
                  "source_seal_sha256": source_capture["SOURCE_SEAL.json"]["sha256"],
                  "remaining_wall_seconds_at_intent": remaining,
                  "remaining_cpu_seconds_at_intent": protocol["resources"]["self_and_children_cpu_seconds"] - total_cpu(),
                  "timeout_seconds": timeout, "command": command, "completion_claimed": False,
                  "start_new_session": True, "repeated_attempt": False}
        prep.write_json(out / "native" / (label + ".REQUESTED.json"), intent)
        try:
            with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
                child = subprocess.Popen(command, stdout=stdout, stderr=stderr, env=child_env,
                                         start_new_session=True)
                cleanup["process_id"] = child.pid
                returncode = child.wait(timeout=timeout)
                cleanup["leader_wait_completed"] = True
                if returncode != 0:
                    raise ChildProcessError(f"native process exit {returncode}")
        except BaseException as exception:
            error = {"kind": type(exception).__name__, "message": str(exception)}
            if child is not None:
                cleanup["killpg_requested"] = True
                cleanup_deadline = min(time.monotonic() + 5, WALL0 + protocol["resources"]["wall_seconds"])
                cleanup["owned_process_group_disappeared"] = False
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                    cleanup["killpg_signal_delivered"] = True
                except ProcessLookupError:
                    cleanup["process_group_already_absent"] = True
                except BaseException as cleanup_exception:
                    cleanup["error"] = {"kind": type(cleanup_exception).__name__,
                                        "message": str(cleanup_exception)}
                try:
                    returncode = child.wait(timeout=max(0, cleanup_deadline - time.monotonic()))
                    cleanup["leader_wait_completed"] = True
                except BaseException as wait_exception:
                    cleanup["error"] = {"kind": type(wait_exception).__name__,
                                        "message": str(wait_exception)}
                while True:
                    try:
                        os.killpg(child.pid, 0)
                    except ProcessLookupError:
                        cleanup["owned_process_group_disappeared"] = True
                        break
                    except BaseException as group_exception:
                        cleanup["error"] = {"kind": type(group_exception).__name__,
                                            "message": str(group_exception)}
                        break
                    remaining_cleanup = cleanup_deadline - time.monotonic()
                    if remaining_cleanup <= 0:
                        break
                    time.sleep(min(0.01, remaining_cleanup))
                process_cleanup_unresolved = (
                    not cleanup["leader_wait_completed"]
                    or not cleanup["owned_process_group_disappeared"]
                    or cleanup["error"] is not None)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt = {"label": label, "requested_calls": 1, "returncode": returncode, "error": error,
                   "request_sha256": intent["request_sha256"], "binary_sha256": protocol["binary_sha256"],
                   "source_seal_sha256": intent["source_seal_sha256"],
                   "requested_intent_persisted_before_launch": True,
                   "process_cleanup": cleanup, "process_cleanup_unresolved": process_cleanup_unresolved,
                   "cpu_seconds": after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
                   "wall_seconds": time.monotonic()-wall_before, "timeout_seconds": timeout,
                   "stdout_bytes": stdout_path.stat().st_size if stdout_path.exists() else 0,
                   "stdout_sha256": prep.file_sha(stdout_path) if stdout_path.exists() else None,
                   "stderr_bytes": stderr_path.stat().st_size if stderr_path.exists() else 0,
                   "stderr_sha256": prep.file_sha(stderr_path) if stderr_path.exists() else None,
                   "repeated_attempt": False}
        attempts.append(receipt)
        prep.write_json(out / "native" / (label + ".RECEIPT.json"), receipt)
        if returncode != 0 or error is not None:
            return None
        assert stdout_path.stat().st_size <= protocol["resources"]["max_audit_output_bytes_each"]
        try:
            return prep.loads(stdout_path.read_bytes())
        except BaseException:
            prep.write_json(out / "native" / (label + ".PARSE_ERROR.json"), {"error": traceback.format_exc()})
            return None

    try:
        assert np.__version__ == "2.3.5" and ctypes.CDLL(None).fegetround() == 0
        assert all(os.environ.get(name) == "1" for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"))
        seal_raw = (root / "SOURCE_SEAL.json").read_bytes()
        seal = prep.loads(seal_raw)
        captured = out / "source"
        captured.mkdir(mode=0o700)
        prep.write_bytes(captured / "SOURCE_SEAL.json", seal_raw)
        source_capture["SOURCE_SEAL.json"] = {"bytes": len(seal_raw), "sha256": prep.sha(seal_raw)}
        for name, item in seal["files"].items():
            relative = Path(name)
            assert not relative.is_absolute() and ".." not in relative.parts and name != "SOURCE_SEAL.json"
            raw = prep.pin(root / relative, item["sha256"], item["bytes"])
            (captured / relative).parent.mkdir(parents=True, exist_ok=True)
            prep.write_bytes(captured / relative, raw)
            source_capture[name] = {"bytes": len(raw), "sha256": prep.sha(raw)}
        assert {"driver.py", "preparation.py", "audit.py", "PROTOCOL.json"} <= set(source_capture)
        source_capture_complete = True
        prep.write_json(out / "SOURCE_CAPTURE_MANIFEST.json", source_capture)
        prep.write_json(out / "EXECUTION_INTENT.json", {
            "source_commit": seal["git_commit"], "runtime_source_commit": protocol["runtime_source_commit"],
            "binary_sha256": protocol["binary_sha256"], "maximum_requests": 131,
            "sequence": "2 create/reuse,128 audit,1 pooled normalized guard",
            "raw_law_runs": 0, "old_native08_expected_words_immutable": True,
            "word_mismatch_does_not_skip_remaining_audits_or_guard": True,
            "new_worlds": 0, "fresh512_accessed": False, "final1024_accessed": False})
        phase = "authenticated_existing_input_construction"
        prep_cpu, prep_wall = total_cpu(), time.monotonic()
        prepared = prep.prepare(root, out, protocol)
        prep.write_json(out / "PREPARATION_RECEIPT.json", {
            "cpu_seconds": total_cpu()-prep_cpu, "wall_seconds": time.monotonic()-prep_wall,
            "native_handler_calls": 0, "model_forward_calls": 0})
        phase = "native_program_create_then_reuse"
        request = prepared["inputs"] / "PROGRAM_CREATE.request.json"
        first = invoke("PROGRAM_CREATE", request)
        assert first is not None
        prepared["candidate_program_id"] = first["candidate_program_artifact_id"]
        prepared["baseline_program_id"] = first["baseline_program_artifact_id"]
        reused = invoke("PROGRAM_REUSE", request)
        assert reused is not None
        initial_artifacts = artifact_audit(prepared, first, reused, protocol)
        prep.write_json(out / "INITIAL_ARTIFACT_AUDIT.json", initial_artifacts)
        manifest = prep.bind_program_requests(prepared, prepared["candidate_program_id"])
        prep.write_json(out / "INPUT_MANIFEST.private.json", manifest)
        phase = "all128_current_native_audit"
        for ordinal in range(128):
            budget()
            request = prepared["inputs"] / f"world_{ordinal:03}.request.json"
            try:
                native = invoke(f"world_{ordinal:03}", request)
                if native is None:
                    report = {"world": ordinal, "comparison_completed": False, "native_result_available": False}
                else:
                    report = audit.run_world(out / "comparisons", prepared, protocol, ordinal, native, budget)
                    report["comparison_completed"] = True
            except BaseException:
                report = {"world": ordinal, "comparison_completed": False, "error": traceback.format_exc()}
                prep.write_json(out / "comparisons" / f"world_{ordinal:03}.ERROR.json", report)
            comparisons.append(report)
            if ordinal % 16 == 15:
                print(json.dumps({"phase": phase, "worlds_attempted": ordinal+1,
                                  "cpu_seconds": total_cpu(), "wall_seconds": time.monotonic()-WALL0}), flush=True)
        phase = "single_pooled_normalized_guard"
        guard = invoke("GUARD", prepared["inputs"] / "GUARD.request.json")
        phase = "independent_artifact_value_and_cost_audit"
        artifacts = artifact_audit(prepared, first, reused, protocol, guard)
        prep.write_json(out / "FINAL_ARTIFACT_AUDIT.json", artifacts)
        quality = quality_summary(guard, prepared, comparisons, out)
        frontier = cost_frontier(comparisons, out, protocol["minimum_net_gain"])
        prep.write_json(out / "NDU_CONDITIONAL_FRONTIER.json", frontier)
        input_changes = [name for name, pin in prepared["manifest"].items()
                         if prep.file_sha(prepared["inputs"] / name) != pin["sha256"]]
        runtime_changes = [item["path"] for item in prepared["runtime"]["libraries"]
                           if prep.file_sha(item["path"]) != item["sha256"]]
        if prep.file_sha(prepared["binary"]) != protocol["binary_sha256"]:
            runtime_changes.append(str(prepared["binary"]))
        source_changes = source_drift()
        complete = len(comparisons) == 128 and all(row.get("comparison_completed") for row in comparisons)
        coverage = complete and all(row["state_coverage_complete"] and row["native08_legal_parity"] for row in comparisons)
        words = coverage and all(row["strict_native08_word_parity"] for row in comparisons)
        actions = coverage and all(row["native08_baseline_action_parity"] for row in comparisons)
        semantic = complete and all(row["native_semantic_checks_passed"] and row["normalized_all_state_gross_noninferiority_independently_verified"] for row in comparisons)
        totals, counts = {}, {}
        for row in comparisons:
            if not row.get("comparison_completed"):
                continue
            for name, value in row["native_internal_counts"].items():
                counts[name] = counts.get(name, 0) + value
            for name, value in row["word_statistics"].items():
                target = totals.setdefault(name, audit.statistic())
                for key in ("words_compared", "word_mismatches", "numeric_mismatches", "signed_zero_mismatches", "rows_with_word_mismatch"):
                    target[key] += value[key]
                for key in ("maximum_absolute_difference", "maximum_ULP_distance"):
                    target[key] = max(target[key], value[key])
                target["examples"] = (target["examples"] + value["examples"])[:8]
        states = sum(row.get("native_rows", 0) for row in comparisons)
        qualified = (coverage and semantic and states == 59256 and len(attempts) == 131
                     and quality["accepted"] and quality["complete"] and quality["joint_root_intervals_checked"] == 128
                     and quality["states_enumerated"] == states and artifacts["passed"]
                     and not input_changes and not runtime_changes and source_capture_complete
                     and not source_changes and not process_cleanup_unresolved and guard.get("accepted") is True)
        budget()
        status = ("TERMINAL_PERMUTATION_NATIVE_QUALIFIED_WITH_NATIVE08_WORD_PARITY" if qualified and words and actions
                  else "TERMINAL_PERMUTATION_NATIVE_QUALIFIED_WITH_HISTORICAL_DIFFERENCES" if qualified
                  else "TERMINAL_PERMUTATION_NATIVE_REJECTED_OR_INCOMPLETE")
        final = {"status": status, "actual_requests": len(attempts), "native_creator_requests": 2,
                 "native_audit_requests": 128, "native_guard_requests": 1,
                 "state_coverage_complete": coverage, "matched_states": sum(row.get("matched_states", 0) for row in comparisons),
                 "expected_states": 59256, "native_states": states, "all128_comparisons_complete": complete,
                 "strict_native08_word_parity": words, "native08_baseline_action_parity": actions,
                 "native_semantic_and_independent_Delta_checks_passed": semantic,
                 "current_native_normalized_quality_and_artifacts_qualified": qualified,
                 "old_expected_words_replaced": False, "word_statistics": totals,
                 "native_internal_counts": counts, "quality": quality, "artifact_audit": artifacts,
                 "conditional_NDU_frontier": frontier, "input_changes": input_changes, "runtime_changes": runtime_changes,
                 "source_changes": source_changes, "source_capture_complete": source_capture_complete,
                 "changed_network_words": 0, "structural_decoder_edit": True, "ordinary_weight_patch_claimed": False,
                 "production_adoption": False, "serving_pointer_rollback_experiment_claimed": False,
                 "limitations": protocol["limitations"]}
    except BaseException:
        final = {"status": "FAILED_OR_INCOMPLETE_PREFIX_PRESERVED", "phase": phase,
                 "error": traceback.format_exc(), "actual_requests": len(attempts),
                 "current_native_normalized_quality_and_artifacts_qualified": False, "production_adoption": False}
    finally:
        final_source_changes = source_drift()
        final["source_capture_complete"] = source_capture_complete
        final["source_changes"] = final_source_changes
        final["source_seal_sha256"] = source_capture.get("SOURCE_SEAL.json", {}).get("sha256")
        final["process_cleanup_unresolved"] = process_cleanup_unresolved
        if not source_capture_complete or final_source_changes or process_cleanup_unresolved:
            final["current_native_normalized_quality_and_artifacts_qualified"] = False
            if final["status"].startswith("TERMINAL_PERMUTATION_NATIVE_QUALIFIED"):
                final["status"] = "SOURCE_IDENTITY_CHANGED_OR_PROCESS_CLEANUP_UNRESOLVED"
        prep.write_json(out / "SOURCE_FINAL_CHECK.json", {
            "complete": source_capture_complete, "captured_files": len(source_capture),
            "changes": final_source_changes})
        prep.write_json(out / "ATTEMPTS.json", attempts)
        prep.write_json(out / "WORLD_COMPARISONS.private.json", comparisons)
        final.update({"phase": phase, "new_worlds": 0, "raw_law_runs": 0,
                      "fresh512_accessed": False, "final1024_accessed": False, "gradient_or_fit_calls": 0,
                      "cpu_seconds": total_cpu(), "wall_seconds": time.monotonic()-WALL0,
                      "native_child_cpu_seconds": sum(row["cpu_seconds"] for row in attempts),
                      "imports_cpu_seconds": IMPORT_CPU, "imports_wall_seconds": IMPORT_WALL,
                      "timing_scope": "Before stdlib/module imports except time; interpreter startup and final result/manifest serialization excluded.",
                      "partial_native_forward_work_not_assumed_zero_on_failure": True,
                      "failed_or_missing_requests_are_not_retried": True})
        prep.write_json(out / "RESULT.json", final)
        manifest = {str(path.relative_to(out)): {"bytes": path.stat().st_size, "sha256": prep.file_sha(path)}
                    for path in sorted(out.rglob("*")) if path.is_file()}
        prep.write_json(out / "MANIFEST.json", manifest)
        print(json.dumps({"status": final["status"], "phase": phase, "actual_requests": len(attempts),
                          "cpu_seconds": final["cpu_seconds"], "wall_seconds": final["wall_seconds"]}), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
