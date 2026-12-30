"""Frozen teacher-generated identification using the qualified TorchFlow.

Ordinary reverse-mode BP trains only three shared dynamical parameters. All
SSPRK3 stage/domain checks remain enabled. No heldout checkpoint selection.
"""
import time
ENTRY_TIME = time.perf_counter()
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import traceback

import numpy as np
from torch_crosscheck import TorchFlow, require, torch

HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def physical_parameters(raw):
    return torch.stack((.5 * torch.tanh(raw[0]), .3 + .9 * torch.sigmoid(raw[1]),
                        .00049 * torch.sigmoid(raw[2])))


def raw_parameters(theta):
    w, eta, amplitude = theta
    return [math.atanh(w / .5), math.log((eta - .3) / (1.2 - eta)),
            math.log(amplitude / (.00049 - amplitude))]


def observations(flow, theta, physical_initial, drive, protocol):
    a, h, z = physical_initial[..., 0::3], physical_initial[..., 1::3], physical_initial[..., 2::3]
    boundary = flow.condition(z, theta)[0][..., 0]
    state = torch.stack((a - boundary, h, z), -1).reshape(physical_initial.shape)
    flow.validate_state(state)
    require((state[..., 0::3] + boundary - a).abs().max().item() < 1e-14,
            "physical initial reconstruction")
    recorded = []
    for index in range(protocol["steps"]):
        state = flow.step(state, theta, drive[index], protocol["dt"])
        if index + 1 in protocol["observed_steps"]:
            boundary = flow.condition(state[..., 2::3], theta)[0][..., 0]
            physical = torch.stack((state[..., 0::3] + boundary,
                                    state[..., 1::3], state[..., 2::3]), -1)
            recorded.append(physical.reshape(state.shape))
    result = torch.stack(recorded)
    require(torch.isfinite(result).all().item(), "nonfinite observations")
    return result


def loss_for(flow, raw, initial, drive, target, protocol):
    observed = observations(flow, physical_parameters(raw), initial, drive, protocol)
    scales = flow.tensor(protocol["channel_scales"] * flow.cells)
    loss = ((observed - target) / scales).square().mean()
    require(torch.isfinite(loss).item(), "nonfinite identification loss")
    return loss


def metrics(flow, raw, panel, target, protocol):
    with torch.no_grad():
        observed = observations(flow, physical_parameters(raw), panel[0], panel[1], protocol)
        residual = observed - target
        scales = flow.tensor(protocol["channel_scales"] * flow.cells)
        mse = float((residual / scales).square().mean())
        return {"normalized_mse": mse, "normalized_rmse": math.sqrt(mse),
                "physical_channel_rmse": [float(residual[..., c::3].square().mean().sqrt()) for c in range(3)],
                "physical_channel_max_abs": [float(residual[..., c::3].abs().max()) for c in range(3)]}


def gradient_check(flow, raw, panel, target, protocol):
    check = protocol["gradient_check"]
    q = raw.detach().clone().requires_grad_(True)
    initial = panel[0].detach().clone().requires_grad_(True)
    loss = loss_for(flow, q, initial, panel[1], target, protocol)
    gradient, initial_gradient = torch.autograd.grad(loss, (q, initial))
    require(torch.isfinite(gradient).all().item() and torch.isfinite(initial_gradient).all().item(),
            "nonfinite initial gradient check")
    records = []
    with torch.no_grad():
        for index in range(3):
            step = check["raw_parameter_step"]
            plus, minus = q.detach().clone(), q.detach().clone()
            plus[index] += step
            minus[index] -= step
            finite = float((loss_for(flow, plus, initial, panel[1], target, protocol)
                            - loss_for(flow, minus, initial, panel[1], target, protocol)) / (2 * step))
            records.append({"coordinate": "raw_parameter_" + str(index),
                            "autograd": float(gradient[index]), "central_difference": finite})
        row, column = check["absolute_initial_flat_index"]
        step = check["physical_initial_step"]
        plus, minus = initial.detach().clone(), initial.detach().clone()
        plus[row, column] += step
        minus[row, column] -= step
        finite = float((loss_for(flow, q, plus, panel[1], target, protocol)
                        - loss_for(flow, q, minus, panel[1], target, protocol)) / (2 * step))
        records.append({"coordinate": "fixed_physical_initial_a_0_0",
                        "autograd": float(initial_gradient[row, column]), "central_difference": finite})
    for row in records:
        row["absolute_difference"] = abs(row["autograd"] - row["central_difference"])
        row["budget"] = check["absolute_tolerance"] + check["relative_tolerance"] * abs(row["central_difference"])
        row["pass"] = row["absolute_difference"] <= row["budget"]
    return {"pass": all(row["pass"] for row in records), "records": records,
            "initial_boundary_inverse_and_observation_boundary_in_graph": True}


