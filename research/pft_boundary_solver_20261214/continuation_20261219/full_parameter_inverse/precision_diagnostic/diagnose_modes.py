"""Registered diagnostic core used by the new source-admitted CPU harness.

The caller must pin this new module, diagnostic_math, the old scientific sources,
original inputs, parent observation artifact and every full-Jacobian artifact.
The launcher and outer supervisor are separate from this numerical core.
"""

import hashlib
import json
from pathlib import Path
import time

import numpy as np

from diagnostic_math import mode_accounting, repeat_spread, signed_differences


def require(condition, message):
    if not condition:
        raise ValueError(message)


def write_new(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def precision_metadata(torch):
    result = {"torch": str(torch.__version__), "threads": torch.get_num_threads(),
              "interop_threads": torch.get_num_interop_threads(),
              "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
              "float32_matmul_precision": torch.get_float32_matmul_precision(),
              "default_dtype": str(torch.get_default_dtype()), "configuration": torch.__config__.show()}
    for name, path in {
            "mkldnn_enabled": ("backends", "mkldnn", "enabled"),
            "mkldnn_matmul_fp32_precision": ("backends", "mkldnn", "matmul", "fp32_precision"),
            "mkldnn_conv_fp32_precision": ("backends", "mkldnn", "conv", "fp32_precision"),
            "mkldnn_rnn_fp32_precision": ("backends", "mkldnn", "rnn", "fp32_precision")}.items():
        try:
            value = torch
            for member in path:
                value = getattr(value, member)
            result[name] = value if isinstance(value, (str, bool, int, float)) else str(value)
        except (AttributeError, RuntimeError) as error:
            result[name] = {"unavailable": type(error).__name__}
    return result


def run_diagnostic(model, identity, blocks, parent_artifact_path, reference_raw,
                   protocol, probe, math_module, output):
    """The admitted harness supplies pinned old artifacts and original model state."""
    import torch
    import transformers
    wall, cpu = time.perf_counter(), time.process_time()
    require(hashlib.sha256(reference_raw).hexdigest() == protocol["reference_result_sha256"],
            "original result bytes differ")
    reference = json.loads(reference_raw)
    old = reference["experiment"]
    require(reference["complete"] is True and reference["parent_parameters_and_buffers_restored"] is True,
            "original experiment was not complete and restored")
    require(reference["source_manifest_sha256"] == protocol["reference_source_freeze_sha256"],
            "original scientific source differs")
    require(str(torch.__version__) == protocol["required_torch"] and
            transformers.__version__ == protocol["required_transformers"] and
            torch.version.cuda is None and torch.version.hip is None, "qualified CPU versions required")
    require(torch.get_num_threads() == protocol["threads"] and
            torch.get_num_interop_threads() == protocol["interop_threads"] and
            torch.are_deterministic_algorithms_enabled() and not torch.is_inference_mode_enabled(),
            "registered threads/determinism and ordinary outer context required")
    require(model.config._attn_implementation == "eager", "original eager attention required")
    require(protocol["modes"] == ["grad", "inference"] and protocol["epsilon_order"] == [0.001, 0.01, 0.05],
            "fixed diagnostic modes and steps required")
    require(identity.check_parent() and identity.parent_sha ==
            old["state_identity"]["full_parameter_buffer_sha256"], "parent state differs")
    require(probe.file_sha(parent_artifact_path) == old["parent_artifact"]["sha256"],
            "original parent artifact bytes differ")
    with np.load(parent_artifact_path, allow_pickle=False) as parent:
        contexts = parent["observation_contexts"].copy()
        labels = parent["observation_labels"].copy()
        old_parent_values = parent["observation_log_probs"].copy()
    require(contexts.dtype == np.dtype("int64") and contexts.shape == (2, 128) and
            labels.dtype == np.dtype("int64") and labels.tolist() == protocol["observation_labels"],
            "fixed two-row data schema required")
    require(np.array_equal(old_parent_values, np.asarray(old["parent_log_probs"])), "old parent values disagree")
    require(list(blocks) == list(identity.parameters) ==
            [item["name"] for item in old["jacobian_artifacts"]], "all parameter blocks in original order required")
    for item in old["jacobian_artifacts"]:
        block = blocks[item["name"]]
        require(block.dtype == np.dtype("float64") and list(block.shape) == item["shape"] and
                math_module.array_sha(block) == item["array_sha256"], "old Jacobian block differs")
    gram, _contributions = math_module.gram_from_blocks(blocks)
    require(np.array_equal(gram, np.asarray(old["gram"])), "original Gram readback differs")
    output = Path(output)
    require(output.is_absolute(), "absolute new output required")
    output.mkdir(mode=0o700, exist_ok=False)
    installation_directory = output / "INSTALLATION_DETAILS"
    installation_directory.mkdir(mode=0o700)
    counts, stage = {}, "parent_zero_before"
    report = {"schema": "pft.full-parameter-mode-diagnostic-result.v1",
              "reference_result_sha256": protocol["reference_result_sha256"], "complete": False,
              "precision_before": precision_metadata(torch), "new_reverse_autograd_calls": 0,
              "original_J_reused": True, "no_kernel_precision_setting_changed": True,
              "no_uniform_hessian_or_derivative_error_bound_claim": True, "counts": counts}
    report["parent_state_verified_before_diagnostic"] = identity.check_parent()
    report["initial_parameter_buffer_sha256"] = identity.parent_sha
    write_new(output / "STARTED.json", report)
    repeats = {mode: [] for mode in protocol["modes"]}
    pair_artifacts, point_records, signed = [], {}, {}
    try:
        for repetition in range(protocol["parent_repeats_before"]):
            pair, record = observation_pair(model, identity, contexts, labels, protocol, probe,
                counts, output, "zero_before/" + str(repetition))
            pair_artifacts.append(record)
            for mode in repeats:
                repeats[mode].append(pair[mode])
        baseline = {mode: values[0] for mode, values in repeats.items()}
        report["original_grad_parent_difference"] = (baseline["grad"] - old_parent_values).tolist()
        report["observed_zero_mode_offset"] = (baseline["inference"] - baseline["grad"]).tolist()
        stage = "single_forward_AD_JVP"
        report["jvp"] = jvp_attempt(model, identity, contexts, labels, blocks, gram,
                                    math_module, counts, baseline["grad"])
        write_new(output / "JVP.json", report["jvp"])
        for arm_name, epsilon in zip(protocol["old_inverse_arm_names"], protocol["epsilon_order"]):
            original = old["arms"][arm_name]
            require(original["epsilon"] == epsilon and original["method"] == "inverse" and
                    original["evaluated"] is True, "original inverse arm identity differs")
            pair_values, linear_values, norm2_values = {}, {}, {}
            for sign in protocol["sign_order"]:
                name = arm_name + ("__plus" if sign == 1 else "__minus")
                stage = name
                coefficients = sign * np.asarray(original["coefficients"], dtype=np.float64)
                with identity.install(blocks, coefficients, name) as installed:
                    if sign == 1:
                        require(installed["installed_parameter_buffer_sha256"] ==
                                original["installation"]["installed_parameter_buffer_sha256"],
                                "positive candidate words differ from original arm")
                    values, artifact = observation_pair(model, identity, contexts, labels, protocol,
                                                        probe, counts, output, name)
                    summary = {key: value for key, value in installed["summary"].items()
                               if key != "per_parameter"}
                    account = mode_accounting(baseline["grad"], baseline["inference"],
                                              values["grad"], values["inference"],
                                              summary["effective_linear_change"])
                    point_records[name] = {"epsilon": epsilon, "sign": sign, "installation": summary,
                        "installed_parameter_buffer_sha256": installed["installed_parameter_buffer_sha256"],
                        "mode_accounting": account, "observations": artifact}
                    if sign == 1:
                        point_records[name]["new_inference_minus_original_candidate"] = (
                            values["inference"] - np.asarray(original["actual_log_probs"])).tolist()
                point_records[name]["parent_restored"] = installed["restoration_verified"]
                detail_path = installation_directory / (name + ".json")
                write_new(detail_path, installed)
                point_records[name]["installation_details_artifact"] = {
                    "filename": "INSTALLATION_DETAILS/" + detail_path.name,
                    "sha256": probe.file_sha(detail_path), "file_bytes": detail_path.stat().st_size}
                pair_values[sign] = values
                linear_values[sign] = summary["effective_linear_change"]
                norm2_values[sign] = summary["effective_norm_squared"]
                write_new(output / (name + ".json"), point_records[name])
            signed[arm_name] = {mode: signed_differences(baseline[mode],
                pair_values[1][mode], pair_values[-1][mode], linear_values[1], linear_values[-1],
                epsilon, norm2_values[1], norm2_values[-1]) for mode in protocol["modes"]}
        stage = "parent_zero_after"
        for repetition in range(protocol["parent_repeats_after"]):
            pair, record = observation_pair(model, identity, contexts, labels, protocol, probe,
                counts, output, "zero_after/" + str(repetition))
            pair_artifacts.append(record)
            for mode in repeats:
                repeats[mode].append(pair[mode])
        report.update(points=point_records, signed_differences=signed, zero_artifacts=pair_artifacts,
                      zero_repeats={mode: repeat_spread(values) for mode, values in repeats.items()})
        totals = {key: sum(item[key] for item in counts["forward_stages"].values())
                  for key in ("calls_started", "calls_completed", "prompts_started", "input_token_visits_started")}
        require(totals["calls_started"] == totals["calls_completed"] == protocol["maximum_observation_forward_calls"]
                and totals["prompts_started"] == protocol["maximum_observation_prompts"]
                and totals["input_token_visits_started"] == protocol["maximum_observation_input_token_visits"],
                "fixed mode diagnostic call count differs")
        report.update(forward_totals=totals, precision_after=precision_metadata(torch),
                      complete=report["jvp"]["status"] == "evaluated",
                      fixed_observation_sections_complete=True,
                      status="completed" if report["jvp"]["status"] == "evaluated" else "observations_complete_JVP_unavailable")
    except Exception as error:
        report.update(status="failed", failed_stage=stage, error_type=type(error).__name__, error=str(error),
                      points=point_records, signed_differences=signed, zero_artifacts=pair_artifacts)
        raise
    finally:
        identity.restore("mode_diagnostic_finally")
        report.update(parent_parameters_and_buffers_restored=identity.check_parent(),
                      parent_parameter_buffer_sha256=identity.parent_sha,
                      restoration_records=identity.restorations, wall_seconds=time.perf_counter() - wall,
                      cpu_seconds=time.process_time() - cpu,
                      cost_scope="diagnostic core including old artifact checks, mode forwards, one JVP, installation and restoration; external loader/admission cost must be reported separately")
        write_new(output / "DIAGNOSTIC_RESULT.json", report)
    return report


def observation_pair(model, identity, contexts, labels, protocol, probe, counts, output, stage):
    state = identity.state_sha()
    flags = {name: p.requires_grad for name, p in identity.parameters.items()}
    values, arrays = {}, {}
    try:
        for mode in protocol["modes"]:
            for parameter in identity.parameters.values():
                parameter.requires_grad_(mode == "grad")
            observed, logits = probe.collect_observation(
                model, contexts, labels, protocol, counts, stage + "/" + mode, mode == "grad")
            values[mode] = observed.detach().cpu().numpy().copy()
            arrays[mode + "_log_probs"] = values[mode]
            arrays[mode + "_logits"] = logits
            del observed
            require(all(p.grad is None for p in identity.parameters.values()), "unexpected accumulated .grad")
            require(identity.state_sha() == state, "forward changed parameter or buffer words")
    finally:
        for name, parameter in identity.parameters.items():
            parameter.requires_grad_(flags[name])
    artifact = probe.save_arrays(Path(output) / (stage.replace("/", "_") + ".npz"), arrays)
    return values, {"values": {key: value.tolist() for key, value in values.items()},
                    "artifact": artifact, "parameter_buffer_sha256": state,
                    "mode_difference": (values["inference"] - values["grad"]).tolist()}


def jvp_attempt(model, identity, contexts, labels, blocks, gram, math_module, counts, baseline_grad):
    import torch
    started, cpu = time.perf_counter(), time.process_time()
    result = {"status": "attempted", "fallback_permitted": False, "function_calls": 0}
    counts["jvp"] = {"attempts": 1, "transform_calls_started": 0, "transform_calls_completed": 0,
                     "model_forwards_started": 0, "model_forwards_completed": 0,
                     "prompts_started": 0, "input_token_visits_started": 0}
    try:
        coefficients = np.linalg.solve(gram, np.ones(2, dtype=np.float64))
        tangents, expected = {}, np.zeros(2, dtype=np.float64)
        tangent_norm2, conversion_error2 = 0.0, 0.0
        for name, block in blocks.items():
            direction = math_module.block_direction(block, coefficients)
            stored = np.asarray(direction, dtype=np.float32)
            require(np.all(np.isfinite(stored)), "nonfinite F32 tangent")
            promoted = stored.astype(np.float64)
            expected += block.reshape(2, -1) @ promoted.ravel()
            tangent_norm2 += float(np.dot(promoted.ravel(), promoted.ravel()))
            conversion_error2 += float(np.sum((promoted - direction)**2))
            tangents[name] = torch.from_numpy(stored)
        parameters = {name: value.detach().requires_grad_(True) for name, value in identity.parameters.items()}
        buffers = {name: value.detach().clone() for name, value in identity.buffers.items()}
        tokens, target = torch.from_numpy(contexts.copy()), torch.from_numpy(labels.copy())

        def function(parameter_values):
            result["function_calls"] += 1
            require(result["function_calls"] == 1, "registered JVP function-call bound exceeded")
            counts["jvp"]["model_forwards_started"] += 1
            counts["jvp"]["prompts_started"] += len(labels)
            counts["jvp"]["input_token_visits_started"] += int(contexts.size)
            output = torch.func.functional_call(model, (parameter_values, buffers), (),
                {"input_ids": tokens, "use_cache": False, "return_dict": True,
                 "output_hidden_states": False, "logits_to_keep": 1}, strict=True)
            logits = output.logits[:, -1, :]
            require(logits.dtype == torch.float32, "JVP primal must keep F32 forward")
            value = torch.log_softmax(logits.to(dtype=torch.float64), dim=-1)[torch.arange(2), target]
            counts["jvp"]["model_forwards_completed"] += 1
            return value

        with torch.enable_grad():
            counts["jvp"]["transform_calls_started"] += 1
            primal, tangent = torch.func.jvp(function, (parameters,), (tangents,), strict=False)
            counts["jvp"]["transform_calls_completed"] += 1
        require(identity.check_parent(), "functional JVP changed the original parent state")
        pv, tv = primal.detach().cpu().numpy().copy(), tangent.detach().cpu().numpy().copy()
        require(np.all(np.isfinite(pv)) and np.all(np.isfinite(tv)), "nonfinite JVP")
        result.update(status="evaluated", actual_jvp=tv.tolist(), stored_J_times_same_F32_tangent=expected.tolist(),
                      jvp_difference=(tv - expected).tolist(), jvp_difference_norm=float(np.linalg.norm(tv - expected)),
                      primal_log_probs=pv.tolist(), primal_difference_from_grad_baseline=(pv - baseline_grad).tolist(),
                      F32_tangent_norm_squared=tangent_norm2, F32_tangent_conversion_error_norm_squared=conversion_error2,
                      interpretation="independent forward AD versus stored reverse-AD contraction; neither is a certified derivative-error bound")
    except Exception as error:
        result.update(status="unavailable", error_type=type(error).__name__, error=str(error))
    finally:
        identity.restore("after_single_jvp_attempt")
        result.update(parent_restored=identity.check_parent(), wall_seconds=time.perf_counter() - started,
                      cpu_seconds=time.process_time() - cpu)
    return result


if __name__ == "__main__":
    raise SystemExit("Use launch_diagnostic.py through the separately pinned outer supervisor.")
