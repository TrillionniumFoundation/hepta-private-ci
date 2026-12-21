"""Complete-state installation, observation, exact evidence and rollback for one arm."""
import numpy as np
import time
from actual_support import (phase, exact_words, compact_actual, save_npz,
                            write_new, protection_passed)

def model_arm(runtime, snapshot, parent_state, parent_head, readonly_digest,
              update, parent, contexts, labels, prompt, targets, writable,
              modules, protocol, output, arm_index):
    helpers, inherited, metrics = modules
    arm = {"index": arm_index, "kappa": protocol["kappa"][arm_index],
           "evaluated": False, "scientific_success": False,
           "phases": {}, "parent_restored": False, "installation_started": False, "errors": []}
    started, cpu_started, before = time.monotonic(), time.process_time(), runtime.counter.copy()
    (output / ("arm_%02d" % arm_index)).mkdir(parents=True, exist_ok=True)
    phases, arrays, encodings = arm["phases"], {}, {}
    evidence_error = readback_error = None
    try:
        if time.monotonic() > runtime.deadline:
            raise TimeoutError("registered deadline reached before installation")
        if runtime.state_digest() != parent_state:
            raise ValueError("parent complete state differs before this arm")
        helpers.verify_head_words(runtime, parent_head)
        with phase(phases, "install_and_readback", runtime):
            old_rows, installed, expected = helpers.installation_arrays(parent_head, writable, update)
            arrays.update(parent_rows=old_rows, installed_rows=installed, update=update.copy(),
                          writable=writable.copy())
            arm["installation_row_evidence_identity"] = {
                "parent_rows": "sealed original parent rows before installation",
                "installed_rows": "planned F32 row values; not a claim of completed installation",
                "observed_writable_rows_before_restore": "actual head rows read independently before full restoration"}
            arm["installation_started"] = True
            with runtime.torch.no_grad():
                runtime.model.embed_out.weight.index_copy_(
                    0, runtime.torch.from_numpy(writable.copy()), runtime.torch.from_numpy(installed))
            arm["installed_head_sha256"] = helpers.verify_head_words(runtime, expected)
            if helpers.readonly_model_digest(runtime.model) != readonly_digest:
                raise ValueError("non-head state changed during installation")
            stored_delta = installed.astype(np.float64) - old_rows.astype(np.float64)
            arm["installed_energy"] = float(np.sum(stored_delta * stored_delta) / 2)
            arm["F32_installation_error"] = float(np.linalg.norm(stored_delta - update.T))
        candidates = {}
        with phase(phases, "candidate_teacher", runtime):
            candidates["teacher"] = runtime.teacher(prompt, targets)
        with phase(phases, "candidate_greedy", runtime):
            arm["greedy"] = runtime.greedy(prompt, targets, protocol["eos_token"])
        for name in ("protection", "calibration", "transfer"):
            with phase(phases, "candidate_" + name, runtime):
                candidates[name] = runtime.panel(contexts[name])
        with phase(phases, "full_vocabulary_metrics_and_encoding", runtime):
            feature_identity = {}
            # Keep partial encoding/identity receipts if a later metric fails.
            arm["candidate_features_exactly_equal_parent"] = feature_identity
            arm["encoding"] = encodings
            for name in ("teacher", "protection", "calibration", "transfer"):
                hidden, logits = candidates[name]
                feature_identity[name] = exact_words(parent[name][0], hidden)
                encoded, detail = compact_actual(parent[name][1], logits, writable)
                encodings[name] = detail
                for key, value in encoded.items():
                    arrays[name + "_" + key] = value
                if not feature_identity[name]:
                    arrays[name + "_changed_hidden"] = hidden.copy()
                arm[name + "_comparison"] = metrics.panel_metrics(parent[name][1], logits, labels[name])
            arm["teacher"] = helpers.path_metrics(candidates["teacher"][1], targets, protocol["rho"],
                                                 inherited.full_log_probabilities)
            arm["protection_passed"] = protection_passed(arm["protection_comparison"], protocol["protection"])
            arm["transfer_mean_nll_guard_passed"] = bool(
                arm["transfer_comparison"]["mean_nll_change"] <= protocol["transfer_mean_nll_increase_max"])
            arm["encoding_all_exact"] = all(
                d["exact_reconstruction"] and d["frozen_column_word_differences"] == 0
                and d["reconstructed_sha256"] == d["full_candidate"]["sha256"]
                for d in encodings.values())
            arm["evaluated"] = True
            arm["boundary_and_protection_passed"] = bool(
                arm["teacher"]["strict_path_floor_passed"]
                and arm["greedy"]["exact_sequence_including_eos"]
                and arm["protection_passed"] and all(feature_identity.values()) and arm["encoding_all_exact"])
            arm["scientific_success"] = bool(
                arm["boundary_and_protection_passed"] and arm["transfer_mean_nll_guard_passed"])
        with phase(phases, "complete_post_observation_head_and_readonly_check", runtime):
            helpers.verify_head_words(runtime, expected)
            if helpers.readonly_model_digest(runtime.model) != readonly_digest:
                raise ValueError("non-head parameter or buffer changed during observations")
    except BaseException as error:
        arm["errors"].append(repr(error))
        arm["scientific_success"] = False
        if isinstance(error, (KeyboardInterrupt, SystemExit, TimeoutError)):
            raise
    finally:
        if arm["installation_started"]:
            arm["observed_writable_rows_before_restore_recorded"] = False
            try:
                with phase(phases, "actual_writable_row_readback_before_restore", runtime):
                    observed = runtime.model.embed_out.weight.detach().cpu().numpy()[writable].copy()
                    arrays["observed_writable_rows_before_restore"] = observed
                    arm["observed_writable_rows_before_restore_recorded"] = True
            except BaseException as error:
                # Evidence read failure must not prevent complete-state rollback.
                readback_error = error
                arm["errors"].append("pre-restoration writable-row readback: " + repr(error))
                arm["scientific_success"] = False
        try:
            with phase(phases, "complete_parent_restoration", runtime):
                helpers.restore_all(runtime, snapshot, parent_state)
                helpers.verify_head_words(runtime, parent_head)
                arm["parent_restored"] = True
        except BaseException as error:
            arm["errors"].append("restoration: " + repr(error))
            arm["scientific_success"] = False
        try:
            # Restore first; then preserve observations made before a later failure.
            for name, pair in locals().get("candidates", {}).items():
                if name in encodings:
                    continue
                hidden, logits = pair
                arrays[name + "_hidden_before_failure"] = hidden.copy()
                arrays[name + "_full_logits_before_failure"] = logits.copy()
            if arrays:
                arm["evidence"] = save_npz(output, "arm_%02d/ACTUAL_EVIDENCE.npz" % arm_index,
                                           arrays, protocol["resource_limit"]["output_bytes"])
        except BaseException as error:
            evidence_error = error
            arm["errors"].append("evidence: " + repr(error))
        arm["scientific_success"] = bool(arm["scientific_success"]
                                        and arm["parent_restored"] and not arm["errors"])
        arm.update(wall_seconds=time.monotonic()-started,
                   process_cpu_seconds=time.process_time()-cpu_started,
                   model_counts={key:runtime.counter[key]-before[key] for key in before})
        write_new(output / ("arm_%02d/RESULTS.json" % arm_index), arm)
    if not arm["parent_restored"]:
        raise RuntimeError("complete restoration failed; later arms forbidden")
    if evidence_error is not None:
        raise RuntimeError("evidence persistence failed; later arms forbidden") from evidence_error
    if isinstance(readback_error, (KeyboardInterrupt, SystemExit, TimeoutError)):
        raise readback_error
    return arm

