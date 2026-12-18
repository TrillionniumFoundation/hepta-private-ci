"""Separate observation-event mass from elapsed physical time in a diagnostic.

This changes the recurrence, not merely its weights. The supplied binary mark
specifies event mass; it is not an endogenous free-boundary spike detector.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import torch
from torch.nn import functional as functional

import polynomial_contact as kernel
import programmed_memory as program

HERE = Path(__file__).resolve().parent


def features(model, inputs, event_mass):
    if inputs.ndim != 3 or inputs.shape[-1] != 3 or not inputs.shape[1]:
        raise ValueError("expected nonempty [batch,time,3]")
    if not bool(torch.isfinite(inputs).all()):
        raise ValueError("nonfinite input")
    if not bool(((inputs[..., 1] >= 0) & (inputs[..., 1] <= 1) & (inputs[..., 2] >= 0)).all()):
        raise ValueError("mark in [0,1], elapsed time >= 0 required")
    h = inputs.new_zeros(inputs.shape[0], model.units)
    physical = model.base_physical.expand(model.units, 8).clone()
    physical[:, 6] = .035+.0004*torch.tanh(model.physical_q)
    contact = kernel.prepare(physical, 16)
    boundary, _, recovery, infinity = contact[:4]
    offset = torch.log(boundary/model.base_boundary)
    risk_zero = 1-recovery/infinity
    for sample in inputs.unbind(1):
        context = torch.cat((sample[:, :2], h), -1)
        margin = .07*torch.tanh(model.drive(context))-offset
        values = kernel.channels(contact, margin)
        channels = torch.stack((values[..., 2]/.02, (values[..., 3]-risk_zero)/.06), -1)
        candidate = torch.tanh((channels*model.channel_weights).sum(-1))
        mark, elapsed = sample[:, 1:2], sample[:, 2:3]
        clock = (1-mark)*elapsed+mark if event_mass else elapsed
        fraction = -torch.expm1(-clock*functional.softplus(model.rate(context)))
        h = h+fraction*(candidate-h)
    return torch.cat((h, torch.ones_like(h[:, :1])), -1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("new evidence output required")
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    config_path = HERE/"event_mass_protocol.json"
    config = json.loads(config_path.read_text())
    prior_path = HERE/"programmed_memory_v1.json"
    prior = json.loads(prior_path.read_text())
    saved = prior["states"]["programmed_weights"]
    model = program.restore_without_grad({"final_state": saved["state"], "final_state_sha256": saved["sha256"]})
    rows = []
    with torch.no_grad():
        for index, condition in enumerate(config["conditions"]):
            for seed in config["data_seeds"]:
                x, y, oracle = program.dataset(seed+10000*index, condition, config["rows"])
                for event_mass in (False, True):
                    prediction = features(model, x, event_mass)@model.readout
                    rows.append({"condition": condition["name"], "data_seed": seed,
                        "event_mass": event_mass, "mse": float((prediction-y).square().mean()),
                        "oracle_mse": float((oracle-y).square().mean()),
                        "max_prediction_minus_oracle": float((prediction-oracle).abs().max())})
    # One derivative diagnostic, with no update, checks all 218 parameters.
    x, y, _ = program.dataset(config["data_seeds"][0], config["conditions"][0], 4)
    x = x.detach().requires_grad_()
    loss = (features(model, x, True)@model.readout-y).square().sum()
    gradients = torch.autograd.grad(loss, (*model.parameters(), x))
    parameters_after = program.benchmark.packed_state(model)[1]
    checks = {"same_frozen_weights": parameters_after == saved["sha256"],
        "all_event_mass_conditions_copy_observations": max(r["max_prediction_minus_oracle"] for r in rows if r["event_mass"]) < config["max_prediction_error"],
        "all_parameter_and_input_gradients_finite": all(bool(torch.isfinite(g).all()) for g in gradients)}
    sources = [Path(__file__), config_path, prior_path, Path(program.__file__), Path(kernel.__file__)]
    report = {"schema": "hcsn-event-mass-memory-v1", "scope": __doc__, "protocol": config,
        "completed": len(rows) == 36, "status": "pass" if all(checks.values()) else "fail",
        "checks": checks, "parameter_count": sum(p.numel() for p in model.parameters()),
        "gradient_update_count": 0, "derivative_diagnostic_count": 1,
        "frozen_weight_sha256": saved["sha256"], "torch": torch.__version__, "results": rows,
        "sources": {str(p.relative_to(HERE.parents[1])): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}}
    temporary = args.output.with_suffix(args.output.suffix+".tmp")
    temporary.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    temporary.replace(args.output)
    print(json.dumps({"status": report["status"], "completed": report["completed"], "checks": checks}))
    if report["status"] != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
