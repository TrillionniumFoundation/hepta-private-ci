"""Fixed first/last-point forward-path attribution; no AD, solver, or model overwrite."""

import copy
import hashlib
import io
import json
import os
from pathlib import Path
import re
import time

import numpy as np

from inverse_math import array_sha, require
from parameter_identity import numpy_words
from attribution_math import attribution_vectors, output_difference, word_comparison
from promoted_state import PromotedIdentity


class BudgetWriter:
    """Create-only scientific artifacts; serialize before a fixed total-byte check."""
    def __init__(self, root, limit):
        self.root, self.limit, self.bytes_written = Path(root), int(limit), 0
        require(self.root.is_absolute() and 0 < self.limit <= 48 * 1024**2, "registered core artifact budget required")
        self.root.mkdir(mode=0o700, exist_ok=False)
        self.records = []

    def write_bytes(self, name, raw):
        name = Path(name)
        require(not name.is_absolute() and ".." not in name.parts, "artifact name unsafe")
        require(self.bytes_written + len(raw) <= self.limit, "registered core output-byte budget exhausted")
        path = self.root / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(not any(p.is_symlink() for p in (path, *path.parents)), "artifact symlink rejected")
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        observed = path.read_bytes()
        require(observed == raw, "artifact byte readback differs")
        self.bytes_written += len(raw)
        item = {"filename": str(path.relative_to(self.root.parent)), "file_bytes": len(raw),
                "sha256": hashlib.sha256(observed).hexdigest(), "exact_readback_verified": True}
        self.records.append(item)
        return item

    def write_json(self, name, value):
        raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        return self.write_bytes(name, raw)

    def write_arrays(self, name, arrays):
        buffer = io.BytesIO()
        np.savez_compressed(buffer, **arrays)
        item = self.write_bytes(name, buffer.getvalue())
        with np.load(self.root.parent/item["filename"], allow_pickle=False) as saved:
            require(set(saved.files) == set(arrays), "output NPZ keys differ")
            for key,value in arrays.items():
                actual = saved[key]
                require(word_comparison(actual, value)["exact_word_readback_verified"],
                        "output array word readback differs")
        item["arrays"] = {key: {"dtype": str(value.dtype), "shape": list(value.shape),
            "array_bytes": int(value.nbytes), "array_sha256": array_sha(value)}
            for key,value in arrays.items()}
        return item


def forward_totals(counts):
    fields = ("calls_started", "calls_completed", "prompts_started", "input_token_visits_started")
    stages = counts.get("forward_stages", {}).values()
    return {path: {name: sum(stage[name] for stage in stages if stage["path"] == path)
                   for name in fields} for path in ("clone", "original_f32")}



def collect_forward(model, contexts, labels, protocol, counts, path, stage):
    import torch
    require(path in ("clone", "original_f32") and stage not in counts.setdefault("forward_stages", {}),
            "unregistered or duplicate forward stage")
    cap = protocol["maximum_clone_forward_calls"] if path == "clone" else protocol["maximum_original_forward_calls"]
    require(forward_totals(counts)[path]["calls_started"] < cap, "registered forward budget exhausted")
    record = {"path": path, "calls_started": 0, "calls_completed": 0,
        "prompts_started": 0, "input_token_visits_started": 0, "model_call_returned": False,
        "mode": "inference", "autograd_graph": False}
    counts["forward_stages"][stage] = record
    wall, cpu = time.perf_counter(), time.process_time()
    try:
        tokens, targets = torch.from_numpy(contexts.copy()), torch.from_numpy(labels.copy())
        record.update(calls_started=1, prompts_started=len(labels), input_token_visits_started=int(contexts.size))
        with torch.inference_mode():
            result = model(input_ids=tokens, use_cache=False, return_dict=True,
                           output_hidden_states=False, logits_to_keep=1)
            record["model_call_returned"] = True
            expected = torch.float64 if path == "clone" else torch.float32
            require(tuple(result.logits.shape) == (2, 1, protocol["vocabulary"])
                    and result.logits.dtype == expected and torch.isfinite(result.logits).all().item(),
                    "registered output logits dtype/shape/finiteness differs")
            logits = result.logits[:, -1, :]
            log_probs = torch.log_softmax(logits.to(dtype=torch.float64), dim=-1)
            values = log_probs[torch.arange(2), targets]
            require(torch.isfinite(values).all().item() and not values.requires_grad, "finite graph-free observations required")
        observed, saved_logits = values.detach().cpu().numpy().copy(), logits.detach().cpu().numpy().copy()
        record.update(calls_completed=1, actual_logits_dtype=str(saved_logits.dtype))
        return observed, saved_logits
    finally:
        record.update(wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu)



