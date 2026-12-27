"""Frozen actual event-stem functional qualification; CPU assignment only."""
import argparse
import gc
import json
import math
from pathlib import Path
import platform
import resource
import sys
import time
import traceback

import numpy as np

from .qualification_helpers import (
    HERE, actual_hidden_bound, actual_inventory, close_report, digest, execute,
    json_value, qualify_small_block, source_pins,
)
from .qualification_reference import frozen_inputs_v1, protected_head_candidate

EXPECTED_COUNTS = {"smoke": 37212, "0.1B": 100824092, "0.5B": 503687196, "1B": 996692508}
FAMILIES = ("PERC", "MEM", "PRED", "CTRL", "VERIFY", "ACT", "LEARN")


def write_json(path, value):
    Path(path).write_text(json.dumps(json_value(value), indent=2, allow_nan=False)+"\n")


def probe_values(inputs, family):
    """Independent statement of the declared four numeric coordinate probes."""
    first = 4*FAMILIES.index(family)
    return np.stack((
        .75*inputs[..., first]+.25*inputs[..., 28],
        .5*inputs[..., first+1]-.5*inputs[..., first+2],
        .5*inputs[..., first+2]+.25*inputs[..., 29]+.25*inputs[..., 30],
        .5*inputs[..., first+3]+.5*inputs[..., 31],
    ), axis=-1)


