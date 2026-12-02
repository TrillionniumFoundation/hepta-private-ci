"""One full native old128 qualification, with one canonical artifact roundtrip."""
from fractions import Fraction as F
from pathlib import Path
import ctypes
import hashlib
import json
import os
import resource
import stat
import subprocess
import sys
import time
import traceback
import zipfile

_USAGE0 = resource.getrusage(resource.RUSAGE_CHILDREN)
CPU0 = time.process_time() + _USAGE0.ru_utime + _USAGE0.ru_stime
WALL0 = time.monotonic()

import numpy as np
import audit
import preparation as prep

IMPORT_CPU = time.process_time() + resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime + resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime - CPU0
IMPORT_WALL = time.monotonic() - WALL0


def total_cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time() + usage.ru_utime + usage.ru_stime - CPU0


def bound(value, upper):
    x = float(value)
    if (F(x) < value) if upper else (F(x) > value):
        x = np.nextafter(x, np.inf if upper else -np.inf).item()
    return x


def quality_summary(result, prepared):
    if not isinstance(result, dict) or not isinstance(result.get("quality"), dict):
        return {"present": False, "accepted": False, "complete_requested_cohort_evaluated": False}
    quality = result["quality"]
    rows = quality.get("worlds", [])
    cohorts = []
    for label, lo, hi in (("IID", 0, 64), ("OOD", 64, 128), ("POOLED", 0, 128)):
        selected = rows[lo:min(hi, len(rows))]
        for ordinal, row in enumerate(selected, start=lo):
            assert row["public_sha256"] == prepared["params"]["worlds"][ordinal]["expected_public_sha256"]
        if selected:
            lower = sum((F(row["root_gross_gain"]["lo"]) for row in selected), F(0)) / len(selected)
            upper = sum((F(row["root_gross_gain"]["hi"]) for row in selected), F(0)) / len(selected)
            cohorts.append({"domain": label, "checked_worlds": len(selected), "requested_worlds": hi - lo,
                            "complete_domain": len(selected) == hi - lo,
                            "mean_gain_lower": bound(lower, False), "mean_gain_upper": bound(upper, True),
                            "root_gain_exact_zero_worlds": sum(row["root_gross_gain"]["lo"] == row["root_gross_gain"]["hi"] == 0 for row in selected),
                            "all_checked_states_gross_noninferior": all(row["all_state_gross_noninferiority"] for row in selected)})
    return {"present": True, "accepted": quality.get("accepted") is True, "verdict": quality.get("verdict"),
            "complete_requested_cohort_evaluated": quality.get("complete_requested_cohort_evaluated") is True,
            "worlds_checked": quality.get("worlds_checked"), "states_enumerated": quality.get("states_enumerated"),
            "all_state_gross_noninferiority": quality.get("all_state_gross_noninferiority") is True,
            "certified_negative_states": sum(row["certified_negative_states"] for row in rows),
            "unresolved_states": sum(row["unresolved_states"] for row in rows),
            "changed_actions": sum(row["changed_actions"] for row in rows),
            "changed_continuation_structure_actions": sum(row["changed_stop_or_continuation_actions"] for row in rows),
            "cohorts": cohorts, "native_uniform_mean_gross_gain": quality.get("uniform_cohort_mean_gross_gain"),
            "native_uniform_mean_net_gain": quality.get("uniform_cohort_mean_net_gain"),
            "declared_edit_cost": quality.get("declared_edit_cost"), "minimum_net_gain": quality.get("minimum_net_gain")}


