"""Finite-event control over an immutable dyadic duration grid; no deadline rewriting."""
import math

import numpy as np
from scipy.integrate import quad_vec

from contract import State, risk, terminal, validate_state
from control import masses
from closed_leaf import closed_candidate


def durations(quantum):
    if isinstance(quantum, bool) or quantum not in (0.25, 0.5):
        raise ValueError("registered fixed quantum must be 0.25 or 0.5")
    return tuple(j * quantum for j in range(1, int(4 / quantum) + 1))


def feasible(model, state, action, duration):
    return state.progress[action.mode] < model.limits[action.mode] and math.fsum((state.t, duration)) <= model.H and math.fsum((state.B, -action.c_B * duration, -action.k_B)) >= model.e_B and math.fsum((state.B, -action.c_B * duration)) >= model.e_B + action.k_B


def uniform_bound(model, events, max_budget):
    """Exact-real formula, numerically evaluated; covers the whole declared state box."""
    validate_state(model, State(0, max_budget, (0,) * len(model.gains)))
    if type(events) is not int or not 1 <= events <= 2:
        raise ValueError("uniform duration bound requires one or two events")
    g_low = model.base - model.emit_U - model.lateness * model.H
    g_high = model.base - model.emit_U + sum(g * n for g, n in zip(model.gains, model.limits)) + model.bonus + model.budget_credit * (max_budget - model.e_B)
    lower = min(0.0, g_low) - events * max(a.k_U + a.c_U * model.H for a in model.actions)
    upper = max(0.0, g_high)
    span = upper - lower
    maximum_risk = model.rho_base + model.rho_time + model.rho_missing
    if maximum_risk * span > 32:
        raise ValueError("uniform risk times path-payoff span exceeds 32")
    amplitude = span if maximum_risk == 0 else math.expm1(maximum_risk * span) / maximum_risk
    constants = []
    for a in model.actions:
        density_bound = 3**1.5 * a.sigma**2 / (a.gap**2 * math.sqrt(2 * math.pi) * math.exp(1.5)) * math.exp(a.mu * a.gap / a.sigma**2)
        terminal_slope = a.c_U + model.lateness + a.c_B * model.budget_credit + a.delta * max(abs(g_low), abs(g_high))
        constants.append({"action": a.name, "density_bound": density_bound, "terminal_slope_bound": terminal_slope, "K": density_bound * amplitude + terminal_slope})
    return {"K": max(x["K"] for x in constants), "payoff_lower": lower, "payoff_upper": upper, "maximum_risk": maximum_risk, "actions": constants, "domain": {"time": [0, model.H], "budget": [model.e_B, max_budget], "progress_limits": model.limits, "events_at_most": events}, "scope": "N*K*quantum bounds duration discretization only; floating evaluation is not interval arithmetic"}