def run(model_directory, output_path, device="cpu"):
    started, cpu_started = time.perf_counter(), time.process_time()
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("x") as stream:
        stream.write('{"status":"running"}\n')
    artifacts = output_path.parent/(output_path.stem+"_artifacts")
    artifacts.mkdir(exist_ok=False)
    report = dict(schema="hepta.hcsn.direct-event-stem.functional-result.v1",
                  status="running", checks={}, timings={}, weights_assigned_on_cpu=True,
                  gpu_usage="read-only evaluation of CPU-assigned tensors",
                  optimizer_steps=0, gradient_steps=0, semantic_quality_claim=False,
                  NDU_quality_claim=False, calibration_claim=False, production_admission=False)
    raw = {}
    try:
        import torch
        from .consumer import forward_checked, load_direct_stem
        from .head_patch import install_cpu, save_candidate
        torch.set_num_threads(2)
        torch.set_float32_matmul_precision("highest")
        if hasattr(torch.backends, "cuda"):
            torch.backends.cuda.matmul.allow_tf32 = False
        pins = source_pins()
        protocol = json.loads((HERE/"qualification_protocol.json").read_text())
        frozen = json.loads((HERE/"qualification_input_freeze.json").read_text())
        inputs = frozen_inputs_v1(32)
        input_sha = __import__("hashlib").sha256(inputs.astype("<f4").tobytes()).hexdigest()
        if (frozen["input_sha256"] != input_sha or frozen["protocol_sha256"] != digest(HERE/"qualification_protocol.json")
                or frozen["reference_source_sha256"] != pins["qualification_reference.py"]):
            raise ValueError("frozen evaluation input/source identity differs")
        report.update(source_pins=pins, protocol_sha256=digest(HERE/"qualification_protocol.json"),
                      input_freeze_sha256=digest(HERE/"qualification_input_freeze.json"),
                      input_sha256=input_sha, input_shape=list(inputs.shape),
                      profile=dict(device=device, dtype="float32", state_dtype="float32", cpu_threads=2,
                                   python=platform.python_version(), numpy=np.__version__,
                                   torch=str(torch.__version__), chunk=1, tf32=False,
                                   cross_profile_bitwise_equality_claim=False))
        report["checks"]["independent_small_block"] = qualify_small_block()
        load_start = time.perf_counter()
        model, loaded = load_direct_stem(model_directory)
        report["timings"]["initial_load_verify_assign_cpu"] = time.perf_counter()-load_start
        report["initial_load"] = loaded
        preset = loaded["preset"]
        report["preset"] = preset
        report["checks"]["actual_parameter_inventory"] = actual_inventory(model, EXPECTED_COUNTS[preset])
        bound_start = time.perf_counter()
        bound = actual_hidden_bound(model)
        report["checks"]["proved_actual_hidden_bound"] = bound
        report["timings"]["independent_actual_bound_cpu"] = time.perf_counter()-bound_start
        metadata = json.loads((Path(model_directory)/"manifest.json").read_text())["metadata"]
        declared = metadata["assigned_f32_rownorm_bound_before_execution_roundoff"]["hidden_abs"]
        report["checks"]["bound_declaration"] = dict(
            passed=bool(bound["actual_coefficient_real_arithmetic_hidden_bound"] <= declared+1e-10),
            declared=declared, independently_computed=bound["actual_coefficient_real_arithmetic_hidden_bound"])
        calls = {}
        hooks = []
        expected_sites = [name for name, module in model.named_modules() if isinstance(module, torch.nn.Linear)]
        for name, module in model.named_modules():
            if isinstance(module, torch.nn.Linear):
                def hook(_module, _arguments, _output, site=name):
                    calls[site] = calls.get(site, 0)+1
                hooks.append(module.register_forward_hook(hook))
        cpu_output, _, cpu_measurement = execute(model, inputs)
        for hook in hooks:
            hook.remove()
        report["timings"]["cpu_anchors_full_forward"] = cpu_measurement
        raw.update({"cpu."+key: value for key, value in cpu_output.items()})
        expected_site_count = 1+4*model.config.layers+len(FAMILIES)
        report["checks"]["all_parameter_sites_consumed"] = dict(
            passed=set(calls) == set(expected_sites) and len(calls) == expected_site_count
                   and all(value == 1 for value in calls.values()),
            actual_calls=calls, expected_site_count=expected_site_count,
            scope="Every actual input/body/head linear module consumed; not a learned-knowledge claim")
        invalid = []
        for kind in ("outside_box", "nan", "wrong_dtype"):
            bad = torch.from_numpy(inputs.copy())
            if kind == "outside_box":
                bad[0, 0, 0] = 1.001
            elif kind == "nan":
                bad[0, 0, 0] = float("nan")
            else:
                bad = bad.double()
            try:
                forward_checked(model, bad)
                invalid.append(False)
            except ValueError:
                invalid.append(True)
        report["checks"]["invalid_numeric_ports_rejected"] = dict(passed=all(invalid), cases=invalid)
        head_name = sorted(model.heads)[0]
        head = model.heads[head_name]
        edit_start = time.perf_counter()
        candidate = protected_head_candidate(
            head.weight.detach().numpy(), head.bias.detach().numpy(),
            np.stack((cpu_output["hidden"][0, 0], cpu_output["hidden"][1, 2])),
            cpu_output["hidden"][3, 5])
        report["checks"]["cpu_protected_head_candidate"] = {
            key: value for key, value in candidate.items()
            if key not in ("weight", "bias", "old_weight", "old_bias")}
        report["checks"]["cpu_protected_head_candidate"]["passed"] = bool(candidate["accepted"])
        if candidate["accepted"]:
            report["head_patch"] = save_candidate(artifacts, head_name, candidate,
                                                  loaded["manifest_sha256"], pins)
        report["timings"]["cpu_head_edit_solve_and_save"] = time.perf_counter()-edit_start
        report["head_edit_completed_before_cuda_transfer"] = True
        if device == "cuda":
            if not torch.cuda.is_available():
                raise RuntimeError("requested CUDA evaluation device unavailable")
            free, total = torch.cuda.mem_get_info()
            report["profile"].update(device_name=torch.cuda.get_device_name(),
                                     gpu_free_bytes_before_load=free, gpu_total_bytes=total)
            if preset == "1B" and free < 8_000_000_000:
                raise RuntimeError("1B GPU qualification requires at least 8 GB free before load")
            torch.cuda.reset_peak_memory_stats()
        transfer = time.perf_counter()
        model.to(device)
        report["timings"]["evaluation_device_transfer"] = time.perf_counter()-transfer
        sequential, _, seq_t = execute(model, inputs, "sequential")
        parallel, _, par_t = execute(model, inputs, "parallel")
        report["timings"].update(sequential=seq_t, parallel=par_t)
        report["checks"]["parallel_vs_sequential"] = close_report(parallel, sequential)
        report["cpu_vs_requested_device"] = close_report(sequential, cpu_output)
        raw.update({"sequential."+key: value for key, value in sequential.items()})
        raw.update({"parallel."+key: value for key, value in parallel.items()})
        state, pieces, stream_measurements = None, [], []
        for step in range(inputs.shape[1]):
            part, state, timing = execute(model, inputs[:, step:step+1], "sequential", state)
            pieces.append(part)
            stream_measurements.append(timing)
        streamed = {key: np.concatenate([part[key] for part in pieces], axis=1)
                    for key in sequential if key != "state"}
        streamed["state"] = pieces[-1]["state"]
        report["timings"]["streamed_steps"] = stream_measurements
        report["checks"]["streamed_vs_sequential"] = close_report(streamed, sequential)
        raw.update({"streamed."+key: value for key, value in streamed.items()})
        changed = inputs.copy()
        changed[:, 3:] *= -1
        future, _, future_t = execute(model, changed, "sequential")
        before = {key: value[:, :3] for key, value in sequential.items() if key != "state"}
        after = {key: value[:, :3] for key, value in future.items() if key != "state"}
        report["checks"]["future_cannot_change_prefix"] = close_report(after, before, atol=0., rtol=0.)
        report["timings"]["future_perturbation"] = future_t
        raw["future.inputs"] = changed
        raw.update({"future."+key: value for key, value in future.items()})
        histories = np.concatenate((inputs[[0, 3], :3], np.zeros((2, 2, 32), np.float32)), axis=1)
        history, _, history_t = execute(model, histories)
        hidden_effect = float(abs(history["hidden"][0, 3:]-history["hidden"][1, 3:]).max())
        state_effect = float(abs(history["state"][:, :, 0]-history["state"][:, :, 1]).max())
        report["checks"]["causal_history_reaches_hidden"] = dict(
            passed=hidden_effect > 1e-8 and state_effect > 1e-8,
            hidden_max_difference=hidden_effect, state_max_difference=state_effect,
            identical_current_inputs=True, minimum=1e-8,
            scope="Finite numerical history dependence, not useful long-term memory")
        report["timings"]["history_effect"] = history_t
        raw["history.inputs"] = histories
        raw.update({"history."+key: value for key, value in history.items()})
        measurements = [cpu_measurement, seq_t, par_t, future_t, history_t]+stream_measurements
        report["checks"]["finite_state_and_hidden_ranges"] = dict(
            passed=all(x["finite"] and x["state_min"] >= -3e-6 and x["state_max"] <= 1+3e-6
                       and x["hidden_max_abs"] <= bound["actual_coefficient_real_arithmetic_hidden_bound"]+2e-4
                       for x in measurements), measurements=measurements)
        probe_bound = .03*math.sqrt(model.config.layers)*math.sqrt(.625)+2e-4
        probe_errors = {name: float(abs(sequential["head."+name]-probe_values(inputs, name)).max())
                        for name in FAMILIES}
        report["checks"]["declared_numeric_probe_meaning"] = dict(
            passed=all(x <= probe_bound for x in probe_errors.values()),
            max_absolute_errors=probe_errors, proven_ideal_error_plus_f32_margin=probe_bound,
            semantic_or_calibration_claim=False)
        del head, model, state
        gc.collect()
        if device == "cuda":
            torch.cuda.empty_cache()
        reload_start = time.perf_counter()
        reloaded, reload_receipt = load_direct_stem(model_directory)
        report["timings"]["cold_reload_verify_assign_cpu"] = time.perf_counter()-reload_start
        report["cold_reload"] = reload_receipt
        reloaded.to(device)
        cold, _, cold_t = execute(reloaded, inputs)
        report["checks"]["cold_reload_exact_same_profile"] = close_report(cold, sequential, atol=0., rtol=0.)
        report["timings"]["cold_reload_forward"] = cold_t
        raw.update({"cold."+key: value for key, value in cold.items()})
        if candidate["accepted"]:
            reloaded.to("cpu")
            report["edit_install"] = install_cpu(reloaded, artifacts, loaded["manifest_sha256"], pins)
            reloaded.to(device)
            edited, _, edit_t = execute(reloaded, inputs)
            difference = edited["head."+head_name]-sequential["head."+head_name]
            anchor_error = max(abs(float(difference[0, 0, 0])), abs(float(difference[1, 2, 0])))
            target_shift = float(difference[3, 5, 0])
            same_other = {key: value for key, value in edited.items() if key != "head."+head_name}
            old_other = {key: value for key, value in sequential.items() if key != "head."+head_name}
            report["checks"]["edited_full_consumer"] = dict(
                passed=anchor_error <= 2e-5 and abs(target_shift-.03125) <= 2e-4
                       and close_report(same_other, old_other, atol=0., rtol=0.)["passed"]
                       and np.array_equal(edited["head."+head_name][..., 1:],
                                          sequential["head."+head_name][..., 1:]),
                anchor_max_difference=anchor_error, new_key_shift=target_shift,
                requested_shift=.03125, head=head_name, assignment_device="cpu")
            report["timings"]["edited_consumer_forward"] = edit_t
            raw.update({"edited."+key: value for key, value in edited.items()})
            reloaded.to("cpu")
            report["rollback_install"] = install_cpu(
                reloaded, artifacts, loaded["manifest_sha256"], pins, rollback=True)
            reloaded.to(device)
            rolled, _, rollback_t = execute(reloaded, inputs)
            report["checks"]["rollback_exact"] = close_report(rolled, sequential, atol=0., rtol=0.)
            report["timings"]["rollback_forward"] = rollback_t
            raw.update({"rollback."+key: value for key, value in rolled.items()})
        report["checks"]["no_gradient_or_optimizer"] = dict(
            passed=all(not x["gradients_present"] and not x["hidden_requires_grad"] for x in measurements)
                   and all(p.grad is None and not p.requires_grad for p in reloaded.parameters()),
            gradient_steps=0, optimizer_steps=0, CPU_head_solve="finite numeric edit only")
        report["checks"]["base_checkpoint_unchanged"] = dict(
            passed=digest(Path(model_directory)/"manifest.json") == loaded["manifest_sha256"],
            manifest_sha256=loaded["manifest_sha256"],
            scope="All bytes reverified by cold loader; manifest unchanged after local head transaction")
        if device == "cuda":
            report["gpu_peak_allocated_bytes"] = int(torch.cuda.max_memory_allocated())
            report["gpu_peak_reserved_bytes"] = int(torch.cuda.max_memory_reserved())
        raw["inputs"] = inputs
        serial_start = time.perf_counter()
        with (artifacts/"numerical_outputs.npz").open("xb") as stream:
            np.savez_compressed(stream, **raw)
        report["timings"]["raw_output_serialization"] = time.perf_counter()-serial_start
        report["raw_outputs"] = dict(path=str(artifacts/"numerical_outputs.npz"),
                                     sha256=digest(artifacts/"numerical_outputs.npz"),
                                     bytes=(artifacts/"numerical_outputs.npz").stat().st_size)
        report["passed"] = all(value["passed"] for value in report["checks"].values())
        report["status"] = "completed"
    except Exception as error:
        report.update(status="failed", passed=False, error_type=type(error).__name__,
                      error=str(error), traceback=traceback.format_exc())
    usage = resource.getrusage(resource.RUSAGE_SELF)
    report["process_cost"] = dict(
        wall_to_final_report_commit_seconds=time.perf_counter()-started,
        cpu_to_final_report_commit_seconds=time.process_time()-cpu_started,
        peak_rss_bytes=int(usage.ru_maxrss)*(1 if sys.platform == "darwin" else 1024),
        excludes="Python startup and imports before run(); final JSON commit; external orchestration",
        includes="integrity reads, CPU assignment/edits, transfers, all forwards, cold reload, raw serialization")
    write_json(output_path, report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    args = parser.parse_args()
    report = run(args.model, args.output, args.device)
    print(json.dumps(dict(status=report["status"], passed=report["passed"],
                          output=args.output, error=report.get("error")), allow_nan=False))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()