def artifact_audit(prepared, guard):
    expected = {"candidate": prepared["candidate_raw"], "inverse": prepared["neutral_raw"]}
    matched = {name: [] for name in expected}
    inventory = []
    state_dir = prepared["state_dir"]
    if state_dir.exists():
        for path in sorted(state_dir.rglob("*")):
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode):
                continue
            if info.st_size != len(prepared["neutral_raw"]):
                continue
            raw = path.read_bytes()
            digest = prep.sha(raw)
            inventory.append({"path": str(path), "bytes": len(raw), "sha256": digest})
            for name, want in expected.items():
                if raw == want:
                    matched[name].append(str(path))
    base_preserved = prep.sha((prepared["inputs"] / "base4324.safetensors").read_bytes()) == prep.sha(prepared["base_raw"])
    neutral_preserved = prep.sha((prepared["inputs"] / "neutral4373.safetensors").read_bytes()) == prep.sha(prepared["neutral_raw"])
    native_restored = isinstance(guard, dict) and guard.get("restored_neutral_bytes") is True
    native_base = isinstance(guard, dict) and guard.get("original_base_preserved") is True
    tail_count = guard.get("derived_patch", {}).get("changed_words") if isinstance(guard, dict) else None
    return {"independent_complete_candidate_bytes_matched": len(matched["candidate"]) == 1,
            "independent_complete_inverse_neutral_bytes_matched": len(matched["inverse"]) == 1,
            "matching_paths": matched, "size_matched_file_inventory": inventory,
            "source_base4324_preserved": base_preserved, "source_neutral4373_preserved": neutral_preserved,
            "native_restored_neutral_bytes": native_restored, "native_original_base_preserved": native_base,
            "actual_changed_tail_words": tail_count, "expected_changed_tail_words": prepared["expected_changed_words"],
            "tail_word_count_matches": tail_count == prepared["expected_changed_words"],
            "inverse_target": "Complete neutral4373 container; original4324 separately preserved",
            "native_neutral_file_creation_claimed": False, "crash_compensation_claimed": False}


