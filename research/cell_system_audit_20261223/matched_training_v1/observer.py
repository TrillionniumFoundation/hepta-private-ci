"""Matched information, explicit contamination, and rejection-domain semantics."""
from fractions import Fraction as F
import math
from pathlib import Path
import sys

import numpy as np
from scipy.special import log_ndtr

HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parents[1] / "cell_system_audit_20261222" / "state_risk_v1"
sys.path.insert(0, str(REFERENCE))
sys.path.insert(0, str(HERE.parent / "bounded_uniform_v1"))
from bounded_filter import BoundedUniformObserver
from uniform_filter_v1.quantized_filter import UniformModel
from uniform_mixture_v1.mixture_filter import Hypothesis


def gaussian_word_scaled(words, centers, sigma, quantum):
    """Q times Gaussian probability of the ordinary nearest-rounding bin.

    No endpoint clipping or conditional renormalization on legal words. The
    missing legal-domain mass belongs to the explicit OVERFLOW symbol.
    """
    lower = (np.asarray(words) - .5 - centers * quantum) / (quantum * sigma)
    upper = (np.asarray(words) + .5 - centers * quantum) / (quantum * sigma)
    reflect = lower + upper >= 0
    high = np.where(reflect, -lower, upper)
    low = np.where(reflect, -upper, lower)
    log_high, log_low = log_ndtr(high), log_ndtr(low)
    difference = log_low - log_high
    if np.any(difference > 0):
        raise ArithmeticError("Gaussian CDF interval ordering")
    mass = np.exp(log_high) * (-np.expm1(difference))
    if not np.isfinite(mass).all() or np.any(mass < 0) or np.any(mass > 1 + 3e-12):
        raise ArithmeticError("invalid Gaussian interval probability")
    return quantum * mass


def hypotheses_from_parameters(parameters):
    if parameters["schema"] != "hepta.matched-training.parameters.v1":
        raise ValueError("parameter schema")
    model = UniformModel(
        means=tuple(tuple(F(x) for x in row) for row in parameters["means_exact"]),
        direction=tuple(parameters["direction_declared"]),
        nuisance_half_width=F.from_float(float.fromhex(parameters["nuisance_half_width_hex"])),
        sensor_half_width=F.from_float(float.fromhex(parameters["sensor_half_width_hex"])),
        event_prior=tuple(F(x) for x in parameters["mixed_event_prior_declared"]),
        quantum=parameters["quantum"],
    )
    modes = tuple(tuple(x) for x in parameters["time_hypotheses_declared"])
    if modes != tuple((n, e) for n in ("iid", "shared") for e in ("mixed", "hold_suffix")):
        raise ValueError("common four-hypothesis declaration")
    if model.event_prior != (F(1, 3),) * 3:
        raise ValueError("balanced T does not identify deployment event frequencies")
    return tuple(Hypothesis("fitted_" + n + "_" + e, n, e, model) for n, e in modes)


class MatchedObserver(BoundedUniformObserver):
    def __init__(self, hypotheses, bins, core, eta, word_bits=32, nuisance_nodes=16, max_steps=512):
        if core not in ("uniform", "gaussian") or not isinstance(eta, F) or not 0 <= eta <= 1:
            raise ValueError("explicit core and rational contamination probability")
        if type(word_bits) is not int or not 2 <= word_bits <= 32 or nuisance_nodes != 16:
            raise ValueError("declared word domain and sixteen nuisance quadrature nodes")
        super().__init__(hypotheses, bins, max_steps)
        self.core, self.eta, self.word_bits = core, eta, word_bits
        self.gauss_nodes, self.gauss_weights = np.polynomial.legendre.leggauss(nuisance_nodes)
        self.background_scaled = (self.quantum / (1 << word_bits)) ** self.width
        self.contract = ("matched-contamination-v1", core, eta, word_bits, nuisance_nodes, self.contract)

    def _emission(self, model, words):
        if self.core == "uniform":
            core = super()._emission(model, words)
        else:
            a, sigma = float(model.nuisance_half_width), float(model.sensor_half_width) / math.sqrt(3)
            edges = np.linspace(-a, a, self.bins + 1)
            nodes = (edges[:-1, None] + edges[1:, None]) / 2
            nodes = nodes + (edges[1:, None] - edges[:-1, None]) * self.gauss_nodes[None, :] / 2
            centers = (np.asarray(model.means, dtype=float)[None, None, :, :]
                       + nodes[:, :, None, None] * np.asarray(model.direction))
            coordinate_mass = gaussian_word_scaled(words[None, None, None, :], centers, sigma, model.quantum)
            core = np.einsum("n,bne->be", self.gauss_weights, coordinate_mass.prod(axis=-1)) / 2
        return (1 - float(self.eta)) * core + float(self.eta) * self.background_scaled

    def step(self, state, words, payload_code):
        words = np.asarray(words)
        if (words.shape != (self.width,) or words.dtype.kind not in "iu"
                or np.any(words < -(1 << (self.word_bits - 1)))
                or np.any(words >= (1 << (self.word_bits - 1)))):
            raise ValueError("OVERFLOW/rejected input; no clipping and no state transition")
        next_state, result = super().step(state, words, payload_code)
        probability = (math.exp(math.log(float(self.eta)) - self.word_bits * self.width * math.log(2)
                                - result["log_evidence"]) if self.eta else 0.)
        if not 0 <= probability <= 1 + 3e-12:
            raise ArithmeticError("outlier responsibility outside rounding tolerance")
        result["outlier_responsibility"] = probability
        return next_state, result
