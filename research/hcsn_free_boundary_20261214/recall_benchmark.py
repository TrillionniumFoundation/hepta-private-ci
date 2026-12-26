"""Predeclared independent recall; gated recurrence, not an exact neural ODE."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
import torch
from torch import nn
from torch.nn import functional as functional

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
KERNEL = ROOT / "tools/hcsn/native_contact_20261213/tensor_kernel.py"
sys.path.insert(0, str(KERNEL.parent))
import tensor_kernel as contact


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def datasets(seed, config):
    result = {}
    for offset, name in enumerate(("train", "test", "long", "noise")):
        rng = np.random.default_rng(seed + 10000 * (offset + 1))
        rows = config["training_rows"] if name == "train" else config["evaluation_rows"]
        length = config["long_evaluation_length"] if name == "long" else config["training_length"]
        values = rng.uniform(-1, 1, (rows, length))
        indices = np.stack((rng.integers(0, length // 4, rows),
                            rng.integers(length // 2, 3 * length // 4, rows)), -1)
        target = values[np.arange(rows)[:, None], indices]
        marks = np.zeros_like(values)
        marks[np.arange(rows)[:, None], indices] = 1
        noise = config["noisy_evaluation_noise"] if name == "noise" else config["training_observation_noise"]
        observed = values + noise * rng.normal(size=values.shape)
        intervals = rng.uniform(*config["interval_range"], size=values.shape)
        if name == "long":
            intervals *= config["long_evaluation_interval_multiplier"]
        result[name] = (torch.tensor(np.stack((observed, marks, intervals), -1)), torch.tensor(target))
    return result


class RecallModel(nn.Module):
    def __init__(self, arm, config):
        super().__init__()
        self.arm, self.ridge = arm, arm.endswith("_ridge")
        self.units = config["gru_hidden_units"] if arm == "gru_bp" else config["hidden_units"]
        d = self.units
        if arm == "gru_bp":
            self.gru = nn.GRUCell(3, d)
        else:
            self.drive, self.rate = nn.Linear(d + 2, d), nn.Linear(d + 2, d)
            self.channel_weights = nn.Parameter(torch.tensor([[1., -1.]]).expand(d, 2).clone())
            self.physical_q = nn.Parameter(torch.zeros(d))
            self.register_buffer("base_physical", (torch.tensor(contact.LOWER) + torch.tensor(contact.UPPER)) / 2)
            self.register_buffer("base_boundary", contact._model(self.base_physical)[0].detach())
            physical = self.base_physical.detach().clone().requires_grad_()
            slope = torch.autograd.grad(torch.log(contact._model(physical)[0]), physical)[0][6] * .0004
            self.register_buffer("linear_boundary_slope", slope.detach())
            with torch.no_grad():
                self.rate.bias.fill_(-1.5)
        weights = torch.randn(d + 1, 2) * .1
        if self.ridge:
            self.register_buffer("readout", weights)
        else:
            self.readout = nn.Parameter(weights)

    def features(self, inputs):
        h = inputs.new_zeros(inputs.shape[0], self.units)
        if self.arm == "gru_bp":
            for sample in inputs.unbind(1):
                h = self.gru(sample, h)
        else:
            physical = self.base_physical.expand(self.units, 8).clone()
            physical[:, 6] = .035 + .0004 * torch.tanh(self.physical_q)
            model = contact._model(physical)
            boundary, _, recovery, infinity = model[:4]
            offset = (torch.log(boundary / self.base_boundary) if "_endogenous_" in self.arm
                      else self.linear_boundary_slope * torch.tanh(self.physical_q))
            delta, tax, coupon, maturity = model[12:16]
            kappa = ((1-tax)*coupon + model[9] - recovery/maturity - delta*boundary) / (model[7]*boundary)
            risk_zero = 1 - recovery/infinity
            for sample in inputs.unbind(1):
                context = torch.cat((sample[:, :2], h), -1)
                margin = .07 * torch.tanh(self.drive(context)) - offset
                if self.arm.startswith("financial"):
                    values = contact._channels(model, margin)
                    call, risk = values[..., 2], values[..., 3]
                else:
                    call = kappa * torch.clamp_min(margin, 0).square()
                    risk = 1 - recovery/infinity * torch.exp(margin)
                channels = torch.stack((call / .02, (risk-risk_zero) / .06), -1)
                candidate = torch.tanh((channels*self.channel_weights).sum(-1))
                fraction = -torch.expm1(-sample[:, 2:3]*functional.softplus(self.rate(context)))
                h = h + fraction*(candidate-h)
        return torch.cat((h, torch.ones_like(h[:, :1])), -1)


def ridge_head(h, y, strength):
    return torch.linalg.solve(h.T@h + strength*torch.eye(h.shape[1], dtype=h.dtype), h.T@y)


def packed_state(model):
    state = {name: {"shape": list(v.shape), "values": v.detach().reshape(-1).tolist()}
             for name, v in model.state_dict().items()}
    payload = json.dumps(state, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return state, hashlib.sha256(payload).hexdigest()


def run_one(seed, arm, mode, config, data):
    setup_start = time.perf_counter()
    torch.manual_seed(seed)
    model = RecallModel(arm, config)
    _, initial_hash = packed_state(model)
    optimizer = torch.optim.Adam(model.parameters(), lr=config["learning_rate"])
    setup_seconds = time.perf_counter()-setup_start
    inputs, targets = data["train"]
    strength, n = config["ridge_lambda_squared_sum"], inputs.shape[0]
    steps = config["equal_step_budget"] if mode == "steps" else config["wall_mode_max_steps"]
    start = time.perf_counter()
    clipped, losses, gradient_counts = 0, [], []
    failure, completed = None, 0
    try:
        for step in range(steps):
            optimizer.zero_grad(set_to_none=True)
            h = model.features(inputs)
            if model.ridge:
                with torch.no_grad():
                    model.readout.copy_(ridge_head(h.detach(), targets, strength))
            residual = h@model.readout-targets
            loss = (residual.square().sum()+strength*model.readout.square().sum())/n
            if not torch.isfinite(loss):
                raise ArithmeticError("nonfinite objective")
            loss.backward()
            gradients = [p.grad for p in model.parameters() if p.grad is not None]
            if not all(bool(torch.isfinite(g).all()) for g in gradients):
                raise ArithmeticError("nonfinite gradient")
            gradient_counts.append(sum(g.numel() for g in gradients))
            norm = nn.utils.clip_grad_norm_(model.parameters(), config["gradient_norm_limit"])
            clipped += int(norm > config["gradient_norm_limit"])
            optimizer.step()
            completed += 1
            if step == 0 or (step+1) % 25 == 0:
                losses.append({"completed_update": step+1, "pre_update_objective": float(loss.detach())})
            if mode == "wall" and time.perf_counter()-start >= config["equal_wall_budget_seconds"]:
                break
        with torch.no_grad():
            h = model.features(inputs)
            if model.ridge:
                model.readout.copy_(ridge_head(h, targets, strength))
            residual = h@model.readout-targets
            final_objective = float((residual.square().sum()+strength*model.readout.square().sum())/n)
            stationarity = float((h.T@residual+strength*model.readout).abs().max())
    except (ValueError, ArithmeticError, RuntimeError) as error:
        failure = {"type": type(error).__name__, "message": str(error)}
        final_objective, stationarity = None, None
    train_seconds = time.perf_counter()-start
    metrics, evaluation_start = {}, time.perf_counter()
    if failure is None:
        with torch.no_grad():
            for name, (x, y) in data.items():
                prediction = model.features(x)@model.readout
                error = prediction-y
                metrics[name] = {"mse": float(error.square().mean()),
                    "mse_by_output": error.square().mean(0).tolist(), "mae": float(error.abs().mean()),
                    "sign_agreement": float(((prediction >= 0) == (y >= 0)).double().mean())}
    evaluation_seconds = time.perf_counter()-evaluation_start
    state, state_hash = packed_state(model)
    independent = sum(p.numel() for p in model.parameters())
    derived = model.readout.numel() if model.ridge else 0
    return {"seed": seed, "arm": arm, "budget": mode, "completed_updates": completed,
        "setup_seconds": setup_seconds, "training_seconds": train_seconds, "evaluation_seconds": evaluation_seconds,
        "wall_budget_overshoot_seconds": max(0, train_seconds-config["equal_wall_budget_seconds"]) if mode == "wall" else None,
        "independent_optimized_parameters": independent, "derived_parameters": derived,
        "total_parameters": independent+derived, "gradient_parameters_min": min(gradient_counts, default=0),
        "gradient_parameters_max": max(gradient_counts, default=0), "gradient_clipping_count": clipped,
        "failure": failure, "final_objective": final_objective, "readout_stationarity_max": stationarity,
        "loss_samples": losses, "metrics": metrics, "initial_state_sha256": initial_hash,
        "final_state_sha256": state_hash, "final_state": state}


def validation(config):
    data = datasets(config["seeds"][0], config)
    torch.manual_seed(config["seeds"][0])
    model = RecallModel("financial_endogenous_ridge", config)
    x, y = (v[:9] for v in data["train"])
    h = model.features(x)
    w = ridge_head(h, y, config["ridge_lambda_squared_sum"])
    def objective(w):
        return ((h@w-y).square().sum()+config["ridge_lambda_squared_sum"]*w.square().sum())/len(y)
    full = torch.autograd.grad(objective(w), tuple(model.parameters()), retain_graph=True)
    envelope = torch.autograd.grad(objective(w.detach()), tuple(model.parameters()))
    error = max(float(((a-b).abs()/(1+b.abs())).max()) for a,b in zip(full, envelope))
    initial_hashes = []
    for arm in config["arms"][:5]:
        torch.manual_seed(config["seeds"][0])
        initial_hashes.append(packed_state(RecallModel(arm, config))[1])
    checks = {"kernel_identity": digest(KERNEL) == "46299907b5e98541b8763048ef8c10fcb6e50cbe32c8e4f6444c1ba9ddc3b8d3",
        "recurrence_ridge_envelope_gradient": error < 1e-10,
        "matched_initial_state": len(set(initial_hashes)) == 1,
        "independent_train_test_arrays": not torch.equal(data["train"][0], data["test"][0][:len(data["train"][0])]),
        "two_marked_values": all(bool((v[0][..., 1].sum(1) == 2).all()) for v in data.values())}
    return {"checks": checks, "status": "pass" if all(checks.values()) else "fail",
            "envelope_gradient_max_scaled_error": error}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("evidence output must be new")
    config_path = HERE / "recall_protocol.json"
    config = json.loads(config_path.read_text())
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(config["torch_threads"])
    torch.use_deterministic_algorithms(True)
    receipt = {"protocol": config, "validation": validation(config), "torch": torch.__version__,
        "numpy": np.__version__, "sources": {str(p.relative_to(ROOT)): digest(p)
          for p in [Path(__file__).resolve(), config_path, KERNEL]}, "runs": []}
    if receipt["validation"]["status"] != "pass":
        args.output.write_text(json.dumps(receipt, indent=2, allow_nan=False)+"\n")
        raise SystemExit("mechanism checks failed")
    if not args.validate_only:
        for index, seed in enumerate(config["seeds"]):
            data = datasets(seed, config)
            arms = config["arms"][index:]+config["arms"][:index]
            for mode in ("steps", "wall"):
                for arm in arms:
                    record = run_one(seed, arm, mode, config, data)
                    receipt["runs"].append(record)
                    args.output.write_text(json.dumps(receipt, indent=2, allow_nan=False)+"\n")
                    print(json.dumps({k:record[k] for k in ["seed", "arm", "budget", "completed_updates", "training_seconds", "failure", "metrics"]}), flush=True)
    receipt["completed"] = len(receipt["runs"]) == len(config["seeds"])*len(config["arms"])*2
    args.output.write_text(json.dumps(receipt, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"validation": receipt["validation"], "runs": len(receipt["runs"]), "completed": receipt["completed"]}), flush=True)


if __name__ == "__main__":
    main()
