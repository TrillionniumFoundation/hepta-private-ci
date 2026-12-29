"""Train the preregistered 98-parameter actor without reading a DP oracle."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import time
import traceback

import numpy as np
from scipy.special import expit

from .policy_residual import PolicyBatch, Profile, symmetric_gradient, symmetric_policy


def contexts(grid):
    return [Profile(budget=b, deadline_probability=d, service_cost=c)
            for b, d, c in itertools.product(grid["budget"], grid["deadline_probability"], grid["service_cost"])]


def features(profiles):
    return np.array([[(p.budget-1)/.75, (p.deadline_probability-.5)/.25, (p.service_cost-.1)/.1] for p in profiles])


def initialize(seed):
    rng = np.random.default_rng(seed)
    return {"w1": rng.normal(0, .15, (3, 16)), "b1": np.zeros(16),
            "w2": rng.normal(0, .15, (16, 2)), "b2": np.array([-2.2, 1.5])}


def forward(weights, inputs):
    hidden = np.tanh(inputs@weights["w1"]+weights["b1"])
    sigmoid = expit(hidden@weights["w2"]+weights["b2"]); s, t = sigmoid.T
    uv = np.column_stack((s/4, (1-s)*t))
    return symmetric_policy(uv), (hidden, sigmoid)


def objective(weights, inputs, model):
    q, (hidden, sigmoid) = forward(weights, inputs); result = model.evaluate(q)
    derivative = symmetric_gradient(result["gradient"]); s, t = sigmoid.T
    logits = -np.column_stack(((derivative[:, 0]/4-derivative[:, 1]*t)*s*(1-s),
                              derivative[:, 1]*(1-s)*t*(1-t)))/len(inputs)
    hidden_gradient = (logits@weights["w2"].T)*(1-hidden*hidden)
    gradients = {"w1": inputs.T@hidden_gradient, "b1": hidden_gradient.sum(axis=0),
                 "w2": hidden.T@logits, "b2": logits.sum(axis=0)}
    return -float(result["value"].mean()), gradients, result


def backprop_check(inputs, model):
    weights = initialize(291201); _, gradient, _ = objective(weights, inputs, model)
    rng = np.random.default_rng(29122902); errors = []
    for _ in range(12):
        direction = {name: rng.normal(size=a.shape) for name, a in weights.items()}
        norm = np.sqrt(sum(np.sum(a*a) for a in direction.values()))
        direction = {name: a/norm for name, a in direction.items()}; step = 2e-6
        plus = {name: a+step*direction[name] for name, a in weights.items()}
        minus = {name: a-step*direction[name] for name, a in weights.items()}
        fd = (objective(plus, inputs, model)[0]-objective(minus, inputs, model)[0])/(2*step)
        exact = sum(np.sum(gradient[name]*direction[name]) for name in weights)
        errors.append(abs(fd-exact))
    assert max(errors) < 2e-8
    return {"parameter_directions": 12, "max_directional_derivative_error": max(errors)}


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(); args.output_dir.mkdir(parents=True, exist_ok=False); source = Path(__file__).parent
    protocol_bytes = (source/"PRE_RUN_PROTOCOL.json").read_bytes(); protocol = json.loads(protocol_bytes)
    freeze = json.loads((source/"SOURCE_FREEZE.json").read_text())
    for name, record in freeze["files"].items():
        assert hashlib.sha256((source/name).read_bytes()).hexdigest() == record["sha256"]
    profiles = contexts(protocol["train_cartesian"]); inputs = features(profiles); model = PolicyBatch(profiles)
    report = {"schema": "hepta.residual-controller-training.v1", "all_passed": False,
        "protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(), "oracle_reads": 0,
        "contexts": len(profiles), "seeds": [], "trained_parameters": 98,
        "source_freeze_sha256": hashlib.sha256((source/"SOURCE_FREEZE.json").read_bytes()).hexdigest()}
    started = time.perf_counter()
    try:
        report["backprop_check"] = backprop_check(inputs, model)
        for seed in protocol["seeds"]:
            row = {"seed": seed, "completed": False}; weights = initialize(seed)
            np.savez_compressed(args.output_dir/f"initial_{seed}.npz", **weights)
            first = {name: np.zeros_like(a) for name, a in weights.items()}; second = {name: a.copy() for name, a in first.items()}
            curve = []
            try:
                for step in range(protocol["training"]["steps"]+1):
                    loss, gradient, result = objective(weights, inputs, model)
                    norm = float(np.sqrt(sum(np.sum(a*a) for a in gradient.values())))
                    curve.append((step, loss, result["gap"].mean(), result["gap"].max(), norm,
                                  result["root_residual"].max(), result["late_residual"].max()))
                    if not np.isfinite(curve[-1]).all():
                        raise ArithmeticError("nonfinite training state")
                    if step == protocol["training"]["steps"]:
                        break
                    scale = min(1.0, 5/max(norm, 1e-30))
                    for name in weights:
                        grad = gradient[name]*scale
                        first[name] = .9*first[name]+.1*grad; second[name] = .999*second[name]+.001*grad*grad
                        weights[name] -= .01*(first[name]/(1-.9**(step+1)))/(np.sqrt(second[name]/(1-.999**(step+1)))+1e-8)
                weight_path = args.output_dir/f"final_{seed}.npz"; np.savez_compressed(weight_path, **weights)
                row.update({"completed": True, "weight_file": weight_path.name,
                    "weight_sha256": hashlib.sha256(weight_path.read_bytes()).hexdigest(),
                    "initial_mean_value": -curve[0][1], "final_mean_value": -curve[-1][1],
                    "final_train_max_gap": curve[-1][3]})
            except Exception:
                row["failure"] = traceback.format_exc()
            finally:
                np.savez_compressed(args.output_dir/f"curve_{seed}.npz", curve=np.array(curve))
                report["seeds"].append(row)
        report["all_passed"] = all(row["completed"] for row in report["seeds"])
    except Exception:
        report["failure"] = traceback.format_exc()
        raise
    finally:
        report["elapsed_seconds"] = time.perf_counter()-started
        (args.output_dir/"TRAINING.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps(report), flush=True)
    if not report["all_passed"]:
        raise ArithmeticError("one or more training seeds failed; all traces retained")


if __name__ == "__main__":
    main()
