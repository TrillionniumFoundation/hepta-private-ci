"""Independent analytic and finite-volume oracles for the reflected profile.

No native model is imported. The grid uses an independently assembled
tridiagonal subgenerator; its stationary renewal law is a linear solve.
"""

import mpmath as mp
import numpy as np
from scipy.linalg import solve_banded


PARAMETERS = {"mu": -0.5, "D": 0.03125, "r": 0.5, "Q": 1.0,
              "L": 2.0, "tau": 0.1, "reset": 0.2}


def analytic(boundary, position):
    """80-digit values, with binary64 inputs treated as exact real numbers."""
    with mp.workdps(80):
        mu, d, r, q, length, tau, reset = map(mp.mpf, PARAMETERS.values())
        b, y = mp.mpf(boundary), mp.mpf(position)
        kp = (-mu + mp.sqrt(mu * mu + 4 * d * r)) / (2 * d)
        km = (-mu - mp.sqrt(mu * mu + 4 * d * r)) / (2 * d)
        aa = (1 - mp.exp(km * length)) / (mp.exp(kp * length) - mp.exp(km * length))
        bb = 1 - aa
        denom = kp - km * mp.exp((km - kp) * length)
        ha = -km * mp.exp((km - kp) * length) / denom
        hb = kp / denom

        def call(x):
            return q / r * (x - aa * mp.expm1(kp * x) / kp
                            - bb * mp.expm1(km * x) / km)

        def call_prime(x):
            return q / r * (1 - aa * mp.exp(kp * x) - bb * mp.exp(km * x))

        def hit(x):
            return ha * mp.exp(kp * x) + hb * mp.exp(km * x)

        c, cp = call(y), call_prime(y)
        cpp = -q / r * (aa * kp * mp.exp(kp * y) + bb * km * mp.exp(km * y))
        cpp0 = -q / r * (aa * kp + bb * km)
        h = hit(y)
        hp = ha * kp * mp.exp(kp * y) + hb * km * mp.exp(km * y)
        hpp = ha * kp**2 * mp.exp(kp * y) + hb * km**2 * mp.exp(km * y)
        psi, psip = h * (2 - h), 2 * (1 - h) * hp
        psipp = 2 * (1 - h) * hpp - 2 * hp**2
        gap, delta = reset - b, mp.exp(-r * tau)
        intervention = (q * b + d * cpp0) / r
        cost = delta * (intervention + call(gap)) - intervention
        hgap = hit(gap)
        amplitude = (1 - delta) / (1 - delta * hgap * (2 - hgap))
        lifetime = -gap / mu + d / mu**2 * (mp.exp(mu * length / d)
                                            - mp.exp(mu * (length - gap) / d))
        mp_gap = mp.expm1(mu * (length - gap) / d) / mu
        frequency = 1 / (tau + lifetime)
        hgap_prime = ha * kp * mp.exp(kp * gap) + hb * km * mp.exp(km * gap)
        values = {"c": c, "cp": cp, "cpp": cpp, "h": h, "hp": hp,
                  "one_minus_h": 1 - h,
                  "hpp": hpp, "psi": psi, "psip": psip, "psipp": psipp,
                  "i": intervention, "k": cost, "amplitude": amplitude,
                  "mfpt": lifetime, "rate": frequency,
                  "k_db": (delta - 1) * q / r - delta * call_prime(gap),
                  "rate_db": mp_gap * frequency**2,
                  "hit_reset": hgap, "hit_reset_db": -hgap_prime,
                  "call_scale": call(length), "cpp_zero": cpp0,
                  "risk_source": r * h**2 + 2 * d * hp**2}
        return {key: float(value) for key, value in values.items()}


def reset_weights(level, boundary):
    count, spacing = 40 * 2**level, 0.05 / 2**level
    gap = PARAMETERS["reset"] - boundary
    coordinate = gap / spacing - 0.5
    base = int(np.floor(coordinate))
    t = coordinate - base
    weights = np.array([(1-t)**3, 3*t**3-6*t*t+4,
                        -3*t**3+3*t*t+3*t+1, t**3]) / 6
    derivatives = -np.array([-(1-t)**2/2, 1.5*t*t-2*t,
                             -1.5*t*t+t+0.5, t*t/2]) / spacing
    total, total_db = weights.sum(), derivatives.sum()
    derivatives = (derivatives * total - weights * total_db) / total**2
    weights = weights / total
    full, full_db = np.zeros(count), np.zeros(count)
    full[base-1:base+3], full_db[base-1:base+3] = weights, derivatives
    return full, full_db


