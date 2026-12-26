"""Finite-volume Uniform/Q24 observer; development candidate, not a native ABI.

Each hypothesis keeps seven joint masses on a fixed nuisance partition. Exact
polynomial integration in real arithmetic uses three-point Gauss quadrature
after every emission breakpoint. Floating-point roundoff and repeated density
projection remain approximation errors; no pointwise posterior guarantee is
claimed. Log weights keep very unlikely live hypotheses recoverable.
"""

from dataclasses import dataclass
import math

import numpy as np


@dataclass(frozen=True)
class State:
    contract: tuple
    steps: int
    log_weight: np.ndarray
    mass: np.ndarray  # hypothesis x bin x (density, first v/m/s, latest v/m/s)


def _readonly(values):
    values = np.ascontiguousarray(values, dtype=np.float64)
    values.flags.writeable = False
    return values


class BoundedUniformObserver:
    """One to eight declared hypotheses, 1--512 bins and at most 512 steps.

    Input is only current measured words and current visible payload. The
    instance has no family, truth, ideal-memory, or future-observation input.
    ``state_bytes`` counts arrays and an eight-byte step word, not Python
    objects, shared model constants, transient workspace, or a deployed codec.
    """

    def __init__(self, hypotheses, bins, max_steps=512):
        if type(bins) is not int or not 1 <= bins <= 512:
            raise ValueError("one to 512 nuisance bins")
        if type(max_steps) is not int or not 1 <= max_steps <= 512:
            raise ValueError("one to 512 causal updates")
        hypotheses = tuple(hypotheses)
        if not 1 <= len(hypotheses) <= 8 or len({h.name for h in hypotheses}) != len(hypotheses):
            raise ValueError("one to eight unique declared hypotheses")
        if len({(len(h.model.direction), h.model.quantum) for h in hypotheses}) != 1:
            raise ValueError("the same measured variables are required")
        self.hypotheses, self.bins, self.max_steps = hypotheses, bins, max_steps
        self.contract = (1, bins, max_steps, hypotheses)
        self.width = len(hypotheses[0].model.direction)
        self.quantum = hypotheses[0].model.quantum
        self.state_bytes = 8 * (len(hypotheses) * (7 * bins + 1) + 1)

    def initial_state(self, probability=None):
        count = len(self.hypotheses)
        p = np.ones(count) / count if probability is None else np.asarray(probability, dtype=float)
        if p.shape != (count,) or not np.isfinite(p).all() or np.any(p < 0) or abs(p.sum() - 1) > 1e-12:
            raise ValueError("finite probability simplex")
        log_weight = np.full(count, -np.inf)
        np.log(p, out=log_weight, where=p > 0)
        mass = np.zeros((count, self.bins, 7))
        mass[:, :, 0] = (p > 0)[:, None] / self.bins
        return State(self.contract, 0, _readonly(log_weight), _readonly(mass))

    def _validate_state(self, state):
        # This is an in-memory admission check, not a persistence codec or proof
        # that an external state was produced by an authorized predecessor.
        if not isinstance(state, State) or state.contract != self.contract:
            raise ValueError("observer state belongs to a different contract")
        if type(state.steps) is not int or not 0 <= state.steps < self.max_steps:
            raise ValueError("causal update budget exhausted")
        expected = (len(self.hypotheses), self.bins, 7)
        if not isinstance(state.mass, np.ndarray) or not isinstance(state.log_weight, np.ndarray):
            raise ValueError("observer state arrays required")
        if state.mass.shape != expected or state.log_weight.shape != (len(self.hypotheses),):
            raise ValueError("observer state shape")
        if state.mass.dtype != np.float64 or state.log_weight.dtype != np.float64:
            raise ValueError("float64 state required")
        if not np.isfinite(state.mass).all() or np.isnan(state.log_weight).any() or np.isposinf(state.log_weight).any():
            raise ValueError("finite masses and valid log weights")
        live = np.isfinite(state.log_weight)
        tolerance = 3e-12
        if not live.any() or abs(float(np.exp(state.log_weight).sum()) - 1) > tolerance:
            raise ValueError("normalized hypothesis weights required")
        mass, f = state.mass, state.mass[:, :, 0]
        if (np.any(f < -tolerance) or np.any(np.abs(f[live].sum(axis=1) - 1) > tolerance)
                or np.any(np.abs(mass[~live]) > tolerance)):
            raise ValueError("normalized live joint masses required")
        if np.any(np.abs(mass[:, :, 1] - mass[:, :, 4]) > tolerance):
            raise ValueError("paired memory presence must agree")
        for offset in (1, 4):
            v, m, s = (mass[:, :, offset + k] for k in range(3))
            if (np.any(v < -tolerance) or np.any(v > f + tolerance)
                    or np.any(s < -tolerance) or np.any(s > v + tolerance)
                    or np.any(np.abs(m) > v + tolerance) or np.any(m * m > v * s + tolerance)):
                raise ValueError("bounded target moment cone required")

    def _emission(self, model, words):
        """Bin-average likelihood times Q**width, using every true kink."""
        quantum = model.quantum
        a = float(model.nuisance_half_width) * quantum
        b = float(model.sensor_half_width) * quantum
        means = np.asarray(model.means, dtype=float) * quantum
        direction = np.asarray(model.direction, dtype=float)
        edges = np.linspace(-a, a, self.bins + 1)
        # Work in integer-word coordinates to retain the narrow Q24 bin edges.
        cuts = [edges]
        for half in (-0.5, 0.5):
            for endpoint in (-b, b):
                points = ((words[None, :] + half - means - endpoint) / direction).ravel()
                cuts.append(points[(points > -a) & (points < a)])
        cuts = np.unique(np.concatenate(cuts))
        lower, upper = cuts[:-1], cuts[1:]
        midpoint = (lower + upper) / 2
        halfwidth = (upper - lower) / 2
        nodes = midpoint[:, None] + halfwidth[:, None] * np.asarray([-math.sqrt(3 / 5), 0, math.sqrt(3 / 5)])
        centers = means[None, None, :, :] + nodes[:, :, None, None] * direction
        lo = words[None, None, None, :] - 0.5 - centers
        hi = words[None, None, None, :] + 0.5 - centers
        overlap_words = np.maximum(0, np.minimum(b, hi) - np.maximum(-b, lo))
        likelihood = np.prod(overlap_words / (2 * float(model.sensor_half_width)), axis=-1)
        integral = halfwidth[:, None] * np.einsum("sne,n->se", likelihood, np.asarray([5 / 9, 8 / 9, 5 / 9]))
        result = np.zeros((self.bins, 3))
        bin_id = np.clip(np.searchsorted(edges, midpoint, side="right") - 1, 0, self.bins - 1)
        np.add.at(result, bin_id, integral / (2 * a / self.bins))
        return result

    def step(self, state, words, payload_code):
        self._validate_state(state)
        words = np.asarray(words)
        if words.shape != (self.width,) or words.dtype.kind not in "iu" or np.any(words < -(1 << 31)) or np.any(words >= (1 << 31)):
            raise ValueError("bounded signed measurement words")
        if type(payload_code) is not int or not -2048 <= payload_code <= 2048:
            raise ValueError("visible integer payload in [-2048,2048]")
        output = np.zeros_like(state.mass)
        joint_log = np.full_like(state.log_weight, -np.inf)
        events = np.zeros((len(self.hypotheses), 3))
        cache = {}
        payload = payload_code / 2048
        for index, hypothesis in enumerate(self.hypotheses):
            if not np.isfinite(state.log_weight[index]):
                continue
            model = hypothesis.model
            if model not in cache:
                cache[model] = self._emission(model, words)
            probabilities = (1, 0, 0) if hypothesis.event_law == "hold_suffix" and state.steps else model.event_prior
            likelihood = cache[model] * np.asarray(probabilities, dtype=float)
            prior = state.mass[index]
            if hypothesis.noise_mode == "iid":
                prior = np.broadcast_to(prior.sum(axis=0) / self.bins, prior.shape)
            f, vf, mf, sf, vl, ml, sl = prior.T
            h, w, r = likelihood.T
            empty_write = w * (f - vf)
            next_mass = np.column_stack((
                f * (h + w + r), h * vf + w * f,
                (h + w) * mf + empty_write * payload,
                (h + w) * sf + empty_write * payload ** 2,
                h * vl + w * f, h * ml + w * f * payload,
                h * sl + w * f * payload ** 2,
            ))
            evidence = float(next_mass[:, 0].sum())
            if evidence == 0:
                continue
            if evidence < 0 or not math.isfinite(evidence):
                raise ArithmeticError("invalid evidence")
            output[index] = next_mass / evidence
            events[index] = (prior[:, :1] * likelihood).sum(axis=0) / evidence
            joint_log[index] = state.log_weight[index] + math.log(evidence)
        maximum = float(joint_log.max())
        if not math.isfinite(maximum):
            raise ValueError("no representable evidence under declared approximation")
        log_evidence = maximum + math.log(float(np.exp(joint_log - maximum).sum()))
        log_weight = joint_log - log_evidence
        weights = np.exp(log_weight)
        state_next = State(self.contract, state.steps + 1, _readonly(log_weight), _readonly(output))
        return state_next, {
            "profile_probability": weights,
            "event_probability": weights @ events,
            "moments": (weights @ output[:, :, 1:].sum(axis=1)).reshape(2, 3),
            "log_evidence": log_evidence - self.width * math.log(self.quantum),
        }
