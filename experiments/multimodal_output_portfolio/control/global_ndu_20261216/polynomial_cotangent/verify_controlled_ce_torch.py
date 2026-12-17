#!/usr/bin/env python3
"""Finite law and complete neural-graph engineering; no model training."""
import argparse
from decimal import Decimal as D, getcontext
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
import platform
import time
import traceback

import numpy as np
import torch

import controlled_ce as ce
from polynomial_cotangent import polynomial_mean_cotangents

getcontext().prec = 80
ROOT = Path(__file__).resolve().parent
RESET = ROOT.parent.parent / "renewal/torch_adapter_20261216/adapter.py"
F64 = torch.float64


def need(condition, message):
    if not condition:
        raise AssertionError(message)


def close(actual, expected, tolerance=3e-12):
    a, b = np.asarray(actual, dtype="float64"), np.asarray(expected, dtype="float64")
    need(a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all(), "shape/finite")
    error = float(np.max(np.abs(a - b))) if a.size else 0.
    need(error <= tolerance, f"numerical discrepancy {error}")
    return error


def reference(p, beta, degree):
    eta, a, midpoint = D(".7"), D(".15"), D(".5")
    t = eta / 2
    c = (t.exp() + (-t).exp()) / 2
    z0 = (-eta * (a - midpoint)).exp() / c - 1
    z1 = (-eta * (a + beta - midpoint)).exp() / c - 1
    mean = (1 - p) * z0 + p * z1
    coefficients = [midpoint - c.ln() / eta] + [
        D((-1) ** k) / (eta * k) for k in range(1, degree + 1)
    ]
    value = coefficients[0] + sum(coefficients[k] * mean ** k for k in range(1, degree + 1))
    slope = sum(D(k) * coefficients[k] * mean ** (k - 1) for k in range(1, degree + 1))
    gradient = [slope * (z1 - z0), slope * p * (-eta) * (1 + z1)]
    true_ce = -((1 - p) * (-eta * a).exp() + p * (-eta * (a + beta)).exp()).ln() / eta
    return float(value), [float(v) for v in gradient], float(true_ce)


def finite_law():
    cases, max_error = [], 0.
    for probability, beta, degree in itertools.product((".25", ".4"), (".3", ".4"), (1, 2, 4)):
        expected_value = 0.
        expected_gradient = np.zeros(2)
        p = float(probability)
        for bits in itertools.product((0., 1.), repeat=4):
            theta = torch.tensor([p, float(beta)], dtype=F64, requires_grad=True)
            observed = torch.tensor(bits, dtype=F64)
            reward = .15 + theta[1] * observed
            log_density = observed * torch.log(theta[0]) + (1 - observed) * torch.log1p(-theta[0])
            value = ce.controlled_ce_law_value(reward, log_density, .7, (0., 1.), degree)
            gradient, = torch.autograd.grad(value, theta)
            weight = p ** sum(bits) * (1 - p) ** (4 - sum(bits))
            expected_value += weight * value.item()
            expected_gradient += weight * gradient.detach().numpy()
        oracle_value, oracle_gradient, true_ce = reference(D(probability), D(beta), degree)
        error = max(close(expected_value, oracle_value), close(expected_gradient, oracle_gradient))
        max_error = max(max_error, error)
        cases.append(dict(probability=probability, beta=beta, degree=degree, worlds=16,
                          expected_value=expected_value, expected_gradient=expected_gradient.tolist(),
                          oracle_value=oracle_value, oracle_gradient=oracle_gradient,
                          true_ce=true_ce, truncation_error=expected_value-true_ce, max_error=error))
    return dict(cases=cases, max_error=max_error)


def zero_eta_and_payoff():
    reward = torch.tensor([.1, .2, .4, .9], dtype=F64, requires_grad=True)
    density = torch.zeros_like(reward, requires_grad=True)
    value = ce.controlled_ce_law_value(reward, density, 0., (0., 1.), 7)
    dr, dl = torch.autograd.grad(value, (reward, density))
    close(value.item(), .4)
    close(dr.detach().numpy(), np.full(4, .25))
    close(dl.detach().numpy(), reward.detach().numpy() / 4)
    results = []
    for eta in (1e-12, .7, 3.):
        x = reward.detach().clone().requires_grad_(True)
        ok = torch.autograd.gradcheck(
            lambda r: ce.controlled_ce_law_value(r, torch.zeros_like(r), eta, (0., 1.), 2),
            (x,), eps=1e-6, atol=2e-6, rtol=2e-5
        )
        need(ok, "payoff-only gradcheck")
        results.append(dict(eta=eta, gradcheck=True))
    return dict(eta_zero_exact=True, requested_degree_ignored_only_at_eta_zero=True, payoff_gradchecks=results)