def original_word_audit(identity):
    require(identity.check_parent(), "original parent words changed")
    return {kind: [{"name": name, **word_comparison(numpy_words(tensors[name]), expected)}
                   for name,expected in identity.saved[kind].items()]
            for kind,tensors in (("parameter", identity.parameters), ("buffer", identity.buffers))}


def observe_and_save(model, state, contexts, labels, protocol, counts, path, stage, writer):
    before = state.state_sha()
    values, logits = collect_forward(model, contexts, labels, protocol, counts, path, stage)
    require(state.state_sha() == before, "forward changed parameter/buffer words")
    if path == "clone":
        state.plain_audit()
    artifact = writer.write_arrays("OBSERVATIONS/" + stage + ".npz", {"log_probs": values, "logits": logits})
    return values, logits, {"log_probs": values.tolist(), "artifact": artifact,
        "parameter_buffer_sha256": before, "post_forward_state_unchanged": True,
        "path": path, "logits_dtype": str(logits.dtype)}


def run_fixed_pair(point, state, protocol, observe, writer, counts):
    """Two predetermined installations only; injectable observation for local checks."""
    label = point["label"]
    require(re.fullmatch(r"[A-Za-z0-9_-]{1,120}", label), "unsafe point label")
    branch_outputs, detail_records = {}, {}
    for branch in protocol["clone_branches"]:
        stage = label + "__" + branch
        previous = len(state.installations)
        counts["clone_installations_started"] += 1
        try:
            with state.install(point["blocks"], point["coefficients"], branch, stage,
                    point["expected_installed_parameter_buffer_sha256"], point["installation_details"]) as installed:
                counts["clone_installations_completed"] += 1
                values, logits, observation = observe(stage)
                branch_outputs[branch] = {"log_probs": values, "logits": logits, "observation": observation,
                    "promoted_state_sha256": installed["installed_promoted_state_sha256"],
                    "nominal_linear_change": installed["nominal_linear_change"]}
        finally:
            detail = state.installations[-1] if len(state.installations) > previous else {
                "label": stage, "status": "rejected_before_installation",
                "restoration_verified": state.check_parent()}
            detail_records[branch] = writer.write_json("INSTALLATION_DETAILS/" + stage + ".json", detail)
    return branch_outputs, detail_records



