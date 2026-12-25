"""Analytic chart adapters; the HCSN feature map is imported unchanged from V3."""

import numpy as np
from scipy.special import expit, logsumexp

from ..physical_target_v3.operators import physical_features, physical_jacobian


class Chart:
    def __init__(self, kind, dimension, protocol):
        self.kind = kind
        self.dimension = int(dimension)
        self.protocol = protocol
        if kind not in ("linear_qualification", "hcsn_two_event"):
            raise ValueError("unknown chart")
        if kind == "hcsn_two_event" and self.dimension % 4:
            raise ValueError("HCSN requires four coordinates per population")

    def state(self, latent):
        latent = np.asarray(latent, dtype=np.float64)
        if latent.ndim != 2 or latent.shape[0] != self.dimension:
            raise ValueError("latent shape mismatch")
        probability = expit(latent)
        if not np.isfinite(latent).all() or np.any(probability <= 0) or np.any(probability >= 1):
            raise ValueError("finite, strictly interior sigmoid coordinates required")
        if self.kind == "linear_qualification":
            return {"latent": latent, "probability": probability,
                    "physical": probability.copy(), "raw": latent.copy()}
        population = self.dimension // 4
        box = self.protocol["physical_box"]
        lower = np.asarray(box["lower"], dtype=np.float64)[None, :, None]
        width = (np.asarray(box["upper"], dtype=np.float64)
                 - np.asarray(box["lower"], dtype=np.float64))[None, :, None]
        physical = lower + width * probability.reshape(population, 4, -1)
        physical_protocol = {"dimensions": {"populations": population},
                             "physical_box": box, "physics": self.protocol["physics"]}
        raw = physical_features(physical, physical_protocol)
        return {"latent": latent, "probability": probability,
                "physical": physical, "raw": raw}

    def jacobians(self, state):
        count = state["latent"].shape[1]
        result = np.zeros((count, self.dimension, self.dimension), dtype=np.float64)
        if self.kind == "linear_qualification":
            result[:] = np.eye(self.dimension)
            return result
        width = (np.asarray(self.protocol["physical_box"]["upper"])
                 - np.asarray(self.protocol["physical_box"]["lower"]))
        horizon = self.protocol["physics"]["horizon"]
        reset = self.protocol["physics"]["reset_margin"]
        for sample in range(count):
            for population in range(self.dimension // 4):
                block = slice(4 * population, 4 * population + 4)
                physical_j = physical_jacobian(
                    state["physical"][population, :, sample], horizon, reset)
                p = state["probability"][block, sample]
                result[sample, block, block] = physical_j * (width * p * (1 - p))[None, :]
        if not np.isfinite(result).all():
            raise ValueError("nonfinite analytic Jacobian")
        return result


def outputs(raw, readout, bias, labels):
    logits = readout @ raw + bias[:, None]
    normalizer = logsumexp(logits, axis=0)
    probability = np.exp(logits - normalizer)
    ce = normalizer - logits[labels, np.arange(labels.size)]
    margin = []
    pairs = []
    for sample, truth in enumerate(labels):
        for other in range(readout.shape[0]):
            if other != truth:
                margin.append(logits[truth, sample] - logits[other, sample])
                pairs.append((sample, other))
    margin = np.asarray(margin)
    if not all(np.isfinite(value).all() for value in (logits, probability, ce, margin)):
        raise ValueError("nonfinite logits, probabilities, margins, or CE")
    return {"logits": logits, "probability": probability, "ce": ce,
            "margin": margin, "pairs": np.asarray(pairs, dtype=np.int64)}