def neural_graph():
    spec = importlib.util.spec_from_file_location("_controlled_ce_reset", RESET)
    adapter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(adapter)
    encoder = torch.tensor([[.2, -.15], [.1, .3]], dtype=F64, requires_grad=True)
    offset = torch.tensor([.05, -.08], dtype=F64, requires_grad=True)
    heads = torch.tensor([[.2, .1], [-.1, .3], [.15, -.2], [.25, .05]], dtype=F64, requires_grad=True)
    bias = torch.tensor([-.2, .1, .05, -.1], dtype=F64, requires_grad=True)
    parameters = (encoder, offset, heads, bias)
    h = torch.tanh(torch.tensor([-.4, .7], dtype=F64) @ encoder + offset)
    physical = (.1 * torch.tanh(h[0]), .3 * torch.tanh(h[1]),
                .65 + .03 * torch.sigmoid(h.sum()), .9 + .05 * torch.sigmoid(h[0]),
                .8 + .03 * torch.sigmoid(h[1]))
    samples = adapter.sample_fixed_gap_from_base(
        torch.tensor([-.5, .5, 1.5, 2.5], dtype=F64),
        torch.tensor([.2, .7, 1.5, 2.], dtype=F64), *physical
    )
    need(not samples["gap"].requires_grad and not samples["count"].requires_grad, "sample coordinates detached")
    voltage = physical[3] - samples["gap"]
    features = torch.stack((samples["count"].to(F64), voltage), dim=1)
    qualities = torch.sigmoid(features @ heads.T + bias)
    reward = .55 * qualities.mean(1) + .45 * qualities.prod(1)
    density = adapter.fixed_gap_log_density(samples["count"], samples["gap"], *physical)
    profile = ce.ce_profile(.7, (0., 1.), 3)
    z = torch.expm1(-.7 * (reward - profile["midpoint"]) - profile["log_cosh"])
    kernel = polynomial_mean_cotangents(z.detach().numpy(), profile["coefficients"])
    weights = torch.tensor(kernel["weights"], dtype=F64)
    path = torch.autograd.grad(z, parameters, grad_outputs=weights, retain_graph=True)
    score = adapter.reference.gap_log_density_score(
        samples["count"].numpy(), samples["gap"].numpy(),
        *[v.detach().numpy() for v in physical]
    )["score"]
    physical_weights = np.sum((weights.detach().numpy() * z.detach().numpy())[:, None] * score, axis=0)
    law = torch.autograd.grad(torch.stack(physical), parameters,
                              grad_outputs=torch.tensor(physical_weights, dtype=F64),
                              retain_graph=True, allow_unused=True)
    law = tuple(torch.zeros_like(p) if g is None else g for p, g in zip(parameters, law))
    expected = tuple(a + b for a, b in zip(path, law))
    actual_value = ce.controlled_ce_law_value(reward, density, .7, (0., 1.), 3)
    actual = torch.autograd.grad(actual_value, parameters)
    errors = [close(a.detach().numpy(), b.detach().numpy()) for a, b in zip(actual, expected)]
    law_norm = float(torch.sqrt(sum(v.square().sum() for v in law)))
    need(law_norm > 1e-8, "fixture must expose omitted/duplicated shared score")
    need(all(bool(torch.isfinite(v).all()) for v in actual), "neural parameter gradients finite")
    need(all(bool((v != 0).all()) for v in actual), "all 18 neural parameters must receive gradients")
    flat_gradient = torch.cat([v.reshape(-1) for v in actual])
    return dict(parameters=sum(p.numel() for p in parameters), replicas=4, heads=4,
                nonzero_gradients=int((flat_gradient != 0).sum()),
                minimum_absolute_gradient=float(flat_gradient.abs().min()),
                sampled_counts=samples["count"].tolist(), max_gradient_error=max(errors),
                value_error=close(actual_value.item(), kernel["value"]),
                joint_law_gradient_norm=law_norm, shared_score_owners=1,
                duplicate_four_score_gradient_change_norm=3*law_norm,
                complete_encoder_reset_decoder_chain=True,
                scope="Fixed supplied-base wiring oracle; not an empirical expectation or quality experiment")