def run_attribution(model, identity, blocks, parent_artifact_path, reference_raw,
                    correction_bundle, protocol, probe, math_module, output):
    import torch
    import transformers
    wall, cpu = time.perf_counter(), time.process_time()
    require(hashlib.sha256(reference_raw).hexdigest() == protocol["reference_result_sha256"],
            "original full-parameter result bytes differ")
    reference = json.loads(reference_raw)
    old = reference["experiment"]
    require(protocol["point_indices"] == [0, 11]
            and protocol["epsilon_order"] == [0.001, 0.01, 0.05]
            and protocol["clone_branches"] == ["rounded_F32_lifted", "ideal_F64"]
            and protocol["maximum_clone_forward_calls"] == 14
            and protocol["maximum_original_forward_calls"] == 2
            and protocol["core_output_bytes"] == 48 * 1024**2
            and protocol["maximum_output_bytes"] == 64 * 1024**2
            and protocol["mode"] == "inference", "registered attribution scope differs")
    require(str(torch.__version__) == protocol["required_torch"]
            and transformers.__version__ == protocol["required_transformers"]
            and torch.version.cuda is None and torch.version.hip is None
            and torch.get_num_threads() == 4 and torch.get_num_interop_threads() == 1
            and torch.are_deterministic_algorithms_enabled()
            and not torch.is_inference_mode_enabled() and not torch.is_autocast_enabled("cpu"),
            "qualified deterministic CPU context required")
    require(model.__class__.__name__ == "GPTNeoXForCausalLM"
            and model.config._attn_implementation == "eager"
            and model.gpt_neox.rotary_emb.rope_type == "default"
            and all(layer.__class__.__name__ == "GPTNeoXLayer" for layer in model.gpt_neox.layers),
            "registered eager/default-RoPE GPTNeoX path required")
    require(identity.check_parent() and identity.parent_sha == old["state_identity"]["full_parameter_buffer_sha256"]
            and len(identity.parameters) == protocol["expected_parameter_tensors"] == 76
            and sum(x.numel() for x in identity.parameters.values()) == protocol["expected_parameter_elements"] == 14067712
            and len(identity.buffers) == protocol["expected_buffer_tensors"] == 1
            and list(blocks) == list(identity.parameters)
            and all(not p.requires_grad and p.grad is None for p in identity.parameters.values()),
            "original complete parent/J coordinates required")
    require(probe.file_sha(parent_artifact_path) == old["parent_artifact"]["sha256"], "parent NPZ identity differs")
    with np.load(parent_artifact_path, allow_pickle=False) as saved:
        contexts = saved["observation_contexts"].copy()
        labels = saved["observation_labels"].copy()
        parent_grad = saved["observation_log_probs"].copy()
    require(contexts.dtype == np.dtype("int64") and contexts.shape == (2, 128)
            and labels.dtype == np.dtype("int64") and labels.tolist() == [285, 190]
            and labels.tolist() == protocol["observation_labels"]
            and parent_grad.dtype == np.dtype("float64")
            and np.array_equal(parent_grad, np.asarray(old["parent_log_probs"])), "original input rows differ")
    expected = [(arm, index) for arm in protocol["old_inverse_arm_names"] for index in [0, 11]]
    points = correction_bundle["points"]
    require(len(expected) == len(points) == 6 and [(p["arm"], p["index"]) for p in points] == expected,
            "only fixed first/last points in epsilon order are allowed")
    require(correction_bundle["result"]["protocol_completed"] is True
            and correction_bundle["result"]["parent_parameters_and_buffers_restored"] is True,
            "completed restored original correction protocol required")
    for point in points:
        saved = correction_bundle["result"]["summary"]["arms"][point["arm"]]["points"][point["index"]]
        require(saved["index"] == point["index"] and saved["label"] == point["label"]
                and saved["model_forward_completed"] is True
                and np.array_equal(point["section_z"], np.asarray(saved["section_z"], dtype=np.float64))
                and np.array_equal(point["coefficients"], np.asarray(saved["dual_coefficients"], dtype=np.float64))
                and np.array_equal(point["historical_log_probs"], np.asarray(saved["actual_log_probs"], dtype=np.float64))
                and point["expected_installed_parameter_buffer_sha256"] == saved["installed_parameter_buffer_sha256"],
                "selected point differs from the admitted original record")


    writer = BudgetWriter(Path(output), protocol["core_output_bytes"])
    counts = {"new_reverse_autograd_calls": 0, "new_jvp_calls": 0, "new_section_linear_solves": 0,
              "clone_installations_started": 0, "clone_installations_completed": 0}
    report = {"schema": "pft.forward-rounding-attribution.core-result.v1",
        "complete": False, "protocol_completed": False, "counts": counts,
        "reference_result_sha256": protocol["reference_result_sha256"],
        "original_parent_sha256": identity.parent_sha,
        "original_model_candidate_installations": 0,
        "raw_parameter_arrays_saved": False, "all_F64_forward_claim": False,
        "pure_Taylor_curvature_claim": False, "uniform_derivative_or_Hessian_bound_claim": False,
        "new_training_quality_or_acceleration_claim": False,
        "points": [], "parent_controls": {},
        "registered_path_limits": {
            "parameters_and_floating_buffers": "float64 clone",
            "eager_attention_softmax": "source forces float32 then casts to query dtype",
            "RoPE_frequency_and_trigonometric_path": "source forces float32 then casts to hidden dtype",
            "RMSNorm_class_in_source": "not used by the admitted GPTNeoXLayer path",
            "unregistered_tensor_attributes": "audited explicitly; not assumed promoted"},
        "precision_before": {"torch": str(torch.__version__), "transformers": transformers.__version__,
            "numpy": np.__version__, "threads": torch.get_num_threads(),
            "interop_threads": torch.get_num_interop_threads(),
            "float32_matmul_precision": torch.get_float32_matmul_precision(),
            "deterministic_algorithms": torch.are_deterministic_algorithms_enabled()}}
    writer.write_json("STARTED.json", report)
    writer.write_json("ORIGINAL_PARENT_WORD_AUDIT_BEFORE.json", original_word_audit(identity))
    state, stage = None, "original_parent_before"
    try:
        original_before, original_before_logits, item = observe_and_save(
            model, identity, contexts, labels, protocol, counts, "original_f32", stage, writer)
        report["parent_controls"][stage] = item
        stage = "independent_clone_construction"
        clone_wall, clone_cpu = time.perf_counter(), time.process_time()
        clone = copy.deepcopy(model).to(dtype=torch.float64)
        require(identity.check_parent(), "clone construction changed original parent")
        state = PromotedIdentity(clone, identity)
        report["clone_creation"] = {"wall_seconds": time.perf_counter()-clone_wall,
            "cpu_seconds": time.process_time()-clone_cpu, "copied_from_same_F32_parent": True,
            "independent_storage_verified": True}
        report["clone_identity"] = state.metadata()
        writer.write_json("PROMOTED_PARENT_WORD_AUDIT_BEFORE.json", state.metadata())
        stage = "promoted_parent_before"
        promoted_before, promoted_before_logits, item = observe_and_save(
            clone, state, contexts, labels, protocol, counts, "clone", stage, writer)
        report["parent_controls"][stage] = item
        gram = np.asarray(old["gram"], dtype=np.float64)
        old_parent = correction_bundle["parent_before"]["log_probs"]
        for point in points:
            stage = point["label"]
            epsilon = correction_bundle["result"]["summary"]["arms"][point["arm"]]["epsilon"]
            target = parent_grad + float(epsilon)
            saved_target = correction_bundle["result"]["summary"]["arms"][point["arm"]]["target_log_probs"]
            require(np.array_equal(target, np.asarray(saved_target)), "original target was recentered")
            result = {"arm": point["arm"], "index": point["index"], "label": stage,
                "epsilon": epsilon, "status": "started", "section_z": point["section_z"].tolist(),
                "stored_dual_coefficients": point["coefficients"].tolist(),
                "stored_K_times_dual_minus_z": (gram @ point["coefficients"] - point["section_z"]).tolist(),
                "target_log_probs": target.tolist(),
                "historical_F32_log_probs": point["historical_log_probs"].tolist(),
                "historical_observation_artifact": point["observation_artifact"]}
            report["points"].append(result)
            def observe(branch_stage):
                return observe_and_save(clone, state, contexts, labels, protocol, counts,
                                        "clone", branch_stage, writer)
            branches, details = run_fixed_pair({**point, "blocks": blocks}, state, protocol,
                                              observe, writer, counts)
            a, b = branches["rounded_F32_lifted"], branches["ideal_F64"]
            require(np.array_equal(a["nominal_linear_change"], b["nominal_linear_change"]),
                    "branches did not share original nominal direction")
            result.update(status="evaluated", branches={name: {**item["observation"],
                "installed_promoted_state_sha256": item["promoted_state_sha256"],
                "installation_artifact": details[name]} for name,item in branches.items()},
                attribution=attribution_vectors(point["historical_log_probs"], a["log_probs"],
                    b["log_probs"], target, old_parent, promoted_before, a["nominal_linear_change"]),
                full_vocab_output_differences={
                    "A_vs_B": output_difference(a["logits"], b["logits"]),
                    "historical_F32_vs_A": output_difference(point["historical_logits"], a["logits"]),
                    "historical_F32_vs_B": output_difference(point["historical_logits"], b["logits"])},
                clone_parent_restored=state.check_parent(), original_parent_unchanged=identity.check_parent())
            result["artifact"] = writer.write_json("POINTS/" + point["label"] + ".json", result)


        stage = "promoted_parent_after"
        promoted_after, promoted_after_logits, item = observe_and_save(
            clone, state, contexts, labels, protocol, counts, "clone", stage, writer)
        report["parent_controls"][stage] = item
        stage = "original_parent_after"
        original_after, original_after_logits, item = observe_and_save(
            model, identity, contexts, labels, protocol, counts, "original_f32", stage, writer)
        report["parent_controls"][stage] = item
        repeated_original = (original_before.tobytes() == original_after.tobytes()
            and original_before_logits.tobytes() == original_after_logits.tobytes())
        repeated_promoted = (promoted_before.tobytes() == promoted_after.tobytes()
            and promoted_before_logits.tobytes() == promoted_after_logits.tobytes())
        matched_historical = (
            original_before.tobytes() == correction_bundle["parent_before"]["log_probs"].tobytes()
            and original_after.tobytes() == correction_bundle["parent_after"]["log_probs"].tobytes()
            and original_before_logits.tobytes() == correction_bundle["parent_before"]["logits"].tobytes()
            and original_after_logits.tobytes() == correction_bundle["parent_after"]["logits"].tobytes())
        report["control_consistency"] = {
            "current_F32_parent_exact_repeat": repeated_original,
            "promoted_parent_exact_repeat": repeated_promoted,
            "current_F32_parent_matches_saved_correction_controls": matched_historical,
            "path_control_qualified": repeated_original and repeated_promoted and matched_historical,
            "qualification_scope": "these controls only; historical candidate F32 outputs are not rerun",
            "original_before_vs_historical_logits": output_difference(
                original_before_logits, correction_bundle["parent_before"]["logits"]),
            "original_after_vs_historical_logits": output_difference(
                original_after_logits, correction_bundle["parent_after"]["logits"]),
            "promoted_parent_vs_current_F32_logits": output_difference(promoted_before_logits, original_before_logits),
            "promoted_parent_minus_historical_F32_log_probs": (promoted_before-old_parent).tolist()}
        report["protocol_completed"] = True
    except Exception as error:
        report.update(failed_stage=stage, error_type=type(error).__name__, error=str(error))
        raise
    finally:
        restoration_errors = []
        try:
            report["original_parent_unchanged"] = identity.check_parent()
            report["parent_parameters_and_buffers_restored"] = True
            writer.write_json("ORIGINAL_PARENT_WORD_AUDIT_AFTER.json", original_word_audit(identity))
        except Exception as error:
            report.update(original_parent_unchanged=False, parent_parameters_and_buffers_restored=False)
            restoration_errors.append({"where": "original", "type": type(error).__name__, "error": str(error)})
        if state is not None:
            try:
                try:
                    state.check_parent()
                except Exception:
                    state.restore("final_clone_emergency_restoration")
                report["clone_parameters_and_buffers_restored"] = state.check_parent()
                report["clone_restoration_records"] = state.restorations
                writer.write_json("PROMOTED_PARENT_WORD_AUDIT_AFTER.json", state.metadata())
            except Exception as error:
                report["clone_parameters_and_buffers_restored"] = False
                report["clone_restoration_records"] = state.restorations
                restoration_errors.append({"where": "clone", "type": type(error).__name__, "error": str(error)})
        else:
            report["clone_parameters_and_buffers_restored"] = False
        report["restoration_errors"] = restoration_errors
        report["forward_totals"] = forward_totals(counts)
        exact_calls = (report["forward_totals"]["clone"]["calls_completed"] == 14
            and report["forward_totals"]["original_f32"]["calls_completed"] == 2
            and counts["clone_installations_started"] == counts["clone_installations_completed"] == 12)
        report["complete"] = bool(report["protocol_completed"] and exact_calls and not restoration_errors
            and report["parent_parameters_and_buffers_restored"] and report["clone_parameters_and_buffers_restored"])
        report["precision_after"] = {"torch": str(torch.__version__), "transformers": transformers.__version__,
            "numpy": np.__version__, "threads": torch.get_num_threads(),
            "interop_threads": torch.get_num_interop_threads(),
            "float32_matmul_precision": torch.get_float32_matmul_precision(),
            "deterministic_algorithms": torch.are_deterministic_algorithms_enabled()}
        if report["precision_after"] != report["precision_before"]:
            report.update(complete=False, precision_settings_changed=True)
        report["artifact_inventory"] = list(writer.records)
        report["core_artifact_bytes_before_final_result"] = writer.bytes_written
        report["core_output_byte_budget"] = writer.limit
        report["cost"] = {"wall_seconds": time.perf_counter()-wall, "cpu_seconds": time.process_time()-cpu,
            "scope": "core input checks, clone construction, 16 requested forwards, full word checks, "
                     "all completed observations/audits and clone restoration; final core JSON write and outer admission/loader separate"}
        writer.write_json("ATTRIBUTION_CORE_RESULT.json", report)
        require(not restoration_errors, "original or clone full state could not be verified")
    return report


if __name__ == "__main__":
    raise SystemExit("Use the separately admitted launcher; do not call this module as a model task.")

