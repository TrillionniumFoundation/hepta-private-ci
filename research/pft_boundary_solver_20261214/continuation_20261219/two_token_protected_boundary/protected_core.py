"""One protected proposal, one installation, actual greedy and full-vocabulary gates."""
import time
import traceback

import numpy as np

from boundary_math import panel_metrics, require, token_margin
from protected_math import construct, assess_protection


def run_protected_boundary(identity, row_identity, observer, guard, prompt, protection,
                 protection_labels, protocol, writer):
    wall, cpu = time.perf_counter(), time.process_time()
    target = [protocol["target"]["first_token"], protocol["target"]["eos_id"]]
    x = np.asarray(prompt, dtype=np.int64)
    panel = np.asarray(protection, dtype=np.int64)
    labels = np.asarray(protection_labels, dtype=np.int64)
    require(x.shape == (1, protocol["prompt"]["expected_length"]) and
            panel.shape == (len(protocol["protection"]["rows"]), x.shape[1]) and
            labels.shape == (len(panel),), "fixed prompt and protection shapes required")
    classes = np.sort(np.asarray(target, dtype=np.int64))
    require(np.array_equal(np.asarray(row_identity.classes), classes), "registered writable row order differs")
    result = {"schema": "pft.two-token-protected-boundary.core-result.v1", "complete": False,
        "protocol_completed": False, "target_boundary_solved": False,
        "protected_top1_preserved": None, "parent_restored": False,
        "protected_logit_drift_passed": None, "protected_nll_consistency_passed": None,
        "protected_boundary_solved": None, "joint_boundary_solved": False,
        "construction_accepted": False, "status": "started", "target_tokens": target,
        "generated_tokens": [], "stopped_on_newly_emitted_eos": False,
        "parent_parameter_buffer_sha256": identity.parent_sha,
        "counts": {"candidate_installations_started": 0, "candidate_installations_completed": 0,
                   "new_reverse_autograd_calls": 0, "new_jvp_calls": 0,
                   "original_full_parameter_J_loaded": False, "new_unprotected_comparison_solves": 0},
        "artifacts": {}, "phase_cost": {}, "automatic_retry": False,
        "raw_full_parameter_or_head_arrays_saved": False,
        "old_logprob_tolerance_changed": False, "old_logprob_success_inferred": False}
    phase = "initial_parent_identity"
    try:
        t, c = time.perf_counter(), time.process_time()
        require(identity.check_parent() is True, "initial full parent state mismatch")
        result["initial_parent_state_verified"] = True
        result["phase_cost"][phase] = {"wall_seconds": time.perf_counter() - t,
                                        "cpu_seconds": time.process_time() - c}
        phase = "parent_prefix_1"
        first = observer.observe(x, phase)
        result["artifacts"][phase] = writer.arrays("PARENT_PREFIX_1.npz", first)
        phase = "parent_prefix_2"
        second_context = np.concatenate([x, np.asarray([[target[0]]], dtype=np.int64)], axis=1)
        second = observer.observe(second_context, phase)
        result["artifacts"][phase] = writer.arrays("PARENT_PREFIX_2.npz", second)
        require(identity.check_parent() is True, "parent prefix forward changed state")
        phase = "parent_protection"
        before = observer.observe(panel, phase)
        result["artifacts"][phase] = writer.arrays("PARENT_PROTECTION.npz", before)
        result["parent_protection_metrics"] = panel_metrics(before["logits"], labels, target[1])
        require(identity.check_parent() is True, "parent protection forward changed state")
        phase = "construction_F64_readout_gram_directsolve"
        t, c = time.perf_counter(), time.process_time()
        hidden = np.concatenate([first["hidden"], second["hidden"]], axis=0)
        construction, arrays = construct(hidden, before["hidden"], identity.saved["parameter"]["embed_out.weight"],
                                         target, protocol["construction"])
        canonical = np.concatenate([first["logits"], second["logits"]], axis=0)
        baseline_difference = arrays["reference_logits_F64"] - canonical.astype(np.float64)
        construction["canonical_F32_vs_reference_F64"] = {
            "maximum_absolute_difference": float(np.max(np.abs(baseline_difference))),
            "frobenius_difference": float(np.linalg.norm(baseline_difference)),
            "exact_real_readout_or_rounding_certificate": False}
        result["phase_cost"][phase] = {"wall_seconds": time.perf_counter() - t,
                                        "cpu_seconds": time.process_time() - c}
        result["construction"] = construction
        result["construction_accepted"] = construction["accepted"]
        result["artifacts"]["construction"] = writer.arrays("CONSTRUCTION.npz", arrays)
        writer.json("CONSTRUCTION.json", construction)
        if not construction["accepted"]:
            result.update(status="construction_rejected", protocol_completed=True)
        else:
            phase = "candidate_installation"
            proposal = arrays["proposal_delta"]
            parent_rows = identity.saved["parameter"]["embed_out.weight"][classes]
            expected_rows = (parent_rows.astype(np.float64) + proposal.T).astype(np.float32)
            require(np.isfinite(expected_rows).all(), "registered F32 head installation would overflow")
            result["counts"]["candidate_installations_started"] += 1
            with row_identity.install(proposal) as (effective, row_record):
                result["counts"]["candidate_installations_completed"] += 1
                require(effective.shape == proposal.shape and effective.dtype == np.dtype("float64") and
                        effective.tobytes() == (expected_rows.astype(np.float64) - parent_rows.astype(np.float64)).T.copy().tobytes(),
                        "actual installed delta disagrees with registered RN64/RN32 words")
                installed_check = guard.check(classes, expected_rows, "after_install")
                rounding = effective - proposal
                effective_residual = arrays["A"] @ effective - arrays["B"]
                result["installation"] = {"row_identity": row_record,
                    "installed_parameter_buffer_sha256": installed_check["full_parameter_buffer_sha256"],
                    "changed_word_count": int(np.count_nonzero(expected_rows.view(np.uint32) != parent_rows.view(np.uint32))),
                    "proposal_frobenius": float(np.linalg.norm(proposal)),
                    "effective_delta_frobenius": float(np.linalg.norm(effective)),
                    "installation_error_frobenius": float(np.linalg.norm(rounding)),
                    "effective_equality_residual_frobenius": float(np.linalg.norm(effective_residual)),
                    "effective_target_residual_frobenius": float(np.linalg.norm(effective_residual[:2])),
                    "effective_protection_residual_frobenius": float(np.linalg.norm(effective_residual[2:])),
                    "effective_protection_residual_max_abs": float(np.max(np.abs(effective_residual[2:]))),
                    "arithmetic": "RN64(parent_F32 + proposal_F64), then RN32 storage"}
                result["artifacts"]["installation"] = writer.arrays("HEAD_INSTALLATION.npz", {
                    "classes": classes, "parent_two_rows": parent_rows.copy(),
                    "proposal_delta": proposal, "installed_two_rows": expected_rows,
                    "effective_delta": effective, "installation_error": rounding,
                    "effective_equality_residual": effective_residual})
                phase = "candidate_greedy_1"
                observed_first = observer.observe(x, phase)
                result["artifacts"][phase] = writer.arrays("CANDIDATE_GREEDY_1.npz", observed_first)
                guard.check(classes, expected_rows, "after_greedy_1")
                m1 = token_margin(observed_first["logits"][0], target[0])
                result["greedy_steps"] = [m1]
                result["generated_tokens"] = [m1["argmax"]]
                result["stopped_on_newly_emitted_eos"] = m1["argmax"] == target[1]
                if m1["argmax"] == target[0]:
                    phase = "candidate_greedy_2"
                    # Append the ACTUAL first argmax, never a forced target after failure.
                    actual_context = np.concatenate([x, np.asarray([[m1["argmax"]]], dtype=np.int64)], axis=1)
                    observed_second = observer.observe(actual_context, phase)
                    result["artifacts"][phase] = writer.arrays("CANDIDATE_GREEDY_2.npz", observed_second)
                    guard.check(classes, expected_rows, "after_greedy_2")
                    m2 = token_margin(observed_second["logits"][0], target[1])
                    result["greedy_steps"].append(m2)
                    result["generated_tokens"].append(m2["argmax"])
                    result["stopped_on_newly_emitted_eos"] = m2["argmax"] == target[1]
                    result["target_boundary_solved"] = bool(
                        result["generated_tokens"] == target and
                        all(item["target_margin"] >= protocol["construction"]["acceptance_margin"]
                            for item in result["greedy_steps"]))
                else:
                    result["second_greedy_step_skipped"] = "actual_first_argmax_differs_from_registered_target"
                phase = "candidate_protection"
                after = observer.observe(panel, phase)
                result["artifacts"][phase] = writer.arrays("CANDIDATE_PROTECTION.npz", after)
                guard.check(classes, expected_rows, "after_candidate_protection")
                t, c = time.perf_counter(), time.process_time()
                assessment = assess_protection(before["logits"], after["logits"], labels,
                                               target[1], protocol["protection"])
                result["protection_assessment"] = assessment
                result["candidate_protection_metrics"] = assessment["metrics"]
                result.update(assessment["gates"])
                result["protected_boundary_solved"] = assessment["protected_boundary_solved"]
                result["joint_boundary_solved"] = bool(result["target_boundary_solved"] and result["protected_boundary_solved"])
                result["phase_cost"]["full_vocabulary_protection_comparison"] = {
                    "wall_seconds": time.perf_counter() - t, "cpu_seconds": time.process_time() - c}
            result.update(status="candidate_evaluated", protocol_completed=True)
    except BaseException as error:
        result.update(status="failed", failure={"stage": phase, "type": type(error).__name__,
                      "message": str(error), "traceback": traceback.format_exc()})
    finally:
        restore_wall, restore_cpu = time.perf_counter(), time.process_time()
        try:
            identity.restore("two_token_protected_boundary_finally")
            require(identity.check_parent() is True, "full parent restoration check failed")
            row_identity.check_parent()
            result["parent_restored"] = True
            result["restored_parameter_buffer_sha256"] = identity.parent_sha
        except BaseException as error:
            result["restoration_failure"] = {"type": type(error).__name__, "message": str(error)}
        result["phase_cost"]["final_restoration"] = {
            "wall_seconds": time.perf_counter() - restore_wall,
            "cpu_seconds": time.process_time() - restore_cpu}
        result["forward_counts"] = observer.counts
        result["candidate_state_checks"] = guard.records
        result["full_identity_metadata"] = identity.metadata()
        result["complete"] = bool(result["protocol_completed"] and result["parent_restored"])
        result["cost_before_final_core_receipt"] = {
            "wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu,
            "artifact_io": dict(writer.cost), "final_core_serialization_counted_by_outer_harness": True}
        artifact = writer.json("PROTECTED_BOUNDARY_CORE_RESULT.json", result)
    return result, artifact
