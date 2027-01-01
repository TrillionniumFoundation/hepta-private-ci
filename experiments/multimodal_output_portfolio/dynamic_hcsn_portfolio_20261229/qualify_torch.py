"""Validate the real HCSN graph and isolate allocation-only training."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import time
import traceback

import numpy as np
import scipy
from scipy.linalg import expm
import torch

from oracle import Profile, event_costs, solve, value
from torch_model import DynamicPortfolio, UPSTREAM_SHA256, actual_flow, load_hcsn


def source_hashes():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(Path(__file__).parent.glob("*.py"))}


def scalar(tensor):
    return float(tensor.detach().cpu())


def flow_checks(module):
    rng = np.random.default_rng(292906)
    errors, semigroup_errors = [], []
    generator = np.array([[-.75, .75*.25*.625, .75*9/16],
                          [0., -1.125, .5], [0., 0., 0.]])
    for _ in range(48):
        initial = rng.uniform(.01, .99, 2)
        service = float(rng.uniform(0, 2))
        split = float(rng.uniform(0, 1))
        b, a = (torch.tensor(v, dtype=torch.float64) for v in initial)
        clock = torch.tensor(service, dtype=torch.float64)
        end = actual_flow(module, b, a, clock)
        expected = expm(generator * (.425*service)) @ np.r_[initial, 1.]
        errors.append(float(np.max(np.abs(np.array([scalar(v) for v in end])-expected[:2]))))
        middle = actual_flow(module, b, a, clock*split)
        composed = actual_flow(module, *middle, clock*(1-split))
        semigroup_errors.append(max(abs(scalar(v-w)) for v, w in zip(end, composed)))
    return dict(cases=48, independent_reference="scipy.linalg.expm of the triangular generator",
        matrix_exponential_max_error=max(errors), semigroup_max_error=max(semigroup_errors),
        passed=max(errors) < 2e-13 and max(semigroup_errors) < 2e-13)


def graph_checks(module):
    rng = np.random.default_rng(292907)
    records = []
    for budget in (.25, 1., 2.):
        for hazard, eta in ((.1, 0.), (.25, 1e-12), (.25, 1e-8), (.25, 2.), (.9, 8.)):
            p = Profile(budget, hazard, eta)
            logits = torch.tensor(rng.normal(size=5), dtype=torch.float64)
            model = DynamicPortfolio(module, p, logits)
            output = model()
            derivative = torch.autograd.grad(output["objective"], model.logits)[0].detach().numpy()
            expected_costs, _ = event_costs(output["early_shares"][:4].detach().numpy(), p)
            cost_error = float(np.max(np.abs(output["event_costs"].detach().numpy()-expected_costs)))
            numerical = []
            for coordinate in range(5):
                perturb = np.zeros(5); perturb[coordinate] = 2e-4
                def objective(raw):
                    weights = np.exp(raw - raw.max())
                    weights /= weights.sum()
                    return value(weights[:4], p)
                raw = logits.numpy()
                numerical.append((objective(raw-2*perturb)-8*objective(raw-perturb)
                    +8*objective(raw+perturb)-objective(raw+2*perturb))/(12*2e-4))
            derivative_error = float(np.max(np.abs(derivative-np.array(numerical))))
            spending = output["spent_continued"].detach().numpy()
            budget_error = float(np.max(np.abs(spending-budget)))
            share_sum_error = abs(scalar(output["early_shares"].sum())-1)
            ready_error = max(scalar((output[key]-4/9).abs().max())
                              for key in ("early_a", "final_a"))
            physical_range = bool(all((output[key]>=-1e-14).all() and (output[key]<=1+1e-14).all()
                              for key in ("early_a", "early_b", "final_a", "final_b")))
            records.append(dict(budget=budget, hazard=hazard, eta=eta,
                event_cost_max_error=cost_error, gradient_max_error=derivative_error,
                gradient_sum_shift_error=abs(float(derivative.sum())),
                logical_budget_max_error=budget_error, simplex_mass_error=share_sum_error,
                ready_equilibrium_error=ready_error, physical_state_in_unit_interval=physical_range,
                trainable_names=[name for name, _ in model.named_parameters()],
                passed=bool(cost_error < 2e-12 and derivative_error < 2e-8 and budget_error < 2e-14
                    and share_sum_error < 2e-14 and ready_error < 2e-14 and physical_range
                    and abs(float(derivative.sum())) < 2e-12)))
    return records


def train_case(module, p, seed):
    generator = torch.Generator(device="cpu").manual_seed(seed)
    model = DynamicPortfolio(module, p, .8*torch.randn(5, generator=generator, dtype=torch.float64))
    if [name for name, _ in model.named_parameters()] != ["logits"]:
        raise AssertionError("only allocation logits may train")
    frozen = {name: tensor.detach().clone() for name, tensor in model.named_buffers()}
    initial_logits = model.logits.detach().clone()
    initial = model()
    initial_value = scalar(initial["objective"])
    initial_shares = initial["early_shares"].detach().tolist()
    started = time.perf_counter()
    trajectory = []
    optimizer = torch.optim.Adam([model.logits], lr=.05)
    for step in range(301):
        output = model()
        if step % 50 == 0:
            trajectory.append(dict(phase="adam", step=step, cost=scalar(output["objective"]),
                shares=output["early_shares"].detach().tolist()))
        if step == 300:
            break
        optimizer.zero_grad(set_to_none=True)
        output["objective"].backward()
        if model.logits.grad is None or not torch.isfinite(model.logits.grad).all():
            raise FloatingPointError("allocator gradient is nonfinite")
        optimizer.step()
    optimizer = torch.optim.LBFGS([model.logits], lr=1., max_iter=80, max_eval=100,
        tolerance_grad=1e-11, tolerance_change=1e-14, line_search_fn="strong_wolfe")
    closure_costs = []
    def closure():
        optimizer.zero_grad(set_to_none=True)
        objective = model()["objective"]
        objective.backward()
        if not torch.isfinite(model.logits.grad).all():
            raise FloatingPointError("allocator refinement gradient is nonfinite")
        closure_costs.append(scalar(objective))
        return objective
    optimizer.step(closure)
    final = model()
    final_gradient = torch.autograd.grad(final["objective"], model.logits)[0]
    optimum = solve(p)
    shares = final["early_shares"].detach().numpy()
    share_error = float(np.max(np.abs(shares-np.array(optimum["early_allocation"]))))
    root_gap = scalar(final["objective"])-optimum["optimum"]
    unchanged = all(torch.equal(tensor, frozen[name]) for name, tensor in model.named_buffers())
    wait = model.rollout(torch.tensor([0., 0., 0., 0., 1.], dtype=torch.float64))
    blind_share = optimum["blind_early_per_modality"]
    blind_b, _ = actual_flow(module, model.initial_boundary, model.initial_ready,
        torch.full((4,), p.budget*blind_share, dtype=torch.float64))
    blind_prediction = (blind_b-.25)/model.normalizer
    blind_costs = ((blind_prediction[None, :]-model.target)**2).sum(1)
    wait_error = abs(scalar(wait["objective"])-optimum["wait_all_cost"])
    blind_error = scalar((blind_costs-.75).abs().max())
    passed = bool(unchanged and -2e-12 <= root_gap < 2e-9 and share_error < 2e-5
        and wait_error < 2e-12 and blind_error < 2e-12
        and scalar(final["objective"]) < initial_value
        and scalar((model.logits-initial_logits).abs().max()) > 0
        and scalar(final_gradient.abs().max()) < 2e-6)
    return dict(budget=p.budget, hazard=p.hazard, eta=p.eta, seed=seed, passed=passed,
        initial_cost=initial_value, final_cost=scalar(final["objective"]),
        initial_shares=initial_shares, final_shares=shares.tolist(),
        oracle=optimum, root_optimality_gap=root_gap, share_max_abs_error=share_error,
        final_gradient_max_abs=scalar(final_gradient.abs().max()),
        all_physical_buffers_unchanged=unchanged, trainable_parameters=5,
        trainable_names=["logits"], adam_steps=300,
        lbfgs_function_evaluations=len(closure_costs), lbfgs_closure_costs=closure_costs,
        trajectory=trajectory, actual_wait_baseline_error=wait_error,
        actual_blind_baseline_error=blind_error,
        elapsed_seconds=time.perf_counter()-started)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    result = dict(schema="hepta.dynamic-hcsn-allocator-qualification.v1", passed=False,
        source_sha256=source_hashes(), upstream_sha256=UPSTREAM_SHA256,
        environment=dict(python=platform.python_version(), numpy=np.__version__,
            scipy=scipy.__version__, torch=torch.__version__, device="cpu", dtype="float64"),
        protocol=dict(adam_steps=300, adam_learning_rate=.05,
            lbfgs_max_iter=80, lbfgs_max_eval=100, lbfgs_line_search="strong_wolfe",
            seeds=[29291, 29292, 29293], full_event_expectation=True,
            minibatch_sampling=False, early_target_or_deadline_observed=False,
            recourse="proved deterministic allocation to revealed target",
            body_initial_state_readout_and_task_scale_trainable=False),
        limitations=["Logical service budget is not measured hardware cost.",
            "Known exogenous law and declared feature quality; no natural-media claim.",
            "The exact oracle is only used after optimization.",
            "Fixed two-stage entropic model, not arbitrary NDU or high-dimensional global optimization."])
    try:
        torch.set_num_threads(2)
        torch.use_deterministic_algorithms(True)
        module = load_hcsn(args.repo)
        result["actual_flow"] = flow_checks(module)
        result["actual_graph"] = graph_checks(module)
        result["training"] = []
        for hazard, eta in ((.1, 0.), (.1, 2.), (.25, 2.), (.5, 8.)):
            for seed in (29291, 29292, 29293):
                record = train_case(module, Profile(1., hazard, eta), seed)
                result["training"].append(record)
                print(json.dumps(dict(event="allocator_training", hazard=hazard, eta=eta,
                    seed=seed, gap=record["root_optimality_gap"], passed=record["passed"])), flush=True)
        result["passed"] = (result["actual_flow"]["passed"]
            and all(r["passed"] for r in result["actual_graph"])
            and all(r["passed"] for r in result["training"]))
    except Exception:
        result["failure"] = traceback.format_exc()
        raise
    finally:
        result["elapsed_seconds"] = time.perf_counter()-started
        (output/"ACTUAL_HCSN_QUALIFICATION.json").write_text(
            json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps(dict(passed=result["passed"], elapsed_seconds=result["elapsed_seconds"])))
    if not result["passed"]:
        raise AssertionError("actual HCSN qualification failed; keep every result")


if __name__ == "__main__":
    main()