def batch_axis():
    raw = torch.tensor([[.1, .3, .5, .9], [.2, .4, .6, .8]], dtype=F64, requires_grad=True)
    logp = torch.tensor([[-.8, -.9, -.7, -.6], [-.5, -.7, -.6, -.4]], dtype=F64, requires_grad=True)
    value = ce.controlled_ce_law_value(raw.T, logp.T, .7, (0., 1.), 2, sample_dim=0)
    grads = torch.autograd.grad(value.sum(), (raw, logp))
    r2, l2 = raw.detach().clone().requires_grad_(True), logp.detach().clone().requires_grad_(True)
    separate = torch.stack([ce.controlled_ce_law_value(r2[i], l2[i], .7, (0., 1.), 2) for i in range(2)])
    reference_grads = torch.autograd.grad(separate.sum(), (r2, l2))
    error = max(close(value.detach().numpy(), separate.detach().numpy()),
                *[close(a.detach().numpy(), b.detach().numpy()) for a, b in zip(grads, reference_grads)])
    negative = ce.controlled_ce_law_value(raw, logp, .7, (0., 1.), 2, sample_dim=-1)
    error = max(error, close(negative.detach().numpy(), separate.detach().numpy()))
    return dict(noncontiguous_input=True, conditional_branches=2, max_error=error)


def rejections():
    bad_profiles = [(-.1, (0., 1.), 2), (True, (0., 1.), 2), (float("nan"), (0., 1.), 2),
                    (.7, (1., 0.), 2), (.7, (0., float("inf")), 2), (.7, (False, 1.), 2),
                    (.7, (0., 1.), True), (.7, (0., 1.), 0), (100., (0., 1.), 2),
                    (1e-320, (0., 1.), 2)]
    rejected = 0
    for args in bad_profiles:
        try:
            ce.ce_profile(*args)
        except (ValueError, TypeError, ArithmeticError):
            rejected += 1
        else:
            raise AssertionError("invalid profile accepted")
    base = torch.tensor([.1, .2, .3, .4], dtype=F64)
    calls = [lambda: ce.controlled_ce_law_value(base.float(), base, .7, (0., 1.), 2),
             lambda: ce.controlled_ce_law_value(base, base, .7, (0., .3), 2),
             lambda: ce.controlled_ce_law_value(base, base, .7, (0., 1.), 5),
             lambda: ce.controlled_ce_law_value(base, base[:2], .7, (0., 1.), 2),
             lambda: ce.controlled_ce_law_value(base, base, .7, (0., 1.), 2, sample_dim=True),
             lambda: ce.controlled_ce_law_value(base[:0], base[:0], .7, (0., 1.), 2),
             lambda: ce.controlled_ce_law_value(base, base, 1e-308, (0., 1.), 2)]
    for call in calls:
        try:
            call()
        except (ValueError, TypeError, ArithmeticError):
            rejected += 1
        else:
            raise AssertionError("invalid tensor contract accepted")
    value = base.clone().requires_grad_(True)
    try:
        torch.autograd.grad(ce.controlled_ce_law_value(value, base, .7, (0., 1.), 2), value, create_graph=True)
    except RuntimeError as error:
        need("first-order" in str(error), "unexpected rejection")
    else:
        raise AssertionError("higher-order gradient accepted")
    return dict(invalid_inputs_rejected=rejected, higher_order_rejected=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    torch.set_num_threads(1)
    started, checks = time.perf_counter(), []
    for function in (finite_law, zero_eta_and_payoff, neural_graph, batch_axis, rejections):
        try:
            checks.append(dict(name=function.__name__, status="passed", metrics=function()))
        except Exception:
            checks.append(dict(name=function.__name__, status="failed", failure=traceback.format_exc()))
    sources = [Path(__file__), ROOT / "controlled_ce.py", ROOT / "torch_polynomial.py",
               ROOT / "polynomial_cotangent.py", RESET, RESET.parent.parent / "reset_gap_law.py"]
    report = dict(status="passed" if all(v["status"] == "passed" for v in checks) else "failed",
                  scope="CPU F64 controlled CE and complete neural graph first-order engineering",
                  python=platform.python_version(), numpy=np.__version__, torch=torch.__version__,
                  threads=torch.get_num_threads(), wall_seconds=time.perf_counter()-started,
                  training_updates=0, random_draws=0, gpu_requested=False, scientific_trial=False,
                  source_sha256={str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}, checks=checks)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
