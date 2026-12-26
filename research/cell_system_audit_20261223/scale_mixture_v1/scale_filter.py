"""Causal mixture of fixed scale models; no labels, family or future input."""
from dataclasses import dataclass, replace
from fractions import Fraction as F
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "matched_training_v1"))
from observer import MatchedObserver


@dataclass(frozen=True)
class ScaleState:
    contract: tuple
    components: tuple
    log_weight: np.ndarray


def readonly(values):
    result = np.ascontiguousarray(values, dtype=np.float64)
    result.flags.writeable = False
    return result


def scaled_hypotheses(base, scale):
    if not isinstance(scale, F) or scale <= 0:
        raise ValueError("explicit positive rational scale")
    return tuple(replace(h, name=f"scale_{scale}_{h.name}", model=replace(
        h.model, nuisance_half_width=h.model.nuisance_half_width * scale,
        sensor_half_width=h.model.sensor_half_width * scale)) for h in base)


class ScaleMixtureObserver:
    """One episode-constant scale, with a declared prior over at most four values.

    Each scale retains the original four time hypotheses and its own sufficient
    memory moments. The outer posterior is evidence-weighted, never a vote or
    average of separately chosen actions. Finite-bin approximation remains.
    """

    def __init__(self, base, bins, core, eta, scales=(F(1), F(2), F(4)), prior=None, max_steps=512, word_bits=32):
        scales = tuple(scales)
        if (not 1 <= len(scales) <= 4 or len(set(scales)) != len(scales)
                or any(not isinstance(x, F) or x <= 0 for x in scales)):
            raise ValueError("one to four distinct positive rational scales")
        prior = tuple(F(1, len(scales)) for _ in scales) if prior is None else tuple(prior)
        if (len(prior) != len(scales) or any(not isinstance(x, F) or x <= 0 for x in prior)
                or sum(prior) != 1):
            raise ValueError("strictly positive exact rational scale prior")
        self.observers = tuple(MatchedObserver(scaled_hypotheses(base, scale), bins, core, eta,
                                               max_steps=max_steps, word_bits=word_bits) for scale in scales)
        self.scales, self.prior = scales, prior
        self.contract = ("hepta-scale-mixture-v1", scales, prior, tuple(o.contract for o in self.observers))

    def initial_state(self):
        return ScaleState(self.contract, tuple(o.initial_state() for o in self.observers),
                          readonly(np.log([float(x) for x in self.prior])))

    def state_array_bytes(self, state):
        return state.log_weight.nbytes + sum(x.mass.nbytes + x.log_weight.nbytes for x in state.components)

    def step(self, state, words, payload_code):
        if not isinstance(state, ScaleState) or state.contract != self.contract:
            raise ValueError("state belongs to another scale contract")
        if (not isinstance(state.log_weight, np.ndarray) or state.log_weight.dtype != np.float64
                or state.log_weight.shape != (len(self.observers),)
                or not np.isfinite(state.log_weight).all()
                or abs(float(np.exp(state.log_weight).sum()) - 1) >= 3e-12
                or len(state.components) != len(self.observers)
                or len({x.steps for x in state.components}) != 1):
            raise ValueError("aligned live component states and normalized scale posterior")
        next_components, outputs = [], []
        for observer, component in zip(self.observers, state.components):
            next_component, output = observer.step(component, words, payload_code)
            next_components.append(next_component)
            outputs.append(output)
        joint = state.log_weight + np.asarray([x["log_evidence"] for x in outputs])
        maximum = float(joint.max())
        log_evidence = maximum + math.log(float(np.exp(joint - maximum).sum()))
        log_weight = joint - log_evidence
        weights = np.exp(log_weight)
        output = {"event_probability": weights @ np.stack([x["event_probability"] for x in outputs]),
                  "moments": np.einsum("k,kij->ij", weights, np.stack([x["moments"] for x in outputs])),
                  "log_evidence": log_evidence,
                  "outlier_responsibility": float(weights @ [x["outlier_responsibility"] for x in outputs]),
                  "scale_probability": weights.copy()}
        if (not np.isfinite(log_evidence) or not np.isfinite(output["moments"]).all()
                or abs(float(output["event_probability"].sum()) - 1) >= 3e-12
                or not 0 <= output["outlier_responsibility"] <= 1 + 3e-12):
            raise ArithmeticError("invalid combined predictive distribution")
        return ScaleState(self.contract, tuple(next_components), readonly(log_weight)), output


def state_peak(observer, state):
    from run_pair import state_peak as component_peak
    if isinstance(state, ScaleState):
        return max(abs(float(np.exp(state.log_weight).sum()) - 1),
                   *(component_peak(x) for x in state.components))
    return component_peak(state)


def state_array_bytes(observer, state):
    if isinstance(state, ScaleState):
        return observer.state_array_bytes(state)
    return state.mass.nbytes + state.log_weight.nbytes
