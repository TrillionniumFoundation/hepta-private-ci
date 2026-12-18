#!/usr/bin/env python3
"""Finite joint-law recursive CE control; physical kernels remain frozen."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import learned_control as base


def certainty_equivalent(probability, value, risk):
    """Return CE, tilted law, and softmax-logit derivative on the last axis.

    Fixed structural zeros stay zero. Small centered exponents use expm1;
    large ranges use a supported minimum shift. Zero risk uses its limit.
    """
    p, x = np.broadcast_arrays(np.asarray(probability, float), np.asarray(value, float))
    eta = np.broadcast_to(np.asarray(risk, float), p.shape[:-1])
    if (not np.all(np.isfinite(p)) or not np.all(np.isfinite(x))
            or not np.all(np.isfinite(eta)) or np.any(p < 0) or np.any(eta < 0)
            or not np.allclose(p.sum(-1), 1, rtol=0, atol=2e-14)):
        raise ValueError("Finite normalized probabilities, finite values and nonnegative risk required")
    with np.errstate(over="ignore", invalid="ignore"):
        mean = np.sum(p * x, axis=-1)
        delta = np.where(p > 0, x - mean[..., None], 0)
        minimum = np.min(np.where(p > 0, x, np.inf), axis=-1)
        difference = np.where(p > 0, x - minimum[..., None], 0)
    if not all(np.all(np.isfinite(v)) for v in (mean, delta, difference)):
        raise ValueError("Supported payoff span exceeds the floating-point domain")
    small = eta * np.max(np.abs(delta), axis=-1) <= 0.25
    safe_eta = np.where(eta == 0, 1, eta)
    em1 = np.expm1(-np.where(small, eta, 0)[..., None] * delta)
    adjustment = np.sum(p * em1, axis=-1)
    denominator = 1 + adjustment
    small_ce = mean - np.log1p(adjustment) / safe_eta
    small_tilt = p * (1 + em1) / denominator[..., None]
    small_logit = p * (adjustment[..., None] - em1) / denominator[..., None] / safe_eta[..., None]
    weights = p * np.exp(-np.where(small, 0, eta)[..., None] * difference)
    mass = weights.sum(axis=-1)
    large_tilt = weights / mass[..., None]
    large_ce = minimum - np.log(mass) / safe_eta
    ce = np.where(small, small_ce, large_ce)
    tilt = np.where(small[..., None], small_tilt, large_tilt)
    logit = np.where(small[..., None], small_logit, (p - large_tilt) / safe_eta[..., None])
    zero = eta == 0
    result = (np.where(zero, mean, ce), np.where(zero[..., None], p, tilt),
              np.where(zero[..., None], p * delta, logit))
    if not all(np.all(np.isfinite(v)) for v in result):
        raise ArithmeticError("CE exceeds the supported floating-point range")
    return result


def attach_preferences(env, protocol, horizon):
    """Create frozen predictable tables without looking at future outcomes."""
    n = len(env["context"])
    missing = 1 - ((np.arange(16)[:, None] >> np.arange(4)) & 1).mean(-1)
    remaining = np.arange(1, horizon + 1) / horizon
    rp, dp = protocol["risk_map"], protocol["discount_map"]
    rho = (rp["base"] + rp["missing_fraction_coefficient"] * missing[None, :]
           + rp["remaining_fraction_coefficient"] * remaining[:, None])
    rate = (dp["base_rate"] + dp["mean_interference_coefficient"] * env["context"][:, 4:8].mean(-1)[:, None]
            + dp["missing_fraction_coefficient"] * missing[None, :])
    discount = np.exp(-rate[:, None, :] * (1 + dp["remaining_duration_coefficient"] * remaining[None, :, None]))
    result = {**env, "rho": np.broadcast_to(rho, (n, horizon, 16)).copy(), "discount": discount}
    result["rho"].setflags(write=False)
    result["discount"].setflags(write=False)
    return result


def action_values(previous, env, h):
    """Strict joint CE: eta_environment = rho_current * discount_current."""
    kernel = env["kernel"].transpose(0, 2, 1, 3)
    d, rho = env["discount"][:, h], env["rho"][:, h]
    inner, beta, _ = certainty_equivalent(kernel, previous[:, None, None, :], (rho * d)[..., None])
    q = np.empty((*d.shape, 5))
    q[..., 0] = env["utility"] - env["emit"]
    q[..., 1:] = -env["context"][:, None, 8:] + d[..., None] * inner
    return q, beta


def evaluate(pi, env):
    """Evaluate a policy and retain local factors for the exact risk adjoint."""
    n, horizon, states, actions = pi.shape
    if actions != 5 or states != 16 or env["rho"].shape != (n, horizon, states):
        raise ValueError("Policy and registered finite state tables disagree")
    if np.any(env["discount"] < 0) or np.any(env["discount"] > 1):
        raise ValueError("Discount must lie in [0,1]")
    v = np.empty((n, horizon + 1, states))
    v[:, 0] = env["utility"] - env["emit"]
    records = []
    for h in range(horizon):
        q, beta = action_values(v[:, h], env, h)
        v[:, h + 1], alpha, dl = certainty_equivalent(pi[:, h], q, env["rho"][:, h])
        records.append((q, beta, alpha, dl))
    return v, records


def objective(theta, env, p, method="exact_risk_adjoint", gradient=True):
    pi, hidden = base.forward(theta, env, p)
    v, records = evaluate(pi, env)
    value = float(v[:, -1, p["initial_state"]].mean())
    if not gradient:
        return value
    if method not in ("exact_risk_adjoint", "physical_occupancy_ablation"):
        raise ValueError("Unknown derivative method")
    n, horizon, states, _ = pi.shape
    adjoint, delta = np.zeros((n, states)), np.zeros_like(pi)
    adjoint[:, p["initial_state"]] = 1 / n
    for h in range(horizon - 1, -1, -1):
        _, beta, alpha, dl = records[h]
        delta[:, h] = adjoint[..., None] * dl
        if method == "exact_risk_adjoint":
            adjoint = np.einsum("cs,csa,csak->ck", adjoint * env["discount"][:, h], alpha[..., 1:], beta)
        else:
            adjoint = np.einsum("cs,csa,cask->ck", adjoint, pi[:, h, :, 1:], env["kernel"])
    w1, _, w2, _ = base.unpack(theta, p)
    dl = delta.reshape(-1, 5)
    dh = (dl @ w2.T) * (1 - hidden * hidden)
    x = env["features"].reshape(-1, w1.shape[0])
    grad = np.concatenate([(x.T @ dh).ravel(), dh.sum(0), (hidden.T @ dl).ravel(), dl.sum(0)])
    return value, grad


def baselines(env, p):
    n, horizon, states = env["rho"].shape
    v = np.broadcast_to(env["utility"] - env["emit"], (n, states)).copy()
    terminal = v.copy()
    oracle, myopic = np.zeros((n, horizon, states, 5)), np.zeros((n, horizon, states, 5))
    for h in range(horizon):
        q, _ = action_values(v, env, h)
        oracle[:, h] = base.one_hot(q.argmax(-1))
        myopic[:, h] = base.one_hot(action_values(terminal, env, h)[0].argmax(-1))
        v = q.max(-1)
    fixed = np.zeros_like(oracle)
    for h in range(horizon):
        fixed[:, h, :, horizon - h] = 1
    stop = np.zeros_like(oracle)
    stop[..., 0] = 1
    return {"exact_recursive_bellman": oracle, "myopic_same_current_preferences": myopic,
            "fixed_round_robin": fixed, "uniform_including_emit": np.full_like(oracle, .2), "emit_now": stop}


def measure(pi, env, p, oracle):
    """Physical path probabilities are separate from nonlinear sensitivity."""
    values = evaluate(pi, env)[0][:, -1, p["initial_state"]]
    n, horizon, states, _ = pi.shape
    occupancy = np.zeros((n, states))
    occupancy[:, p["initial_state"]] = 1
    stops = np.zeros((n, horizon + 2))
    terminal_mass = np.zeros_like(occupancy)
    work, cost = np.zeros(n), np.zeros(n)
    for h in range(horizon - 1, -1, -1):
        work += occupancy.sum(-1)
        stopped = occupancy * pi[:, h, :, 0]
        terminal_mass += stopped
        stops[:, horizon - h] += stopped.sum(-1)
        cost += stopped.sum(-1) * env["emit"]
        continuing = occupancy[..., None] * pi[:, h, :, 1:]
        cost += (continuing * env["context"][:, None, 8:]).sum((1, 2))
        occupancy = np.einsum("csa,cask->ck", continuing, env["kernel"])
    forced = occupancy.sum(-1)
    stops[:, -1] += forced
    terminal_mass += occupancy
    work += forced
    cost += forced * env["emit"]
    budget = p["modeled_budget"]
    if isinstance(budget, bool) or not isinstance(budget, int) or budget < 1:
        raise ValueError("The unit-work budget must be a positive integer")
    violation = stops[:, np.arange(horizon + 2) > budget].sum(-1)
    errors = {"terminal_mass": float(np.max(np.abs(terminal_mass.sum(-1) - 1))),
              "stopping_mass": float(np.max(np.abs(stops.sum(-1) - 1))),
              "work_from_stops": float(np.max(np.abs(work - stops @ np.arange(horizon + 2)))),
              "oracle_domination": float(max(0, np.max(values - oracle)))}
    if np.any(violation > 0):
        raise ArithmeticError(f"Positive physical pathwise budget violation probability: {float(violation.max())}")
    if max(errors.values()) > 2e-12 or np.max(work) > budget + 2e-12:
        raise ArithmeticError(f"Physical accounting or oracle check failed: {errors}")
    raw = terminal_mass @ env["utility"]
    metrics = {"recursive_utility": values, "raw_terminal_utility": raw,
               "undiscounted_utility_cost": cost, "undiscounted_net_utility": raw - cost,
               "physical_work": work, "four_bit_success_probability": terminal_mass[:, -1],
               "oracle_gap": oracle - values}
    return {"means": {k: float(v.mean()) for k, v in metrics.items()},
            "per_context": {k: v.tolist() for k, v in metrics.items()},
            "stopping_distribution": stops.tolist(), "accounting_errors": errors,
            "abstract_pathwise_budget_violation_probability": float(violation.max())}
