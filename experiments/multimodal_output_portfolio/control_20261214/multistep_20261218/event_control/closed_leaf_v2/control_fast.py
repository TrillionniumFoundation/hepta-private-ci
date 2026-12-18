"""Finite-event semi-Markov Bellman reference with actual elapsed-time/budget states."""
import math

import numpy as np
from scipy.integrate import quad_vec
from scipy.special import log_ndtr

from contract import Model, State, risk, terminal, validate_state
from closed_leaf import closed_candidate


def masses(action, T):
    sd = action.sigma * math.sqrt(T)
    z1 = (action.mu * T - action.gap) / sd
    z2 = (-action.mu * T - action.gap) / sd
    reflected = 2 * action.mu * action.gap / action.sigma**2 + float(log_ndtr(z2))
    first = float(log_ndtr(-z1))
    if reflected >= first:
        raise ArithmeticError("unresolved analytic survival subtraction")
    F = math.exp(float(np.logaddexp(log_ndtr(z1), reflected)))
    S = math.exp(first) * -math.expm1(reflected - first)
    if not 0 <= F <= 1 or not 0 <= S <= 1 or abs(F + S - 1) > 3e-10:
        raise ArithmeticError("analytic physical mass gate failed")
    return F, S


def solve(model, initial, events, policy="optimal"):
    """Optimal finite-action recursion or a fixed sequence; all policies emit at the cap."""
    validate_state(model, initial)
    if type(events) is not int or not 0 <= events <= 3:
        raise ValueError("event cap must be an integer in 0..3")
    if policy != "optimal" and (type(policy) is not tuple or len(policy) != events or any(type(a) is not int or not -1 <= a < len(model.actions) for a in policy)):
        raise ValueError("policy must be optimal or a registered action sequence; -1 means emit")
    stats = {"closed_leaf_atoms": 0, "fallback_leaf_atoms": 0, "mass_check_scope": "raw-quadrature statistic covers integrated atoms only; closed leaves use analytic F/S", "nodes": 0, "atoms": 0, "integrand_evaluations": 0, "max_raw_mass_error": 0.0, "max_vector_quad_error_estimate": 0.0, "minimum_hit_reserve_margin": None, "minimum_timeout_reserve_margin": None}

    def value(state, remaining):
        validate_state(model, state)
        stats["nodes"] += 1
        if stats["nodes"] > 5000000:
            raise ArithmeticError("registered recursive node budget exceeded")
        reward = terminal(model, state)
        best = {"value": reward - model.emit_U, "work": model.e_B, "elapsed": 0.0, "hits": 0.0, "terminal_reward": reward, "action": -1}
        alternatives = [{"action": -1, "value": best["value"], "work": best["work"]}]
        if remaining == 0 or state.t == model.H:
            return best
        chosen = None if policy == "optimal" else policy[events - remaining]
        if chosen == -1:
            return best
        for index, action in enumerate(model.actions):
            if chosen is not None and chosen != index:
                continue
            if state.progress[action.mode] >= model.limits[action.mode] or state.B <= model.e_B + action.k_B:
                continue
            T = min(model.H - state.t, (state.B - (model.e_B + action.k_B)) / action.c_B)
            if T <= 0:
                continue
            end_hit = math.fsum((state.B, -action.c_B * T, -action.k_B))
            end_timeout = math.fsum((state.B, -action.c_B * T))
            margins = {"minimum_hit_reserve_margin": end_hit - model.e_B, "minimum_timeout_reserve_margin": end_timeout - (model.e_B + action.k_B)}
            if min(margins.values()) < 0:
                raise ArithmeticError("floating-point action support violates physical reserve")
            for key, margin in margins.items():
                stats[key] = margin if stats[key] is None else min(stats[key], margin)
            stats["atoms"] += 1
            F, S = masses(action, T)
            rho = risk(model, state)
            terminal_low = model.base - model.emit_U - model.lateness * model.H
            terminal_high = model.base - model.emit_U + sum(g * min(limit, n + remaining) for g, limit, n in zip(model.gains, model.limits, state.progress)) + model.bonus + model.budget_credit * (state.B - model.e_B)
            lower = min(0.0, terminal_low) - remaining * max(a.k_U + a.c_U * model.H for a in model.actions)
            upper = max(0.0, terminal_high)
            center = (lower + upper) / 2
            if rho * (upper - lower) > 32:
                raise ValueError("risk times registered path-payoff range exceeds 32")
            if remaining == 1:
                candidate = closed_candidate(model, state, action, index, T, F, S)
                if candidate is not None:
                    stats["closed_leaf_atoms"] += 1
                    candidate["evaluation"] = "closed_terminal_leaf"
                    alternatives.append({key: candidate[key] for key in ("action", "value", "work", "cap", "hit_mass", "timeout_mass")})
                    if chosen is not None or candidate["value"] > best["value"]:
                        best = candidate
                    continue
                stats["fallback_leaf_atoms"] += 1
            timeout = State(math.fsum((state.t, T)), end_timeout, state.progress)
            timeout_reward = terminal(model, timeout)
            qn = -action.c_U * T + math.exp(-action.delta * T) * (timeout_reward - model.emit_U)
            small = 0 < rho * (upper - lower) <= 0.125
            transform = (lambda q: q) if rho == 0 else (lambda q: math.expm1(-rho * (q - center))) if small else (lambda q: math.exp(-rho * (q - center)))

            def integrand(u):
                stats["integrand_evaluations"] += 1
                if u <= 0:
                    return np.zeros(6)
                exponent = math.log(action.gap / action.sigma) - 0.5 * math.log(2 * math.pi) - 1.5 * math.log(u) - (action.gap - action.mu * u)**2 / (2 * action.sigma**2 * u)
                density = math.exp(exponent)
                if density == 0:
                    return np.zeros(6)
                progress = list(state.progress)
                progress[action.mode] += 1
                successor = State(math.fsum((state.t, u)), math.fsum((state.B, -action.c_B * u, -action.k_B)), tuple(progress))
                child = value(successor, remaining - 1)
                qh = -action.c_U * u - action.k_U + math.exp(-action.delta * u) * child["value"]
                return density * np.array([1.0, transform(qh), action.c_B * u + action.k_B + child["work"], u + child["elapsed"], 1 + child["hits"], child["terminal_reward"]])

            vector, error, info = quad_vec(integrand, 0, T, epsabs=1e-10, epsrel=1e-9, norm="max", limit=300, full_output=True)
            if not info.success or not np.all(np.isfinite(vector)) or not math.isfinite(error) or error > 1e-7:
                raise ArithmeticError("finite-event vector quadrature did not resolve")
            mass_error = max(abs(vector[0] - F), abs(vector[0] + S - 1))
            stats["max_raw_mass_error"] = max(stats["max_raw_mass_error"], float(mass_error))
            stats["max_vector_quad_error_estimate"] = max(stats["max_vector_quad_error_estimate"], float(error))
            if mass_error > 3e-9:
                raise ArithmeticError("raw first-passage mass failed; no renormalization")
            moment = float(vector[1]) + S * transform(qn)
            ce = moment if rho == 0 else center - (math.log1p(moment) if small else math.log(moment)) / rho
            candidate = {"value": ce, "work": float(vector[2]) + S * (action.c_B * T + model.e_B), "elapsed": float(vector[3]) + S * T, "hits": float(vector[4]), "terminal_reward": float(vector[5]) + S * timeout_reward, "action": index, "cap": T, "hit_mass": float(vector[0]), "timeout_mass": S, "rho": rho, "quad_error_estimate": float(error)}
            if not all(math.isfinite(v) for v in candidate.values()) or candidate["work"] > state.B + 2e-8 or candidate["elapsed"] > model.H - state.t + 2e-8:
                raise ArithmeticError("nonfinite value or physical expectation outside feasible support")
            alternatives.append({key: candidate[key] for key in ("action", "value", "work", "cap", "hit_mass", "timeout_mass")})
            if chosen is not None or candidate["value"] > best["value"]:
                best = candidate
        if state is initial:
            best = dict(best, alternatives=alternatives)
        return best

    result = value(initial, events)
    return {"decision": result, "statistics": stats}
