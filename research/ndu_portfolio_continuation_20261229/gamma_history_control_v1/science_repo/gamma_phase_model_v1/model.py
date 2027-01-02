"""Bounded positive Gamma/phase mixture; no fitting, no weight updates."""
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import json
from pathlib import Path

import numpy as np

WEIGHTS_SHA = "e26f498a27904255cc8f620e459def05095633b28cb6f008e7c8e434be853b9b"


def down(value):
    return np.maximum(0.0, np.nextafter(value, -np.inf))


def up(value):
    return np.nextafter(value, np.inf)


def add_lower(left, right):
    return np.maximum(np.maximum(left, right), down(left + right))


def sum_bounds(lower, upper):
    lo, hi = np.asarray(lower).ravel(), np.asarray(upper).ravel()
    while len(lo) > 1:
        if len(lo) % 2:
            lo, hi = np.append(lo, 0.0), np.append(hi, 0.0)
        lo = add_lower(lo[::2], lo[1::2])
        hi = up(hi[::2] + hi[1::2])
    return float(lo[0]), float(hi[0])


def power_bounds(lo, hi, exponent):
    out_lo, out_hi = 1.0, 1.0
    while exponent:
        if exponent % 2:
            out_lo, out_hi = down(out_lo * lo), up(out_hi * hi)
        exponent //= 2
        if exponent:
            lo, hi = down(lo * lo), up(hi * hi)
    return float(out_lo), float(out_hi)


def prior_tail_bounds(cap, ticks):
    if ticks == 0:
        return 0.0, 0.0
    p, q = 16.0 / (16 + ticks), ticks / (16 + ticks)
    lo, hi = power_bounds(down(q), up(q), cap + 1)
    factor_lo = add_lower(1.0, down((cap + 1) * down(p)))
    factor_hi = up(1.0 + up((cap + 1) * up(p)))
    return float(down(lo * factor_lo)), min(1.0, float(up(hi * factor_hi)))


@lru_cache(maxsize=8)
def nb_kernel(cap, ticks, delta):
    """Integer-shape positive recurrence, including a positive finite tail sum."""
    p, q = (16 + ticks) / (16 + ticks + delta), delta / (16 + ticks + delta)
    pl, ph, ql, qh = down(p), up(p), down(q), up(q)
    powers_p_lo, powers_p_hi = np.ones(cap + 3), np.ones(cap + 3)
    powers_q_lo, powers_q_hi = np.ones(cap + 2), np.ones(cap + 2)
    for j in range(1, cap + 3):
        powers_p_lo[j] = down(powers_p_lo[j - 1] * pl)
        powers_p_hi[j] = up(powers_p_hi[j - 1] * ph)
        if j <= cap + 1:
            powers_q_lo[j] = down(powers_q_lo[j - 1] * ql)
            powers_q_hi[j] = up(powers_q_hi[j - 1] * qh)
    lower, upper = np.zeros((cap + 1, cap + 1)), np.zeros((cap + 1, cap + 1))
    vl, vh = powers_p_lo[2:], powers_p_hi[2:]
    for k in range(cap + 1):
        n = np.arange(cap - k + 1)
        if k:
            factor = (n + k + 1) / k
            vl = down(down(vl[:-1] * ql) * down(factor))
            vh = up(up(vh[:-1] * qh) * up(factor))
        lower[n + k, n], upper[n + k, n] = vl, vh
    n = np.arange(cap + 1)
    m = cap - n + 1
    tl, th = powers_q_lo[m].copy(), powers_q_hi[m].copy()
    tail_lo, tail_hi = tl.copy(), th.copy()
    for j in range(1, cap + 2):
        active = n >= j - 1
        factor = (m[active] + j - 1) / j
        tl[active] = down(down(tl[active] * pl) * down(factor))
        th[active] = up(up(th[active] * ph) * up(factor))
        tail_lo[active] = add_lower(tail_lo[active], tl[active])
        tail_hi[active] = up(tail_hi[active] + th[active])
    tail_hi = np.minimum(tail_hi, 1.0)
    for value in (lower, upper, tail_lo, tail_hi):
        value.setflags(write=False)
    return lower, upper, tail_lo, tail_hi


@dataclass(frozen=True)
class State:
    model_id: str
    ticks: int
    lower: np.ndarray
    upper: np.ndarray
    lost_lower: float = 0.0
    lost_upper: float = 0.0
    cumulative_lower: float = 0.0
    cumulative_upper: float = 0.0

    def __post_init__(self):
        self.lower.setflags(write=False)
        self.upper.setflags(write=False)


