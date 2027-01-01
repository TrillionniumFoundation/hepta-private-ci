"""Independent exact-count and continuous-rate oracles; no candidate imports."""

from dataclasses import dataclass
from fractions import Fraction
from math import comb, exp, isfinite

import numpy as np
from scipy.integrate import quad_vec
from scipy.linalg import expm


F = Fraction


def _emission(values):
    rows = tuple(tuple(tuple(F.from_float(float(x)) for x in row)
                       for row in sensor) for sensor in values)
    if len(rows) != 3 or any(len(s) != 2 or any(len(r) != 4 for r in s) for s in rows):
        raise ValueError("three sensors, two outcomes, four phases required")
    if any(not 0 < x <= 1 for s in rows for row in s for x in row):
        raise ValueError("positive probability emission required")
    if any(s[0][i] + s[1][i] != 1 for s in rows for i in range(4)):
        raise ValueError("actual emission pairs must be exactly complementary")
    return rows


def _ticks(value):
    if type(value) is not int or value < 0:
        raise ValueError("nonnegative integer eighth-second ticks required")
    return value


@dataclass(frozen=True)
class ExactState:
    w: tuple
    ticks: int
    lost_lo: Fraction
    lost_hi: Fraction
    cumulative: Fraction


class Exact:
    """Direct binomial/power formula, with exact unnormalized evidence scale."""

    def __init__(self, cap, emission):
        if type(cap) is not int or not 0 <= cap <= 256:
            raise ValueError("cap must be an integer in 0..256")
        self.cap, self.emission = cap, _emission(emission)

    def initial(self):
        rows = ((F(1, 4),) * 4,) + ((F(0),) * 4,) * self.cap
        return ExactState(rows, 0, F(0), F(0), F(0))

    def predict(self, state, delta_ticks):
        delta_ticks = _ticks(delta_ticks)
        if len(state.w) != self.cap + 1:
            raise ValueError("state and count cap differ")
        if delta_ticks == 0:
            return state
        p = F(16 + state.ticks, 16 + state.ticks + delta_ticks)
        q = 1 - p
        out = [[F(0) for _ in range(4)] for _ in range(self.cap + 1)]
        for n, row in enumerate(state.w):
            if not any(row):
                continue
            a = 2 + n
            for k in range(self.cap - n + 1):
                probability = F(comb(a + k - 1, k)) * p**a * q**k
                for phase in range(4):
                    out[n + k][(phase + k) % 4] += row[phase] * probability
        old_mass = sum((sum(row, F(0)) for row in state.w), F(0))
        new_mass = sum((sum(row, F(0)) for row in out), F(0))
        lost = old_mass - new_mass
        assert lost >= 0 and new_mass + lost == old_mass
        ticks = state.ticks + delta_ticks
        p0, q0 = F(16, 16 + ticks), F(ticks, 16 + ticks)
        prior_tail = 1 - sum((F(n + 1) * p0**2 * q0**n
                              for n in range(self.cap + 1)), F(0))
        cumulative = state.cumulative + lost
        upper = min(state.lost_hi + lost, cumulative, prior_tail)
        assert 0 <= state.lost_lo + lost <= upper and cumulative <= prior_tail
        return ExactState(tuple(map(tuple, out)), ticks, state.lost_lo + lost,
                          upper, cumulative)

    def observe(self, state, delta_ticks, sensor_idx, y):
        if (type(sensor_idx) is not int or not 0 <= sensor_idx < 3
                or type(y) is not int or y not in (-1, 1)):
            raise ValueError("sensor index 0..2 and observation -1/+1 required")
        predicted = self.predict(state, delta_ticks)
        likelihood = self.emission[sensor_idx][int(y > 0)]
        rows = tuple(tuple(x * likelihood[i] for i, x in enumerate(row))
                     for row in predicted.w)
        return ExactState(rows, predicted.ticks,
                          predicted.lost_lo * min(likelihood),
                          predicted.lost_hi * max(likelihood), predicted.cumulative)


def integrate(events, emission, horizon_ticks=(2, 8)):
    """Gamma(2,rate=2) integral on [0,32]; quadrature error is an estimate."""
    actual = np.array(_emission(emission), dtype=np.float64)
    events = tuple(events)
    horizons = tuple(_ticks(t) for t in horizon_ticks)
    if len(horizons) != 2:
        raise ValueError("two forecast horizons required")
    for dt, sensor, observation in events:
        _ticks(dt)
        if (type(sensor) is not int or not 0 <= sensor < 3
                or type(observation) is not int or observation not in (-1, 1)):
            raise ValueError("invalid fixed event")
    generator = -np.eye(4)
    for source in range(4):
        generator[(source + 1) % 4, source] = 1.0
    durations = set(horizons) | {dt for dt, _, _ in events}

    def joint(rate):
        transition = {dt: expm(generator * (rate * dt / 8.0)) for dt in durations}
        weights = np.full(4, 0.25)
        for dt, sensor, observation in events:
            weights = (transition[dt] @ weights) * actual[sensor, int(observation > 0)]
        masses = [weights.sum()]
        masses.extend((transition[dt] @ weights)[:2].sum() for dt in horizons)
        return np.asarray(masses) * (4.0 * rate * exp(-2.0 * rate))

    values, error = quad_vec(joint, 0.0, 32.0, epsabs=1e-18, epsrel=1e-11)
    evidence = float(values[0])
    if not np.isfinite(values).all() or evidence <= 0 or not isfinite(error):
        raise ArithmeticError("invalid independent quadrature result")
    return {"evidence": evidence, "plus": (values[1:] / evidence).tolist(),
            "joint_plus": values[1:].tolist(), "quad_error": float(error),
            "prior_tail": exp(-64.0) * 65.0,
            "horizon_ticks": list(horizons), "quad_error_is_estimate": True}