def run(root):
    protocol = json.loads((root / "PROTOCOL.json").read_text())
    out = root / "execution_v1"
    out.mkdir(exist_ok=False)
    (out / "native").mkdir()
    (out / "comparisons").mkdir()
    attempts, comparisons = [], []
    prepared, raw_result, guard_result, final = None, None, None, None
    phase = "source_admission"

    def budget():
        if total_cpu() > 600 or time.monotonic() - WALL0 > 1200:
            raise TimeoutError("frozen whole native qualification budget")

    def invoke(label, request):
        budget()
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        wall_before = time.monotonic()
        stdout_path = out / "native" / (label + ".json")
        stderr_path = out / "native" / (label + ".stderr")
        returncode, error = None, None
        child_env = dict(os.environ)
        child_env.pop("LD_LIBRARY_PATH", None)
        child_env.pop("LD_PRELOAD", None)
        command = [str(prepared["binary"]), str(prepared["inputs"] / "RUNTIME_CONFIG.json"), str(request)]
        try:
            with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
                completed = subprocess.run(command, stdout=stdout, stderr=stderr, env=child_env, timeout=180)
                returncode = completed.returncode
        except BaseException as exception:
            error = {"kind": type(exception).__name__, "message": str(exception)}
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt = {"label": label, "requested_calls": 1, "returncode": returncode, "error": error,
                   "request_sha256": prep.sha(request.read_bytes()),
                   "binary_sha256": protocol["binary_sha256"],
                   "cpu_seconds": after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime,
                   "wall_seconds": time.monotonic() - wall_before,
                   "stdout_bytes": stdout_path.stat().st_size if stdout_path.exists() else 0,
                   "stdout_sha256": prep.sha(stdout_path.read_bytes()) if stdout_path.exists() else None,
                   "stderr_bytes": stderr_path.stat().st_size if stderr_path.exists() else 0,
                   "stderr_sha256": prep.sha(stderr_path.read_bytes()) if stderr_path.exists() else None,
                   "repeated_attempt": False}
        attempts.append(receipt)
        prep.write_json(out / "native" / (label + ".RECEIPT.json"), receipt)
        if returncode != 0:
            return None
        assert stdout_path.stat().st_size <= 64 * 1024 * 1024
        try:
            return json.loads(stdout_path.read_bytes())
        except BaseException:
            prep.write_json(out / "native" / (label + ".PARSE_ERROR.json"),
                            {"error": traceback.format_exc(), "native_stdout_preserved": True})
            return None

    try:
        assert np.__version__ == "2.3.5" and ctypes.CDLL(None).fegetround() == 0
        assert all(os.environ.get(k) == "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"))
        seal = json.loads((root / "SOURCE_SEAL.json").read_text())
        for name, item in seal["files"].items():
            prep.pin(root / name, item["sha256"])
        prep.write_json(out / "EXECUTION_INTENT.json", {"source_commit": seal["commit"],
                        "runtime_source_commit": protocol["runtime_source_commit"],
                        "binary_sha256": protocol["binary_sha256"],
                        "maximum_requests": 130, "maximum_actual_roundtrips": 1,
                        "old_word_mismatch_does_not_skip_declared_native_gates": True,
                        "new_worlds": 0, "fresh512_accessed": False})
        phase = "authenticated_input_construction"
        before_cpu, before_wall = time.process_time(), time.monotonic()
        prepared = prep.prepare(root, out, protocol)
        prep.write_json(out / "PREPARATION_RECEIPT.json", {"cpu_seconds": time.process_time() - before_cpu,
                        "wall_seconds": time.monotonic() - before_wall,
                        "model_forward_calls": 0, "native_handler_calls": 0})
        phase = "all128_native_word_audit"
        with zipfile.ZipFile(prepared["archive_path"]) as archive, zipfile.ZipFile(prepared["packet_path"]) as packet:
            for ordinal in range(128):
                request = prepared["inputs"] / f"world_{ordinal:03}.request.json"
                try:
                    native = invoke(f"world_{ordinal:03}", request)
                    if native is None:
                        report = {"world": ordinal, "comparison_completed": False, "native_result_available": False}
                    else:
                        report = audit.run_world(root, out / "comparisons", prepared, archive, packet, ordinal, native)
                        report["comparison_completed"] = True
                except BaseException:
                    report = {"world": ordinal, "comparison_completed": False, "error": traceback.format_exc()}
                    prep.write_json(out / "comparisons" / f"world_{ordinal:03}.ERROR.json", report)
                comparisons.append(report)
                if ordinal % 16 == 15:
                    print(json.dumps({"phase": phase, "worlds_attempted": ordinal + 1}), flush=True)
        phase = "independent_current_native_raw_plan"
        raw_result = invoke("RAW_PLAN", prepared["inputs"] / "RAW_PLAN.request.json")
        phase = "single_current_native_normalized_roundtrip"
        guard_result = invoke("ROUNDTRIP", prepared["inputs"] / "ROUNDTRIP.request.json")
        phase = "independent_artifact_and_result_audit"
        artifacts = artifact_audit(prepared, guard_result)
        prep.write_json(out / "ARTIFACT_INDEPENDENT_AUDIT.json", artifacts)
        input_changes = []
        for name, item in prepared["manifest"].items():
            if prep.sha((prepared["inputs"] / name).read_bytes()) != item["sha256"]:
                input_changes.append(name)
        runtime_changes = []
        for item in prepared["runtime"]["libraries"]:
            if prep.sha(Path(item["path"]).read_bytes()) != item["sha256"]:
                runtime_changes.append(item["path"])
        with prepared["binary"].open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != protocol["binary_sha256"]:
                runtime_changes.append(str(prepared["binary"]))
        raw_quality, normalized_quality = quality_summary(raw_result, prepared), quality_summary(guard_result, prepared)
        complete = len(comparisons) == 128 and all(row.get("comparison_completed") for row in comparisons)
        coverage = complete and all(row["state_coverage_complete"] for row in comparisons)
        words = coverage and all(row["strict_archive_word_parity"] for row in comparisons)
        actions = coverage and all(row["archive_action_parity"] for row in comparisons)
        totals = {}
        internal = {}
        for row in comparisons:
            if not row.get("comparison_completed"):
                continue
            for name, value in row["native_internal_checks"].items():
                internal[name] = internal.get(name, 0) + value
            for name, statistic in row["word_statistics"].items():
                target = totals.setdefault(name, audit.statistic())
                for key in ("words_compared", "word_mismatches", "numeric_mismatches", "signed_zero_mismatches", "rows_with_word_mismatch"):
                    target[key] += statistic[key]
                for key in ("maximum_absolute_difference", "maximum_ULP_distance"):
                    target[key] = max(target[key], statistic[key])
                target["examples"] = (target["examples"] + statistic["examples"])[:8]
        native_consistency = complete and all(internal.get(key, -1) == 0 for key in (
            "native_argmax_mismatches", "composition_word_mismatches", "terminal_from_belief_word_mismatches"))
        inverse = all(artifacts[key] for key in (
            "independent_complete_candidate_bytes_matched", "independent_complete_inverse_neutral_bytes_matched",
            "source_base4324_preserved", "source_neutral4373_preserved", "native_restored_neutral_bytes",
            "native_original_base_preserved", "tail_word_count_matches"))
        native_states = sum(row.get("native_rows", 0) for row in comparisons)
        native_count_consistency = (complete and raw_quality.get("states_enumerated") == native_states
                                    and normalized_quality.get("states_enumerated") == native_states)
        native_qualified = (native_consistency and native_count_consistency and inverse and not input_changes and not runtime_changes
                            and raw_quality["accepted"] and normalized_quality["accepted"]
                            and raw_quality["complete_requested_cohort_evaluated"]
                            and normalized_quality["complete_requested_cohort_evaluated"]
                            and isinstance(guard_result, dict) and guard_result.get("accepted") is True)
        if native_qualified and words:
            status = "NATIVE_VALUE_AND_ROUNDTRIP_QUALIFIED_WITH_ARCHIVE_WORD_PARITY"
        elif native_qualified:
            status = "NATIVE_VALUE_AND_ROUNDTRIP_QUALIFIED_WITH_CROSS_PROGRAM_WORD_OR_STATE_DIFFERENCES"
        else:
            status = "NATIVE_QUALIFICATION_REJECTED_OR_INCOMPLETE"
        terminal_timing = complete and internal.get("native_continuation_action_changes") == 0
        zero_roots = sum(group["root_gain_exact_zero_worlds"] for group in normalized_quality.get("cohorts", []) if group["domain"] == "POOLED")
        final = {"status": status, "actual_requests": len(attempts), "all128_audit_comparisons_complete": complete,
                 "state_coverage_complete": coverage, "matched_states": sum(row.get("matched_states", 0) for row in comparisons),
                 "expected_states": 59256, "native_audit_states": native_states,
                 "native_audit_and_value_state_counts_match": native_count_consistency,
                 "strict_old_archive_word_parity": words,
                 "old_archive_action_parity": actions, "native_internal_consistency": native_consistency,
                 "current_native_declared_law_and_roundtrip_qualified": native_qualified,
                 "word_statistics": totals, "native_internal_counts": internal,
                 "raw_native_quality": raw_quality, "normalized_native_quality": normalized_quality,
                 "artifact_audit": artifacts, "input_changes": input_changes, "runtime_changes": runtime_changes,
                 "archive_expected_words_replaced": False,
                 "normalized_cost": {"actual_body_and_tail_indicator_per_decision": 1,
                     "absorbing_post_action_states_charged": False, "expected_tail_calls_range_per_state": [1, 7],
                     "expected_calls_point_estimate_computed": False,
                     "native_continuation_structure_preserved": terminal_timing,
                     "common_body_expected_visits_cancel_if_structure_preserved": terminal_timing,
                     "certified_zero_gross_roots": zero_roots,
                     "all_state_net_noninferiority_impossible_for_any_positive_tail_cost_when_body_visits_cancel": terminal_timing and zero_roots > 0,
                     "declared_edit_cost": protocol["declared_edit_cost"], "tail_cost_utility_rate_independently_measured": False},
                 "limitations": protocol["limitations"], "production_adoption": False}
    except BaseException:
        final = {"status": "FAILED_OR_INCOMPLETE_PREFIX_PRESERVED", "phase": phase,
                 "error": traceback.format_exc(), "actual_requests": len(attempts),
                 "all128_audit_comparisons_complete": False, "current_native_declared_law_and_roundtrip_qualified": False,
                 "production_adoption": False}
        if prepared is not None:
            final["partial_artifact_audit"] = artifact_audit(prepared, guard_result)
    finally:
        prep.write_json(out / "ATTEMPTS.json", attempts)
        prep.write_json(out / "WORLD_COMPARISONS.private.json", comparisons)
        final.update({"phase": phase, "new_worlds": 0, "fresh512_accessed": False, "gradient_or_fit_calls": 0,
                      "cpu_seconds": total_cpu(), "wall_seconds": time.monotonic() - WALL0,
                      "native_child_cpu_seconds": sum(row["cpu_seconds"] for row in attempts),
                      "numpy_import_cpu_seconds": IMPORT_CPU, "numpy_import_wall_seconds": IMPORT_WALL,
                      "timing_scope": "From before NumPy and qualification-module imports; interpreter startup and preceding stdlib imports excluded.",
                      "partial_native_forward_work_not_assumed_zero_on_failure": True})
        prep.write_json(out / "RESULT.json", final)
        manifest = {str(path.relative_to(out)): {"bytes": path.stat().st_size, "sha256": prep.sha(path.read_bytes())}
                    for path in sorted(out.rglob("*")) if path.is_file()}
        prep.write_json(out / "MANIFEST.json", manifest)
        print(json.dumps({"status": final["status"], "phase": phase, "actual_requests": len(attempts),
                          "cpu_seconds": final["cpu_seconds"], "wall_seconds": final["wall_seconds"]}), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