def solve(model, initial, events, quantum=0.5):
    """Select emit or (cell, fixed duration); timeout emits and hit preserves global H."""
    validate_state(model, initial)
    grid = durations(quantum)
    if type(events) is not int or not 0 <= events <= 2:
        raise ValueError("registered event cap is an integer in 0..2")
    bound = uniform_bound(model, max(1, events), initial.B)
    lower, upper = bound["payoff_lower"], bound["payoff_upper"]
    center = (lower + upper) / 2
    stats = {"nodes": 0, "atoms": 0, "closed_leaf_atoms": 0, "fallback_leaf_atoms": 0, "integrand_evaluations": 0, "mask_breakpoints": 0, "max_raw_mass_error": 0.0, "max_vector_quad_error_estimate": 0.0, "minimum_hit_reserve_margin": None, "minimum_timeout_reserve_margin": None}

    def value(state, remaining):
        validate_state(model, state)
        stats["nodes"] += 1
        if stats["nodes"] > 5000000:
            raise ArithmeticError("registered recursive node budget exceeded")
        reward = terminal(model, state)
        best = {"value": reward - model.emit_U, "work": model.e_B, "elapsed": 0.0, "hits": 0.0, "terminal_reward": reward, "action": -1, "duration": 0.0}
        alternatives = [dict(best)]
        if remaining == 0 or state.t == model.H:
            return best
        for index, a in enumerate(model.actions):
            for L in grid:
                if not feasible(model, state, a, L):
                    continue
                end_hit = math.fsum((state.B, -a.c_B * L, -a.k_B))
                end_timeout = math.fsum((state.B, -a.c_B * L))
                margins = {"minimum_hit_reserve_margin": end_hit - model.e_B, "minimum_timeout_reserve_margin": end_timeout - (model.e_B + a.k_B)}
                for key, margin in margins.items():
                    stats[key] = margin if stats[key] is None else min(stats[key], margin)
                stats["atoms"] += 1
                F, S = masses(a, L)
                rho = risk(model, state)
                if remaining == 1:
                    candidate = closed_candidate(model, state, a, index, L, F, S)
                    if candidate is not None:
                        stats["closed_leaf_atoms"] += 1
                        candidate["duration"] = L
                        candidate["evaluation"] = "closed_terminal_leaf"
                        alternatives.append(dict(candidate))
                        if candidate["value"] > best["value"]:
                            best = candidate
                        continue
                    stats["fallback_leaf_atoms"] += 1
                timeout = State(math.fsum((state.t, L)), end_timeout, state.progress)
                timeout_reward = terminal(model, timeout)
                qn = -a.c_U * L + math.exp(-a.delta * L) * (timeout_reward - model.emit_U)
                small = 0 < rho * (upper - lower) <= 0.125
                transform = (lambda q: q) if rho == 0 else (lambda q: math.expm1(-rho * (q - center))) if small else (lambda q: math.exp(-rho * (q - center)))

                def integrand(u):
                    stats["integrand_evaluations"] += 1
                    if u <= 0:
                        return np.zeros(6)
                    exponent = math.log(a.gap / a.sigma) - 0.5 * math.log(2 * math.pi) - 1.5 * math.log(u) - (a.gap - a.mu * u)**2 / (2 * a.sigma**2 * u)
                    density = math.exp(exponent)
                    if density == 0:
                        return np.zeros(6)
                    progress = list(state.progress)
                    progress[a.mode] += 1
                    successor = State(math.fsum((state.t, u)), math.fsum((state.B, -a.c_B * u, -a.k_B)), tuple(progress))
                    child = value(successor, remaining - 1)
                    qh = -a.c_U * u - a.k_U + math.exp(-a.delta * u) * child["value"]
                    return density * np.array([1.0, transform(qh), a.c_B * u + a.k_B + child["work"], u + child["elapsed"], 1 + child["hits"], child["terminal_reward"]])

                points = []
                if remaining == 2:
                    progress = list(state.progress)
                    progress[a.mode] += 1
                    for b in model.actions:
                        if progress[b.mode] >= model.limits[b.mode]:
                            continue
                        for length in grid:
                            points.extend((model.H - state.t - length, (state.B - a.k_B - model.e_B - b.k_B - b.c_B * length) / a.c_B))
                points = sorted(set(u for u in points if 0 < u < L))
                stats["mask_breakpoints"] += len(points)
                vector, error, info = quad_vec(integrand, 0, L, points=points, epsabs=1e-10, epsrel=1e-9, norm="max", limit=300, full_output=True)
                if not info.success or not np.all(np.isfinite(vector)) or not math.isfinite(error) or error > 1e-7:
                    raise ArithmeticError("duration-grid vector quadrature did not resolve")
                mass_error = max(abs(vector[0] - F), abs(vector[0] + S - 1))
                stats["max_raw_mass_error"] = max(stats["max_raw_mass_error"], float(mass_error))
                stats["max_vector_quad_error_estimate"] = max(stats["max_vector_quad_error_estimate"], float(error))
                if mass_error > 3e-9:
                    raise ArithmeticError("raw first-passage mass failed; no renormalization")
                moment = float(vector[1]) + S * transform(qn)
                ce = moment if rho == 0 else center - (math.log1p(moment) if small else math.log(moment)) / rho
                candidate = {"value": ce, "work": float(vector[2]) + S * (a.c_B * L + model.e_B), "elapsed": float(vector[3]) + S * L, "hits": float(vector[4]), "terminal_reward": float(vector[5]) + S * timeout_reward, "action": index, "duration": L, "hit_mass": float(vector[0]), "timeout_mass": S, "rho": rho, "quad_error_estimate": float(error)}
                if not all(math.isfinite(v) for v in candidate.values()) or candidate["work"] > state.B + 2e-8 or candidate["elapsed"] > model.H - state.t + 2e-8:
                    raise ArithmeticError("nonfinite value or physical expectation outside feasible support")
                alternatives.append(dict(candidate))
                if candidate["value"] > best["value"]:
                    best = candidate
        if state is initial:
            best = dict(best, alternatives=alternatives)
        return best

    return {"decision": value(initial, events), "statistics": stats, "uniform_duration_bound": bound}