def run(args, checkpoint):
    start = min(ENTRY_TIME, getattr(args, "payload_started", ENTRY_TIME))
    require(torch is not None, "Torch required")
    protocol = json.loads(args.protocol.read_text())
    require(protocol["schema"] == "hcsn-system-identification-protocol-v1", "protocol schema")
    require(protocol["frozen_before_training"] is True, "chronology marker")
    require(sha(args.flow) == protocol["source_sha256"]["torch_flow"], "flow source identity")
    require(sha(args.table) == protocol["source_sha256"]["table"], "table identity")
    require(protocol["device"] == "cpu" and protocol["num_threads"] == 1, "frozen CPU contract")
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    flow = TorchFlow(args.table, protocol["graph"], "cpu")
    raw = torch.nn.Parameter(flow.tensor(raw_parameters(protocol["student_initial_theta"])))
    initial_raw = raw.detach().clone()
    teacher = flow.tensor(protocol["teacher_theta"])
    panels = {key: (flow.tensor(value["physical_initial_state"]), flow.tensor(value["drive_by_step"]))
              for key, value in protocol["panels"].items()}
    runtime = {"python": platform.python_version(), "numpy": np.__version__, "torch": torch.__version__,
               "device": "cpu", "dtype": "float64", "threads": torch.get_num_threads(),
               "machine": platform.machine(), "torch_cuda_build": torch.version.cuda}
    result = {"schema": "hcsn-system-identification-result-v1", "runtime": runtime,
              "source_sha256": {"training_script": sha(__file__), "protocol": sha(args.protocol),
                                 "flow": sha(args.flow), "table": sha(args.table)},
              "teacher_theta": protocol["teacher_theta"],
              "student_initial_theta": physical_parameters(raw).detach().tolist(),
              "uses_backpropagation": True, "trainable_shared_parameters": 3,
              "scope": protocol["scope"], "timings_seconds": {}, "history": []}
    checkpoint("setup", {"runtime": runtime, "source_sha256": result["source_sha256"]})
    stage = time.perf_counter()
    with torch.no_grad():
        targets = {name: observations(flow, teacher, panel[0], panel[1], protocol).detach()
                   for name, panel in panels.items()}
    result["timings_seconds"]["teacher_generation"] = time.perf_counter() - stage
    result["teacher_observation_sha256"] = {
        name: hashlib.sha256(target.cpu().numpy().tobytes()).hexdigest() for name, target in targets.items()}
    stage = time.perf_counter()
    result["baseline"] = {name: metrics(flow, initial_raw, panel, targets[name], protocol)
                          for name, panel in panels.items()}
    result["gradient_check"] = gradient_check(flow, raw, panels["train"], targets["train"], protocol)
    result["timings_seconds"]["baseline_and_gradient_checks"] = time.perf_counter() - stage
    checkpoint("before_training", {"baseline": result["baseline"], "gradient_check": result["gradient_check"]})
    require(result["gradient_check"]["pass"], "identification gradient check failed")
    opt = protocol["optimizer"]
    stage = time.perf_counter()
    optimizer = torch.optim.Adam([raw], lr=opt["learning_rate"], betas=tuple(opt["betas"]),
                                 eps=opt["epsilon"], weight_decay=opt["weight_decay"])
    updates = 0
    for index in range(opt["updates"]):
        if time.perf_counter() - start > protocol["time_budget_seconds"]:
            break
        if index == 80:
            optimizer.param_groups[0]["lr"] = opt["learning_rate_after_update80"]
        optimizer.zero_grad(set_to_none=True)
        loss = loss_for(flow, raw, panels["train"][0], panels["train"][1], targets["train"], protocol)
        loss.backward()
        require(raw.grad is not None and torch.isfinite(raw.grad).all().item(), "nonfinite BP parameter gradient")
        gradient_norm = float(raw.grad.norm())
        optimizer.step()
        require(torch.isfinite(raw).all().item(), "nonfinite optimizer parameters")
        updates += 1
        if updates % protocol["progress_every_updates"] == 0:
            item = {"updates": updates, "pre_update_train_mse": float(loss.detach()),
                    "raw_gradient_norm": gradient_norm,
                    "post_update_theta": physical_parameters(raw).detach().tolist(),
                    "elapsed_seconds": time.perf_counter() - start}
            result["history"].append(item)
            checkpoint("training", item)
    result["timings_seconds"]["optimizer_setup_and_training"] = time.perf_counter() - stage
    result["optimizer_updates"] = updates
    stage = time.perf_counter()
    result["final"] = {name: metrics(flow, raw, panel, targets[name], protocol)
                       for name, panel in panels.items()}
    result["timings_seconds"]["final_training_and_heldout_evaluation"] = time.perf_counter() - stage
    result["student_final_theta"] = physical_parameters(raw).detach().tolist()
    result["parameter_absolute_errors"] = [abs(a - b) for a, b in zip(result["student_final_theta"], protocol["teacher_theta"])]
    result["parameter_error_fraction_of_full_domain"] = [a / b for a, b in zip(result["parameter_absolute_errors"], [1., .9, .00098])]
    result["strict_rhs_calls"] = flow.rhs_calls
    result["strict_state_domain_checks"] = flow.state_checks
    result["all_completed_stages_inside_domain"] = True
    gates = protocol["quality_gates"]
    checks = {"all_fixed_updates_completed": updates == opt["updates"],
              "initial_and_parameter_gradient_check": result["gradient_check"]["pass"]}
    for name, gate_name in (("train", "training"), ("heldout", "heldout")):
        initial = result["baseline"][name]["normalized_mse"]
        final = result["final"][name]
        ratio = final["normalized_mse"] / initial
        final["mse_fraction_of_initial"] = ratio
        checks[name + "_relative_quality"] = ratio <= gates[gate_name + "_mse_ratio_max"]
        checks[name + "_absolute_quality"] = final["normalized_rmse"] <= gates[gate_name + "_normalized_rmse_max"]
    result["checks"] = checks
    result["pass"] = all(checks.values())
    result["status"] = "pass" if result["pass"] else ("budget_partial" if updates < opt["updates"] else "quality_fail")
    result["timings_seconds"]["payload_entry_to_completed_result"] = time.perf_counter() - start
    result["peak_process_resident_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    result["timing_scope"] = "Payload entry/imports, frozen inputs loading, teacher generation, baseline and finite-difference checks, optimizer setup, all 128 training updates when complete, heldout evaluation; strict checks and progress writes included. External task queue and protocol source generation excluded. Final result serialization separate."
    result["comparison_claims"] = {"training_speedup": False, "natural_data_quality": False,
                                   "multilayer_weight_training": False, "general_identifiability": False}
    return result


def main(argv=None, payload_started=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--table", type=Path, required=True)
    parser.add_argument("--flow", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--progress", type=Path, required=True)
    args = parser.parse_args(argv)
    args.payload_started = payload_started or ENTRY_TIME
    if args.output.exists() or args.progress.exists():
        raise FileExistsError("result or progress already exists")
    with args.progress.open("x"):
        pass
    def checkpoint(event, content):
        record = {"event": event, "content": content}
        with args.progress.open("a") as stream:
            stream.write(json.dumps(record, allow_nan=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        print(json.dumps({"event": event, "updates": content.get("updates"),
                          "elapsed_seconds": content.get("elapsed_seconds")}), flush=True)
    try:
        result = run(args, checkpoint)
    except Exception as exc:
        result = {"schema": "hcsn-system-identification-result-v1", "status": "execution_fail",
                  "pass": False, "error_type": type(exc).__name__, "error": str(exc),
                  "traceback": traceback.format_exc(), "training_script_sha256": sha(__file__)}
    result["progress_file_sha256"] = sha(args.progress)
    with args.output.open("x") as stream:
        stream.write(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, allow_nan=False), flush=True)
    if not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
