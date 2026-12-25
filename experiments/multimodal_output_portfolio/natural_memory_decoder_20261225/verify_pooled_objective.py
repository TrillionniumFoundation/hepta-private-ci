"""Synthetic qualification draft; no media or scientific model is loaded."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import time
import traceback
import torch
from pooled_objective import aggregate

ETA = 4.
STEPS = (2e-5, 1e-5)


def fixture(theta, *, ablation=None):
    """Three visible contexts, root3 x child2 outcomes; shared policy/payoff theta."""
    moments, logs, rewards = [], [], []
    for i, (x0, x1) in enumerate(((-1., .25), (.5, -.75), (1., .5))):
        logits = torch.stack((theta[0]*x0+theta[1], theta[2]*x1-theta[0], theta[3]*x0+theta[4]))
        log_root = torch.log_softmax(logits, dim=0)
        terms, context_logs, context_rewards = [], [], []
        for a in range(3):
            state = torch.tanh(theta[2]*x0+theta[3]*(a-1)+theta[1])
            child_logits = torch.stack((theta[0]*state+theta[4]*a, theta[1]-theta[3]*state))
            log_child = torch.log_softmax(child_logits, dim=0)
            for b in range(2):
                log_probability = log_root[a]+log_child[b]
                reward = (.4+.2*torch.tanh(theta[4]+theta[2]*x1+.2*(a-1)+.3*b+.4*state)
                          -.02*a-.01*b+.2*(i-1))
                context_logs.append(log_probability)
                context_rewards.append(reward)
                lp = log_probability.detach() if ablation == "omit_policy" else log_probability
                rw = reward.detach() if ablation == "omit_payoff" else reward
                terms.append(lp-ETA*rw)
        moments.append(torch.logsumexp(torch.stack(terms), dim=0))
        logs.append(torch.stack(context_logs))
        rewards.append(torch.stack(context_rewards))
    return tuple(moments), torch.stack(logs), torch.stack(rewards)


def value(theta):
    return float(aggregate(fixture(theta)[0], eta=ETA).loss)


def complete_gradient():
    initial = torch.tensor([.2, -.35, .15, .4, -.1], dtype=torch.float64)
    theta = initial.clone().requires_grad_(True)
    moments, logs, rewards = fixture(theta)
    result = aggregate(moments, eta=ETA)
    gradient, = torch.autograd.grad(result.loss, theta, retain_graph=True)
    flat_loss = torch.logsumexp((logs-ETA*rewards).reshape(-1), dim=0)/ETA-math.log(3)/ETA
    flat_gradient, = torch.autograd.grad(flat_loss, theta, retain_graph=True)
    assert abs(float(result.loss-flat_loss)) < 2e-14
    assert float(torch.max(torch.abs(gradient-flat_gradient))) < 2e-13
    # Independently assemble the first-order policy+payoff VJP over all18 atoms.
    atom_weights = torch.softmax((logs-ETA*rewards).reshape(-1), dim=0).detach()
    policy_bar, reward_bar = torch.zeros_like(theta), torch.zeros_like(theta)
    for j, (logp, reward) in enumerate(zip(logs.reshape(-1), rewards.reshape(-1))):
        dp, = torch.autograd.grad(logp, theta, retain_graph=True)
        dr, = torch.autograd.grad(reward, theta, retain_graph=True)
        policy_bar += atom_weights[j]*dp/ETA
        reward_bar -= atom_weights[j]*dr
    assert float(torch.max(torch.abs(policy_bar+reward_bar-gradient))) < 2e-13
    assert float(policy_bar.norm()) > 1e-7 and float(reward_bar.norm()) > 1e-7
    assert float(result.mean_conditional_ce-result.pooled_ce) > 1e-5
    assert float(result.weights.max()-result.weights.min()) > .05
    weight_gradient, = torch.autograd.grad(result.weights[0], theta)
    assert result.weights.requires_grad and float(weight_gradient.norm()) > 1e-7
    directions = [torch.eye(5, dtype=torch.float64)[j] for j in range(5)]
    joint = torch.tensor([1., -2., 3., -.5, .7], dtype=torch.float64)
    directions.append(joint/joint.norm())
    rows = []
    for j, direction in enumerate(directions):
        analytic = float(torch.dot(gradient, direction))
        for h in STEPS:
            numeric = (value(initial+h*direction)-value(initial-h*direction))/(2*h)
            error = abs(analytic-numeric)/(1+abs(analytic)+abs(numeric))
            assert error < 2e-8
            rows.append({"direction": j, "h": h, "analytic": analytic, "numeric": numeric,
                         "scaled_error": error})
    negative = []
    for name in ("omit_policy", "omit_payoff"):
        other = initial.clone().requires_grad_(True)
        changed = aggregate(fixture(other, ablation=name)[0], eta=ETA)
        wrong, = torch.autograd.grad(changed.loss, other)
        error = float((wrong-gradient).norm())
        assert error > 1e-7
        negative.append({"omission": name, "gradient_error_norm": error})
    return {"pooled_ce": float(result.pooled_ce), "mean_conditional_ce": float(result.mean_conditional_ce),
            "conditional_ce": result.conditional_ce.tolist(), "context_risk_weights": result.weights.tolist(),
            "complete_gradient": gradient.tolist(), "policy_component": policy_bar.tolist(),
            "payoff_component": reward_bar.tolist(), "comparisons": rows, "omission_negatives": negative,
            "flat18_atom_gradient_max_error": float(torch.max(torch.abs(gradient-flat_gradient))),
            "returned_weights_differentiable": True}


def mean_counterexample():
    theta = torch.tensor(0., dtype=torch.float64, requires_grad=True)
    result = aggregate((-ETA*theta, -ETA*(1-2*theta)), eta=ETA)
    pooled_gradient, = torch.autograd.grad(result.loss, theta, retain_graph=True)
    mean_gradient, = torch.autograd.grad(-result.mean_conditional_ce, theta)
    expected = (-1+2*math.exp(-4))/(1+math.exp(-4))
    assert abs(float(pooled_gradient)-expected) < 2e-15
    assert float(pooled_gradient) < -.9 and float(mean_gradient) == .5
    assert float(result.pooled_ce) < float(result.mean_conditional_ce)
    equal = aggregate(tuple(torch.tensor(.7, dtype=torch.float64) for _ in range(3)))
    assert abs(float(equal.pooled_ce-equal.mean_conditional_ce)) < 2e-15
    return {"deterministic_rewards": ["theta", "1-2*theta"], "theta": 0.,
            "pooled_loss_gradient": float(pooled_gradient), "mean_conditional_loss_gradient": float(mean_gradient),
            "pooled_ce": float(result.pooled_ce), "mean_conditional_ce": float(result.mean_conditional_ce),
            "opposite_improvement_directions": True, "jensen_equality_when_contexts_equal": True}


def rejection_checks():
    scalar = torch.tensor(0., dtype=torch.float64)
    cases = {"empty": lambda: aggregate(()), "list_instead_of_tuple": lambda: aggregate([scalar]),
             "float32": lambda: aggregate((scalar.float(),)),
             "vector": lambda: aggregate((scalar.reshape(1),)),
             "nonfinite": lambda: aggregate((torch.tensor(float("nan"), dtype=torch.float64),)),
             "zero_eta": lambda: aggregate((scalar,), eta=0),
             "learned_eta": lambda: aggregate((scalar,), eta=torch.tensor(4., dtype=torch.float64)),
             "context_weight_underflow": lambda: aggregate((scalar, torch.tensor(-1000., dtype=torch.float64)))}
    passed = []
    for name, invoke in cases.items():
        try:
            invoke()
        except (ValueError, TypeError, FloatingPointError):
            passed.append(name)
        else:
            raise AssertionError("invalid aggregate input accepted: "+name)
    return passed


def run_checks():
    return {"complete_gradient": complete_gradient(), "mean_counterexample": mean_counterexample(),
            "rejections": rejection_checks(), "contexts": 3, "joint_atoms": 18,
            "central_comparisons": 12, "private_media_read": False, "model_training_updates": 0}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    root, started = Path(__file__).resolve().parent, time.perf_counter()
    names = ("pooled_objective.py", "verify_pooled_objective.py", "POOLED_OBJECTIVE_ZH.md")
    sources = {n: hashlib.sha256((root/n).read_bytes()).hexdigest() for n in names}
    result = {"schema": "hepta.natural-memory.pooled-synthetic-qualification.v1",
              "status": "running", "source_sha256": sources, "torch_version": torch.__version__}
    try:
        result.update(run_checks(), status="passed")
    except Exception as error:
        result.update(status="failed", error=repr(error), traceback=traceback.format_exc())
        raise
    finally:
        result["wall_seconds"] = time.perf_counter()-started
        (args.output/"qualification.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
        print(json.dumps(result, indent=2, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
