"""Research reference: Erlang refractory approximation, never an exact fixed delay."""

import math

import mpmath as mp
import numpy as np
from scipy.sparse import coo_array
from scipy.sparse.linalg import expm_multiply


def parameters(active_rate, refractory, phases):
    if isinstance(phases, bool) or not isinstance(phases, int):
        raise ValueError("phases must be an integer")
    if not 1 <= phases <= 512:
        raise ValueError("phase construction budget is 1..512")
    if isinstance(active_rate, bool) or isinstance(refractory, bool):
        raise ValueError("boolean physical parameters are unsupported")
    rate, h = float(active_rate), float(refractory)
    if not math.isfinite(rate) or rate < 0 or not math.isfinite(h) or h <= 0:
        raise ValueError("finite active_rate >= 0 and refractory > 0 required")
    phase_rate = phases / h
    if not math.isfinite(phase_rate) or phase_rate <= 0:
        raise ValueError("phase rate is not finitely representable")
    return rate, h, phase_rate


def generator(active_rate, refractory, phases):
    """Row generator for A -> R0 -> ... -> R(m-1) -> A."""
    rate, _, phase_rate = parameters(active_rate, refractory, phases)
    row, col, data = [0, 0], [0, 1], [-rate, rate]
    for j in range(1, phases + 1):
        row.extend((j, j))
        col.extend((j, j + 1 if j < phases else 0))
        data.extend((-phase_rate, phase_rate))
    return coo_array((data, (row, col)), shape=(phases + 1,) * 2).tocsr()


def initial_columns(refractory, phases, ages):
    """None means active; ages in [0,h) use positive linear interpolation."""
    _, h, _ = parameters(0, refractory, phases)
    initial = np.zeros((phases + 1, len(ages)))
    for column, age in enumerate(ages):
        if age is None:
            initial[0, column] = 1
            continue
        z = float(age)
        if not math.isfinite(z) or not 0 <= z < h:
            raise ValueError("age must be finite and in [0,h)")
        position = z / h * phases
        j = math.floor(position)
        if not 0 <= j < phases:
            raise ValueError("age projection is not finitely representable")
        right_weight = position - j
        initial[j + 1, column] = 1 - right_weight
        initial[j + 2 if j + 1 < phases else 0, column] += right_weight
    return initial


def propagate(active_rate, refractory, phases, duration, initial):
    rate, _, phase_rate = parameters(active_rate, refractory, phases)
    t = float(duration)
    if not math.isfinite(t) or t < 0:
        raise ValueError("duration must be finite and nonnegative")
    if max(rate, phase_rate) * t > 4096:
        raise ValueError("uniform rate-time work proxy exceeds 4096")
    p = np.asarray(initial, dtype=float)
    if p.ndim != 2 or p.shape[0] != phases + 1 or not 1 <= p.shape[1] <= 16:
        raise ValueError("initial matrix dimensions are unsupported")
    if not np.all(np.isfinite(p)) or np.any(p < 0):
        raise ValueError("initial probabilities must be finite and nonnegative")
    if np.max(np.abs(p.sum(axis=0) - 1)) > 2e-14:
        raise ValueError("initial columns must have unit mass")
    if t == 0:
        return p.copy()
    q = generator(rate, refractory, phases)
    answer = expm_multiply(t * q.T, p, traceA=t * float(q.diagonal().sum()))
    if not np.all(np.isfinite(answer)):
        raise ArithmeticError("matrix exponential returned nonfinite probabilities")
    return answer  # No clipping, renormalization, or forced mass correction.


def bump_samples(phases):
    z = np.arange(phases, dtype=float) / phases
    return np.concatenate(([0.0], 64 * z**3 * (1 - z)**3))


def deterministic_oracle(active_rate, refractory, duration, initial_age=None, dps=80):
    """Exact finite renewal identities, evaluated with high precision, not intervals.

    Active lifetime is Exp(active_rate). Refractory duration is exactly h.
    Returns (smooth age-bump expectation, active probability, total mass).
    Neither the candidate generator nor its exponential enters this oracle.
    """
    with mp.workdps(dps):
        rate, h, t = map(mp.mpf, (active_rate, refractory, duration))
        if initial_age is not None:
            age = mp.mpf(initial_age)
            remaining = h - age
            if t < remaining:
                w = (age + t) / h
                return 64 * w**3 * (1 - w)**3, mp.mpf(0), mp.mpf(1)
            t -= remaining
        if rate == 0 or t == 0:
            return mp.mpf(0), mp.mpf(1), mp.mpf(1)
        active, refractory_mass, smooth = mp.exp(-rate * t), mp.mpf(0), mp.mpf(0)
        for n in range(1, int(mp.floor(t / h)) + 2):
            remaining = t - n * h
            if remaining > 0:
                active += mp.exp(-rate * remaining) * (rate * remaining)**n / mp.factorial(n)
            end = t - (n - 1) * h
            if end <= 0:
                continue
            low = max(mp.mpf(0), end - h)
            norm = mp.factorial(n - 1)
            refractory_mass += mp.gammainc(n, rate * low, rate * end) / norm
            for power, coefficient in ((3, 64), (4, -192), (5, 192), (6, -64)):
                integral = mp.fsum(
                    mp.binomial(power, j) * end**(power - j) * (-1)**j
                    * mp.gammainc(n + j, rate * low, rate * end) / rate**j / norm
                    for j in range(power + 1)
                )
                smooth += coefficient * integral / h**power
        return smooth, active, active + refractory_mass


def poisson_cycle_oracle(phases, duration, tail_target="1e-60", dps=80):
    """When h=1 and active_rate=m, the complete chain is a Poisson cycle."""
    with mp.workdps(dps):
        mean = mp.mpf(phases) * mp.mpf(duration)
        probabilities = [mp.mpf(0) for _ in range(phases + 1)]
        weight, index = mp.exp(-mean), 0
        while True:
            probabilities[index % (phases + 1)] += weight
            next_weight = weight * mean / (index + 1)
            if index + 2 > mean:
                tail_bound = next_weight / (1 - mean / (index + 2))
                if tail_bound <= mp.mpf(tail_target):
                    return probabilities, tail_bound, index + 1
            weight, index = next_weight, index + 1
            if index > 10000:
                raise RuntimeError("independent Poisson oracle budget exceeded")