class Model:
    def __init__(self, cap=256, weights_path=None):
        if type(cap) is not int or not 0 <= cap <= 256:
            raise ValueError("cap outside declared bounded profile")
        raw = Path(weights_path or Path(__file__).with_name("weights_source.json")).read_bytes()
        if hashlib.sha256(raw).hexdigest() != WEIGHTS_SHA:
            raise ValueError("frozen emission artifact mismatch")
        weights = json.loads(raw)
        self.emission = np.frombuffer(bytes.fromhex(weights["emission_f32_le"]), dtype="<f4").astype(float).reshape(3, 2, 4)
        self.emission.setflags(write=False)
        if not np.all(self.emission.sum(axis=1) == 1.0) or not np.all((self.emission > 0) & (self.emission < 1)):
            raise ValueError("invalid discrete emission")
        self.sensors, self.cap = tuple(weights["sensors"]), cap
        self.model_id = hashlib.sha256(f"gamma-phase-v1:alpha=2:beta_ticks=16:cap={cap}:{WEIGHTS_SHA}".encode()).hexdigest()

    def initial(self):
        weights = np.zeros((self.cap + 1, 4))
        weights[0] = 0.25
        return State(self.model_id, 0, weights, weights.copy())

    def validate(self, state):
        if (state.model_id != self.model_id or type(state.ticks) is not int
                or not 0 <= state.ticks <= 4096
                or any(not isinstance(a, np.ndarray) or a.dtype != np.dtype("float64")
                       or a.shape != (self.cap + 1, 4) for a in (state.lower, state.upper))):
            raise ValueError("state/profile mismatch")
        for lo, hi in ((state.lower, state.upper), (state.lost_lower, state.lost_upper),
                       (state.cumulative_lower, state.cumulative_upper)):
            if not np.all(np.isfinite(lo)) or not np.all(np.isfinite(hi)) or not np.all((lo >= 0) & (hi >= lo)):
                raise ValueError("invalid interval state")

    def predict(self, state, delta_ticks):
        self.validate(state)
        if type(delta_ticks) is not int or not 0 <= delta_ticks <= 64 or state.ticks + delta_ticks > 4096:
            raise ValueError("time outside bounded numeric profile")
        if delta_ticks == 0:
            return state
        kl, kh, tl, th = nb_kernel(self.cap, state.ticks, delta_ticks)
        lower, upper = np.zeros_like(state.lower), np.zeros_like(state.upper)
        for n in range(self.cap + 1):
            k = np.arange(self.cap - n + 1)
            phase = (np.arange(4)[None, :] - k[:, None]) % 4
            left = down(kl[n:, n, None] * state.lower[n, phase])
            right = up(kh[n:, n, None] * state.upper[n, phase])
            lower[n:] = add_lower(lower[n:], left)
            upper[n:] = up(upper[n:] + right)
        dl, dh = sum_bounds(down(state.lower * tl[:, None]), up(state.upper * th[:, None]))
        ticks = state.ticks + delta_ticks
        prior_hi = prior_tail_bounds(self.cap, ticks)[1]
        cl = float(add_lower(state.cumulative_lower, dl))
        ch = max(state.cumulative_upper, min(float(up(state.cumulative_upper + dh)), prior_hi))
        out = State(self.model_id, ticks, lower, upper,
                    float(add_lower(state.lost_lower, dl)),
                    min(float(up(state.lost_upper + dh)), ch, prior_hi), cl, ch)
        self.validate(out)
        return out

    def observe(self, state, delta_ticks, sensor, observation):
        if (type(sensor) is not int or not 0 <= sensor < 3
                or type(observation) is not int or observation not in (-1, 1)):
            raise ValueError("invalid sensor observation")
        predicted = self.predict(state, delta_ticks)
        likelihood = self.emission[sensor, int(observation > 0)]
        out = State(self.model_id, predicted.ticks,
                    down(predicted.lower * likelihood), up(predicted.upper * likelihood),
                    float(down(predicted.lost_lower * likelihood.min())),
                    min(float(up(predicted.lost_upper * likelihood.max())), predicted.cumulative_upper),
                    predicted.cumulative_lower, predicted.cumulative_upper)
        self.validate(out)
        return out

    def summarize(self, state):
        self.validate(state)
        sl, sh = sum_bounds(state.lower, state.upper)
        al, ah = sum_bounds(state.lower[:, :2], state.upper[:, :2])
        if sl <= 0:
            raise ValueError("retained evidence lower bound is zero")
        du = state.lost_upper
        probability = [float(down(al / up(sh + du))),
                       min(1.0, float(up(up(ah + du) / add_lower(sl, du))))]
        retained = [float(down(al / sh)), min(1.0, float(up(ah / sl)))]
        midpoint = (state.lower + state.upper) * 0.5
        return {"ticks": state.ticks, "retained_joint": [sl, sh],
                "lost_joint": [state.lost_lower, du],
                "cumulative_first_exit": [state.cumulative_lower, state.cumulative_upper],
                "prior_tail": list(prior_tail_bounds(self.cap, state.ticks)),
                "p_plus_interval": probability, "interval_width": probability[1] - probability[0],
                "truncation_mass_upper": min(1.0, float(up(du / add_lower(sl, du)))),
                "retained_numerical_width": retained[1] - retained[0],
                "retained_conditioned_p_plus": float(midpoint[:, :2].sum() / midpoint.sum())}
