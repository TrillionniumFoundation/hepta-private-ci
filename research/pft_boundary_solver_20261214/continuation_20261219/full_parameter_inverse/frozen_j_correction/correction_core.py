"""Bounded frozen-J correction on the original two observations; no new AD."""
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from frozen_j_math import require, section_guard, inverse_coefficients, observed_residual


def write_new(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def file_record(path, base):
    raw = path.read_bytes()
    return {"filename": str(path.relative_to(base)), "sha256": hashlib.sha256(raw).hexdigest(),
            "file_bytes": len(raw)}


def run_arm(identity, blocks, gram, original, parent_values, protocol,
            observe, seen_states, counts, output):
    """Also used by local mock tests; observe owns the actual model call."""
    started, cpu = time.perf_counter(), time.process_time()
    name, epsilon = original["name"], float(original["epsilon"])
    target = np.asarray(parent_values, dtype=np.float64) + epsilon
    require(np.isfinite(target).all() and np.all(target < 0), "original target must remain finite and negative")
    z = np.full(2, epsilon, dtype=np.float64)
    initial_norm = float(np.linalg.norm(z))
    report = {"name": name, "epsilon": epsilon, "target_log_probs": target.tolist(),
        "initial_section_z": z.tolist(), "initial_section_norm": initial_norm,
        "maximum_points": protocol["maximum_points_per_arm"], "points": [],
        "status": "started", "solved": False, "evaluated_points": 0,
        "coefficient_update_rule": "z_next=z+(original_target-actual_inference_F)"}
    for index in range(protocol["maximum_points_per_arm"]):
        label = name + "__point_%02d" % index
        require(identity.check_parent(), "point did not start from parent")
        point = {"index": index, "label": label, "state_before_install": identity.state_sha(),
                 **section_guard(z, initial_norm, protocol["maximum_section_norm_factor"]),
                 "model_forward_attempted": False, "model_forward_completed": False}
        report["points"].append(point)
        if not point["admitted"]:
            point["status"] = report["status"] = point["reason"]
            point["parent_restored"] = True
            write_new(output / (label + ".json"), point)
            break
        installed, stop = None, False
        install_record_count = len(identity.installations)
        try:
            counts["section_linear_solves_started"] += 1
            coefficients = inverse_coefficients(gram, z)
            counts["section_linear_solves_completed"] += 1
            point["dual_coefficients"] = coefficients.tolist()
            if index == 0:
                require(np.array_equal(coefficients, np.asarray(original["coefficients"])),
                        "first point coefficients differ from original inverse arm")
            counts["candidate_installations_started"] += 1
            with identity.install(blocks, coefficients, label) as installed:
                counts["candidate_installations_completed"] += 1
                state = installed["installed_parameter_buffer_sha256"]
                point.update(installed_parameter_buffer_sha256=state,
                    installation={key: value for key, value in installed["summary"].items()
                                  if key != "per_parameter"})
                if index == 0:
                    require(state == original["installation"]["installed_parameter_buffer_sha256"],
                            "first candidate does not reproduce original installed words")
                if state in seen_states:
                    point.update(status="repeated_installed_state", duplicate_of=seen_states[state])
                    report["status"], stop = "repeated_installed_state", True
                else:
                    point["model_forward_attempted"] = True
                    values, observation = observe(label)
                    point["model_forward_completed"] = True
                    report["evaluated_points"] += 1
                    seen_states[state] = {"arm": name, "index": index, "label": label}
                    point["observation"] = observation
                    residual, measured = observed_residual(
                        target, values, protocol["success_absolute_l2_residual"])
                    point.update(**measured)
                    if index == 0:
                        point["first_inference_difference_from_original"] = (
                            values - np.asarray(original["actual_log_probs"])).tolist()
                    if measured["satisfies_fixed_threshold"]:
                        point["status"], report["status"] = "solved", "solved"
                        report["solved"], stop = True, True
                    elif index + 1 == protocol["maximum_points_per_arm"]:
                        point["status"], report["status"], stop = "point_limit", "point_limit", True
                    else:
                        point["status"] = "correction_required"
                        z = z + residual
        except Exception as error:
            point.update(status="point_failure", error_type=type(error).__name__, error=str(error))
            report["status"], stop = "point_failure", True
        finally:
            require(identity.check_parent(), "full parent restoration failed after candidate")
            point["parent_restored"] = True
            point["restored_parameter_buffer_sha256"] = identity.parent_sha
            if installed is None and len(identity.installations) > install_record_count:
                installed = identity.installations[-1]
            if installed is not None:
                detail = output / "INSTALLATION_DETAILS" / (label + ".json")
                write_new(detail, installed)
                point["installation_details_artifact"] = file_record(detail, output)
            write_new(output / (label + ".json"), point)
        if stop:
            break
    report.update(parent_restored=identity.check_parent(), wall_seconds=time.perf_counter() - started,
                  cpu_seconds=time.process_time() - cpu)
    return report

def run_correction(model, identity, blocks, parent_artifact_path, reference_raw,
                   protocol, probe, math_module, output):
    import torch
    import transformers
    wall, cpu = time.perf_counter(), time.process_time()
    require(hashlib.sha256(reference_raw).hexdigest() == protocol["reference_result_sha256"],
            "original result bytes differ")
    reference = json.loads(reference_raw)
    old = reference["experiment"]
    require(reference["complete"] is True and reference["parent_parameters_and_buffers_restored"] is True
            and reference["source_manifest_sha256"] == protocol["reference_source_freeze_sha256"],
            "original complete restored source identity required")
    require(str(torch.__version__) == protocol["required_torch"]
            and transformers.__version__ == protocol["required_transformers"]
            and torch.version.cuda is None and torch.version.hip is None, "qualified CPU versions required")
    require(torch.get_num_threads() == 4 and torch.get_num_interop_threads() == 1
            and torch.are_deterministic_algorithms_enabled() and not torch.is_inference_mode_enabled(),
            "registered thread/determinism/outer context required")
    require(model.config._attn_implementation == "eager", "original eager attention required")
    require(protocol["mode"] == "inference" and protocol["epsilon_order"] == [0.001, 0.01, 0.05]
            and protocol["maximum_points_per_arm"] == 12 and protocol["success_absolute_l2_residual"] == 1e-6
            and protocol["maximum_section_norm_factor"] == 2.0, "fixed correction rules required")
    require(identity.check_parent() and identity.parent_sha ==
            old["state_identity"]["full_parameter_buffer_sha256"], "parent state differs")
    require(probe.file_sha(parent_artifact_path) == old["parent_artifact"]["sha256"],
            "original parent artifact differs")
    with np.load(parent_artifact_path, allow_pickle=False) as parent:
        contexts, labels = parent["observation_contexts"].copy(), parent["observation_labels"].copy()
        parent_values = parent["observation_log_probs"].copy()
    require(contexts.dtype == np.dtype("int64") and contexts.shape == (2, 128)
            and labels.dtype == np.dtype("int64") and labels.tolist() == protocol["observation_labels"]
            and np.array_equal(parent_values, np.asarray(old["parent_log_probs"])), "original two rows differ")
    require(list(blocks) == list(identity.parameters) ==
            [item["name"] for item in old["jacobian_artifacts"]], "complete original J order required")
    for item in old["jacobian_artifacts"]:
        array = blocks[item["name"]]
        require(array.dtype == np.dtype("float64") and list(array.shape) == item["shape"]
                and math_module.array_sha(array) == item["array_sha256"], "original J block differs")
    gram, _contributions = math_module.gram_from_blocks(blocks)
    require(np.array_equal(gram, np.asarray(old["gram"])) and old["gram_admission"]["admitted"],
            "original admitted Gram must be reproduced")
    output = Path(output)
    require(output.is_absolute(), "absolute fresh correction output required")
    output.mkdir(mode=0o700, exist_ok=False)
    (output / "INSTALLATION_DETAILS").mkdir(mode=0o700)
    (output / "OBSERVATIONS").mkdir(mode=0o700)
    counts = {"section_linear_solves_started": 0, "section_linear_solves_completed": 0,
              "candidate_installations_started": 0, "candidate_installations_completed": 0,
              "new_reverse_autograd_calls": 0, "new_jvp_calls": 0}
    report = {"schema": "pft.frozen-j-correction.core-result.v1", "complete": False,
        "protocol_completed": False, "all_targets_solved": False, "arms": {}, "counts": counts,
        "reference_result_sha256": protocol["reference_result_sha256"], "original_J_reused": True,
        "gram": gram.tolist(), "gram_admission": old["gram_admission"],
        "original_grad_parent_log_probs": parent_values.tolist(),
        "initial_parameter_buffer_sha256": identity.parent_sha, "parent_state_verified_before": True,
        "RN32_contraction_proved": False, "global_optimum_or_training_speed_claim": False,
        "maximum_points_per_arm": 12, "success_absolute_l2_residual": 1e-6}
    write_new(output / "STARTED.json", report)

    def observe(label):
        state = identity.state_sha()
        require(all(not parameter.requires_grad and parameter.grad is None
                    for parameter in identity.parameters.values()), "inference requires original gradient flags")
        observed, logits = probe.collect_observation(
            model, contexts, labels, protocol, counts, label, False)
        values = observed.detach().cpu().numpy().copy()
        del observed
        require(identity.state_sha() == state and
                all(parameter.grad is None for parameter in identity.parameters.values()),
                "forward changed parameter/buffer words or gradient slots")
        saved = probe.save_arrays(output / "OBSERVATIONS" / (label + ".npz"),
                                  {"log_probs": values, "logits": logits})
        saved["filename"] = "OBSERVATIONS/" + saved["filename"]
        return values, {"artifact": saved, "parameter_buffer_sha256": state, "mode": "inference"}

    stage = "parent_before"
    try:
        before, before_record = observe("parent_before")
        report["parent_before"] = {"log_probs": before.tolist(), **before_record,
                                   "difference_from_original_grad_parent": (before - parent_values).tolist()}
        seen_states = {identity.parent_sha: {"arm": "parent", "index": None, "label": "parent_before"}}
        for arm_name, epsilon in zip(protocol["old_inverse_arm_names"], protocol["epsilon_order"]):
            stage = arm_name
            original = old["arms"][arm_name]
            require(original["name"] == arm_name and original["method"] == "inverse"
                    and original["epsilon"] == epsilon and original["evaluated"] is True,
                    "original inverse arm identity differs")
            arm = run_arm(identity, blocks, gram, original, parent_values, protocol,
                          observe, seen_states, counts, output)
            report["arms"][arm_name] = arm
            write_new(output / (arm_name + ".json"), arm)
        stage = "parent_after"
        after, after_record = observe("parent_after")
        report["parent_after"] = {"log_probs": after.tolist(), **after_record,
                                  "difference_from_parent_before": (after - before).tolist()}
        report["parent_control_exact_repeat"] = bool(np.array_equal(before, after))
        report["observed_unique_states"] = len(seen_states)
        report["protocol_completed"] = True
        report["all_targets_solved"] = all(arm["solved"] for arm in report["arms"].values())
        report["status"] = "all_targets_solved" if report["all_targets_solved"] else "protocol_finished_unsolved_arms"
    except Exception as error:
        report.update(status="failed", failed_stage=stage,
                      error_type=type(error).__name__, error=str(error))
        raise
    finally:
        identity.restore("frozen_j_correction_finally")
        report.update(parent_parameters_and_buffers_restored=identity.check_parent(),
            parent_parameter_buffer_sha256=identity.parent_sha, restoration_records=identity.restorations,
            wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu,
            ordinary_totals={key: sum(item[key] for item in counts.get("forward_stages", {}).values())
                             for key in ("calls_started", "calls_completed", "prompts_started",
                                         "input_token_visits_started")},
            cost_scope="core J checks, all requested observations, fixed-Gram solves, full installs, repeats rejected before forward, all artifacts and restoration; external admission/loader/launcher separate")
        report["complete"] = (report["protocol_completed"] and report["all_targets_solved"]
                              and report["parent_parameters_and_buffers_restored"])
        write_new(output / "CORRECTION_RESULT.json", report)
    return report


if __name__ == "__main__":
    raise SystemExit("Use the new source-admitted launch_correction.py and pinned outer supervisor.")