def grid_oracle(level, boundary):
    """Exact linear-system oracle for each grid; no simulated training path."""
    mu, diffusion, rate = (PARAMETERS[key] for key in ("mu", "D", "r"))
    n, spacing, dt, ages = 40 * 2**level, 0.05 / 2**level, 0.0125 / 4**level, 8 * 4**level
    right = diffusion / spacing**2 + mu / (2 * spacing)
    left = diffusion / spacing**2 - mu / (2 * spacing)
    kill = 2 * diffusion / spacing**2
    diagonal = np.full(n, left + right)
    diagonal[0], diagonal[-1] = right + kill, left
    backward = np.zeros((3, n))
    backward[0, 1:], backward[1], backward[2, :-1] = -right, diagonal, -left
    mean = solve_banded((1, 1), backward, np.ones(n))
    discounted = backward.copy()
    rate_discrete = np.expm1(rate * dt) / dt
    discounted[1] += rate_discrete
    killing = np.zeros(n)
    killing[0] = kill
    hit = solve_banded((1, 1), discounted, killing)
    weights, weights_db = reset_weights(level, boundary)
    forward = backward.copy()
    forward[0, 1:], forward[2, :-1] = -left, -right
    occupation = solve_banded((1, 1), forward, weights)
    mean_reset = float(weights @ mean)
    frequency = 1 / (ages * dt + mean_reset)
    frequency_db = -float(weights_db @ mean) * frequency**2
    active = frequency * occupation
    age = np.full(ages, frequency * dt)
    observed = {"mfpt": mean_reset, "rate": frequency, "rate_db": frequency_db,
                "hit_reset": float(weights @ hit),
                "hit_reset_db": float(weights_db @ hit)}
    continuous = analytic(boundary, 0.0)
    errors = {key: abs(value - continuous[key]) for key, value in observed.items()}

    def residual(values, rhs, extra, transpose=False):
        out = (diagonal + extra) * values - rhs
        out[:-1] -= (left if transpose else right) * values[1:]
        out[1:] -= (right if transpose else left) * values[:-1]
        return float(np.max(np.abs(out)) / (1 + np.max(np.abs(rhs))))

    gap = PARAMETERS["reset"] - boundary
    drift_ratio = mu / diffusion
    flux = continuous["rate"]
    continuum_mass = []
    for j in range(n):
        lo, hi = spacing * j, spacing * (j + 1)
        below_hi, above_lo = min(hi, gap), max(lo, gap)
        mass = 0.0
        if lo < below_hi:
            mass += flux / mu * (np.exp(drift_ratio * lo)
                                 * np.expm1(drift_ratio * (below_hi-lo)) / drift_ratio
                                 - (below_hi-lo))
        if above_lo < hi:
            mass += flux / mu * np.expm1(drift_ratio * gap) * np.exp(drift_ratio * (above_lo-gap)) \
                    * np.expm1(drift_ratio * (hi-above_lo)) / drift_ratio
        continuum_mass.append(float(mass))
    return {"level": level, "boundary": boundary, "active_cells": n,
            "age_cells": ages, "spacing": spacing, "dt": dt,
            "right": right, "left": left, "kill": kill,
            "maximum_outgoing_probability": dt * float(np.max(diagonal)),
            "modified_discount_rate": float(rate_discrete),
            "observed": observed, "continuous": {key: continuous[key] for key in observed},
            "absolute_error": errors, "active_stationary": active.tolist(),
            "age_slot_stationary": float(frequency * dt),
            "stationary_mass": float(active.sum() + age.sum()),
            "stationary_lower_flux": float(kill * active[0]),
            "continuum_active_mass_l1_error": float(np.abs(active - continuum_mass).sum()),
            "mean_residual_scaled": residual(mean, np.ones(n), 0),
            "hit_residual_scaled": residual(hit, killing, rate_discrete),
            "occupation_residual_scaled": residual(occupation, weights, 0, transpose=True),
            "lifetime_duality_error": abs(mean_reset - float(occupation.sum())),
            "reset_weights": weights.tolist(), "reset_db": weights_db.tolist()}


def transition_reference(active, age, boundary_next, velocity):
    """One independently written fixed-40-cell zero-flux FV/FIFO step."""
    dt, spacing = 0.0125, 0.05
    relative, diffusion = PARAMETERS["mu"] - velocity, PARAMETERS["D"]
    right = diffusion / spacing**2 + relative / (2 * spacing)
    left = diffusion / spacing**2 - relative / (2 * spacing)
    kill = 2 * diffusion / spacing**2
    active, age = np.array(active), np.array(age)
    outgoing = np.full(40, right + left)
    outgoing[0], outgoing[-1] = right + kill, left
    out = active * (1 - dt * outgoing)
    out[1:] += dt * right * active[:-1]
    out[:-1] += dt * left * active[1:]
    weights, _ = reset_weights(0, boundary_next)
    out += age[0] * weights
    events = dt * kill * active[0]
    return out, np.r_[age[1:], events], float(events)


def phase_reference(active, age, boundary):
    gap = PARAMETERS["reset"] - boundary
    reset = analytic(boundary, gap)
    fields = [analytic(boundary, (j + 0.5) * 0.05) for j in range(40)]
    waiting = np.exp(-PARAMETERS["r"] * (np.arange(8) + 0.5) * 0.0125)
    call = float(np.dot(active, [row["c"] for row in fields]))
    call += float(np.dot(age, waiting * (reset["i"] + reset["c"]) - reset["i"]))
    call /= reset["call_scale"]
    risk = reset["amplitude"] * (
        float(np.dot(active, [row["psi"] for row in fields]))
        + float(np.dot(age, waiting * reset["psi"])))
    return [call, risk]
