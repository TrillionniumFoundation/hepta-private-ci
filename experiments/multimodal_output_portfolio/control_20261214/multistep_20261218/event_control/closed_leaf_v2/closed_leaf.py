"""Exact-real delta=0 leaf reduction; unsupported/numerically unresolved cases fall back."""
import math

import numpy as np
from scipy.special import log_ndtr

from contract import State, risk, terminal


def closed_candidate(model, state, action, index, T, F, S):
    """One remaining action followed by emit; never changes the global deadline."""
    if action.delta != 0 or S <= 0 or (0 < abs(action.mu) < 1e-4):
        return None
    a, mu, sig = action.gap, action.mu, action.sigma
    sd = sig * math.sqrt(T)
    if mu == 0:
        first_moment = math.sqrt(2 / math.pi) * a * math.sqrt(T) / sig * math.exp(-a * a / (2 * sig * sig * T)) - a * a / (sig * sig) * F
    else:
        left = float(log_ndtr((mu * T - a) / sd))
        right = 2 * mu * a / sig**2 + float(log_ndtr((-mu * T - a) / sd))
        larger, smaller = (left, right) if mu > 0 else (right, left)
        if larger < smaller:
            return None
        first_moment = a / abs(mu) * math.exp(larger) * -math.expm1(smaller - larger)
    duration = first_moment + T * S
    if first_moment < 0 or not 0 <= duration <= T:
        return None
    progress = list(state.progress)
    progress[action.mode] += 1
    hit_at_zero = State(state.t, math.fsum((state.B, -action.k_B)), tuple(progress))
    g0 = terminal(model, state)
    gain = terminal(model, hit_at_zero) - g0
    A_h = g0 + gain - model.emit_U - action.k_U
    A_n = g0 - model.emit_U
    C = action.c_U + model.budget_credit * action.c_B + model.lateness
    rho = risk(model, state)
    if rho == 0:
        ce = A_h * F + A_n * S - C * duration
    else:
        radicand = mu**2 - 2 * sig**2 * rho * C
        if radicand < 0:
            return None
        drift = math.sqrt(radicand)
        l1 = float(log_ndtr((drift * T - a) / sd))
        l2 = 2 * drift * a / sig**2 + float(log_ndtr((-drift * T - a) / sd))
        log_transform = a * (mu - drift) / sig**2 + float(np.logaddexp(l1, l2))
        log_moment = float(np.logaddexp(-rho * A_h + log_transform, -rho * A_n + rho * C * T + math.log(S)))
        ce = -log_moment / rho
    candidate = {"value": ce, "work": model.e_B + action.c_B * duration + action.k_B * F, "elapsed": duration, "hits": F, "terminal_reward": g0 + F * gain - (model.budget_credit * action.c_B + model.lateness) * duration, "action": index, "cap": T, "hit_mass": F, "timeout_mass": S, "rho": rho}
    if not all(math.isfinite(v) for v in candidate.values()) or candidate["work"] > state.B + 2e-8:
        return None
    return candidate
