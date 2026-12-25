"""Task-informed weight construction in the frozen recall architecture.

The task's two-event memory rule is supplied to the constructor. All trainable
weights are constructed, not fitted; no claim of general weight-space repair.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import time
from types import SimpleNamespace

import numpy as np
import torch
from torch import nn

import polynomial_contact as kernel
import recall_benchmark as benchmark

HERE = Path(__file__).resolve().parent


def restore_without_grad(record):
    state = {k: torch.tensor(v["values"]).reshape(v["shape"])
             for k, v in record["final_state"].items()}
    # Reconstruct exactly the existing module layout; __init__ computes an
    # unused analytic derivative buffer. Load that saved buffer instead.
    model = benchmark.RecallModel.__new__(benchmark.RecallModel)
    nn.Module.__init__(model)
    model.arm, model.ridge = "financial_endogenous_bp", False
    model.units = state["physical_q"].numel()
    model.drive = nn.Linear(model.units+2, model.units)
    model.rate = nn.Linear(model.units+2, model.units)
    model.channel_weights = nn.Parameter(torch.zeros(model.units, 2))
    model.physical_q = nn.Parameter(torch.zeros(model.units))
    model.readout = nn.Parameter(torch.zeros(model.units+1, 2))
    for name in ("base_physical", "base_boundary", "linear_boundary_slope"):
        model.register_buffer(name, state[name].clone())
    model.load_state_dict(state, strict=True)
    assert benchmark.packed_state(model)[1] == record["final_state_sha256"]
    return model


def construct(model, config, disable_first_gate=False):
    p = config["program"]
    for value in model.parameters():
        value.zero_()
    k, amplitude, counter = p["gate_gain"], p["memory_amplitude"], p["counter_amplitude"]
    physical = model.base_physical.clone()
    physical[6] = .035
    contact = kernel.prepare(physical, 16)
    rho = float(contact[2]/contact[3])
    for cell in (0, 1):
        model.drive.weight[cell, 0] = p["margin_gain"]/.07
        model.channel_weights[cell, 1] = -amplitude*.06/(rho*p["margin_gain"])
        model.readout[cell, cell] = 1/amplitude
    model.drive.bias[2] = 1
    counter_margin = torch.tensor(.07*math.tanh(1))
    counter_risk = float(kernel.channels(contact, counter_margin)[3])
    model.channel_weights[2, 1] = math.atanh(counter)*.06/(counter_risk-(1-rho))
    model.rate.bias.fill_(-k/2)
    model.rate.weight[:3, 1] = k
    if not disable_first_gate:
        model.rate.weight[0, 4] = -k/counter
    return model


def dataset(seed, condition, rows):
    rng = np.random.default_rng(seed)
    length = condition["length"]
    latent = rng.uniform(-1, 1, (rows, length))
    indices = np.stack([np.sort(rng.choice(length, 2, replace=False)) for _ in range(rows)])
    marks = np.zeros_like(latent)
    marks[np.arange(rows)[:, None], indices] = 1
    observed = latent+condition["noise"]*rng.normal(size=latent.shape)
    dt = rng.uniform(*condition["dt"], size=latent.shape)
    inputs = torch.tensor(np.stack((observed, marks, dt), -1))
    labels = torch.tensor(latent[np.arange(rows)[:, None], indices])
    oracle = torch.tensor(observed[np.arange(rows)[:, None], indices])
    return inputs, labels, oracle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("new evidence output required")
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    config_path = HERE/"programmed_memory_protocol.json"
    config = json.loads(config_path.read_text())
    original_path = HERE/"recall_results_v1.json"
    original = json.loads(original_path.read_text())
    record = next(r for r in original["runs"] if r["seed"] == config["base_checkpoint_seed"]
                  and r["arm"] == config["base_arm"] and r["budget"] == config["base_budget"])
    def forbidden(*args, **kwargs):
        raise AssertionError("target-network gradients are forbidden in this diagnostic")
    old_grad, old_backward = torch.autograd.grad, torch.autograd.backward
    old_contact = benchmark.contact
    torch.autograd.grad, torch.autograd.backward = forbidden, forbidden
    benchmark.contact = SimpleNamespace(LOWER=kernel.LOWER, UPPER=kernel.UPPER,
        _model=lambda p: kernel.prepare(p, 16), _channels=kernel.channels)
    results, states = [], {}
    try:
        with torch.inference_mode():
            start = time.perf_counter()
            models = {"unchanged_trained_bp": restore_without_grad(record),
                      "programmed_weights": construct(restore_without_grad(record), config),
                      "programmed_without_first_gate": construct(restore_without_grad(record), config, True)}
            construction_seconds = time.perf_counter()-start
            for name, model in models.items():
                state, digest = benchmark.packed_state(model)
                states[name] = {"state": state, "sha256": digest,
                    "parameters": sum(p.numel() for p in model.parameters())}
            for index, condition in enumerate(config["conditions"]):
                for seed in config["data_seeds"]:
                    inputs, target, oracle = dataset(seed+10000*index, condition, config["rows"])
                    for name, model in models.items():
                        start = time.perf_counter()
                        prediction = model.features(inputs)@model.readout
                        results.append({"condition": condition["name"], "data_seed": seed,
                            "arm": name, "mse": float((prediction-target).square().mean()),
                            "mse_by_output": (prediction-target).square().mean(0).tolist(),
                            "oracle_mse": float((oracle-target).square().mean()),
                            "max_absolute_prediction_minus_marked_observation": float((prediction-oracle).abs().max()),
                            "max_observation_magnitude": float(inputs[..., 0].abs().max()),
                            "forward_seconds_shared_cpu": time.perf_counter()-start})
    finally:
        torch.autograd.grad, torch.autograd.backward = old_grad, old_backward
        benchmark.contact = old_contact
    scoped = [r for r in results if r["arm"] == "programmed_weights" and r["condition"] != "below_declared_dt"]
    checks = {"target_gradients_not_called": True,
        "same_parameter_count": {v["parameters"] for v in states.values()} == {218},
        "same_graph_function": models["programmed_weights"].features.__func__ is benchmark.RecallModel.features,
        "declared_profile_copies_marked_observations": max(r["max_absolute_prediction_minus_marked_observation"] for r in scoped)
             <= config["checks"]["within_dt_domain_prediction_vs_marked_observation_max_abs"]}
    sources = [Path(__file__), config_path, original_path, Path(kernel.__file__), Path(benchmark.__file__)]
    report = {"schema": "hcsn-programmed-memory-v1", "scope": __doc__, "protocol": config,
        "completed": len(results) == 54, "status": "pass" if all(checks.values()) else "fail", "checks": checks,
        "construction_seconds_shared_cpu": construction_seconds, "gradient_updates": 0,
        "labeled_fit_calls": 0, "candidate_selection_calls": 0, "torch": torch.__version__,
        "states": states, "results": results,
        "sources": {str(p.relative_to(HERE.parents[1])): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}}
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"status": report["status"], "completed": report["completed"], "checks": checks}))
    if report["status"] != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
