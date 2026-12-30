"""Run the short-clock counterexample and independent integer checks."""
from fractions import Fraction
import json

import numpy as np

if __package__:
    from .hia_compensated import CompensatedTheta, D, S, _carry
    from .hia_theta import ThetaMemory
else:
    from hia_compensated import CompensatedTheta, D, S, _carry
    from hia_theta import ThetaMemory


def _round(value, scale):
    q, r = divmod(value, scale)
    return q + int(r * 2 > scale or (r * 2 == scale and q % 2))


def _check(condition):
    if not condition:
        raise AssertionError("Compensated theta arithmetic failed")


def corrections():
    rng = np.random.default_rng(957)
    xs = [0, 1, S // 2, D // 2 - 1, D // 2, D - 1, D]
    count = 0
    for i in range(2048):
        xs.append((int(rng.integers(S)) << 48) + int(rng.integers(S)))
    for value in xs:
        a = _round(value, S)
        for gain in (0, 1, D // 2 - 1, D // 2, D // 2 + 1, D - 1, D,
                     (int(rng.integers(S)) << 48) + int(rng.integers(S))):
            t = _round(gain, S)
            for b in (0, 1, S, int(rng.integers(S))):
                w = _round((S - t) * a + b * t, S)
                high, low = _carry(a, value - a * S, b, t, gain - t * S, w)
                oracle = _round((D - gain) * value + b * S * gain, D)
                _check(high * S + low == oracle and high == _round(oracle, S))
                count += 1
    return count


def stream():
    duration = 1e-5
    profile = CompensatedTheta()
    plain = ThetaMemory(1e-6, backend="hia48")
    effective = -np.expm1(-profile.rates * duration)
    frozen = np.rint(effective * S) == 0
    profile.step(1.0, duration)
    plain.step(1.0, duration)
    q96_states = profile.high.astype(object) * S + profile.residual
    _check(np.all(q96_states > 0) and np.all(plain._state[frozen] == 0))
    tiny_value = int(q96_states[0])
    _check(tiny_value == round(float(effective[0]) * D))
    profile.reset()
    rng = np.random.default_rng(921)
    ref = np.zeros((2, len(profile.rates)), dtype=object)
    total = 0
    for k in range(200):
        x = [0.0, 1.0] if k % 11 == 0 else rng.random(2).tolist()
        dt = (0.0, 0.125, 1e-5, 3e-16, 30)[k % 5]
        profile.step(x, dt)
        gains = [round(float(g) * D) for g in -np.expm1(-profile.rates * dt)]
        for i in range(2):
            b = round(x[i] * S)
            for j, gain in enumerate(gains):
                ref[i, j] = _round(ref[i, j] * (D - gain) + b * S * gain, D)
                total += 1
        _check(np.array_equal(ref, profile.high.astype(object) * S + profile.residual))
    smaller = 1e-18
    frozen96 = int(sum(round(float(g) * D) == 0
                       for g in -np.expm1(-profile.rates * smaller)))
    _check(frozen96 > 0)
    return {
        "native_high_limb_calls": profile.native_calls + plain.native_calls,
        "duration": duration, "frozen_q48_modes": int(frozen.sum()),
        "q96_modes_with_zero_unit_response": int((q96_states == 0).sum()),
        "q96_smallest_response_numerator": tiny_value,
        "oracle_checked_states": total, "oracle_mismatches": 0,
        "smaller_duration": smaller, "frozen_q96_modes_at_smaller_duration": frozen96,
    }


def unit_step_bounds(rho):
    """Finite-horizon comparison by inequality, no simulation of 10**23 steps."""
    dt, horizon, m = 1e-5, 10**23, 32
    profile = CompensatedTheta(rho=rho)
    plain = ThetaMemory(1e-6, rho=rho, backend="hia48")
    plain.step(1.0, dt)
    profile.step(1.0, dt)
    gains = [float(v) for v in -np.expm1(-profile.rates * dt)]
    mass = [Fraction.from_float(float(w)) for w in profile.weights]
    q48 = [round(g * S) for g in gains]
    q96 = [round(g * D) for g in gains]
    _check(all(g > 0 for g in q96))
    _check(np.array_equal(plain._state, q48))
    _check(np.array_equal(profile.high.astype(object) * S + profile.residual, q96))
    lower = sum(w for w, g in zip(mass, q48) if not g) / sum(mass)
    # For the normalized positive weighted deficit, g is the Q96 gain numerator.
    # exp(-n*g/D) <= (1+n*g/(m*D))**(-m), so only rational operations remain.
    upper = sum(w * min(1, Fraction(m * D, m * D + horizon * g)**m + Fraction(1, 2 * g))
                for w, g in zip(mass, q96)) / sum(mass)
    _check(upper < lower)
    if rho == 1e-5:
        _check(lower > Fraction(59, 100) and upper < Fraction(1, 1000))
    return {
        "rho": rho, "duration": dt, "theoretical_steps": str(horizon),
        "native_high_limb_calls_first_step_only": profile.native_calls + plain.native_calls,
        "frozen_q48_modes": q48.count(0), "frozen_q96_modes": q96.count(0),
        "min_q96_gain_numerator": min(q96),
        "q48_deficit_lower_approx": float(lower), "q96_deficit_upper_approx": float(upper),
    }


if __name__ == "__main__":
    print(json.dumps({"host_correction_oracles": corrections(), "stream": stream(),
                      "derived_bounds": [unit_step_bounds(rho) for rho in (1, 1e-5)]}, indent=2))
