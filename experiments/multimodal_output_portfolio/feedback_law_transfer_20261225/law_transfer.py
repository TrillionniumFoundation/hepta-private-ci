"""Finite paired-law diagnostics for feedback and serialization changes.

The two laws have the same explicitly paired support and positive weights.
This is an offline diagnostic. Tilted weights never become generation policy.
Real-arithmetic bounds are evaluated in F64, without outward rounding claims.
"""
from dataclasses import dataclass
import hashlib
import importlib.util
import math
from pathlib import Path

import numpy as np


KERNEL = Path(__file__).resolve().parents[1]/"recursive_training_20261224/risk_kernel.py"
KERNEL_SHA = "ca8bf68bbe87941f6e93cfeb463a2f6a8dbfbaf389bd0baf36e35c65c8113d39"


def load_kernel():
    if hashlib.sha256(KERNEL.read_bytes()).hexdigest() != KERNEL_SHA:
        raise ValueError("Frozen original risk kernel differs")
    spec = importlib.util.spec_from_file_location("paired_law_risk_kernel", KERNEL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@dataclass(frozen=True)
class LawComparison:
    reference_ce: float
    actual_ce: float
    difference: float
    change_of_measure_difference: float
    law_change_at_reference_payoff: float
    payoff_change_at_actual_law: float
    total_variation: float
    maximum_payoff_change: float
    tv_radius_at_reference_range: float
    tilted_mean_log_change: float
    log_change_range: tuple
    pointwise_interval: tuple
    tilted_interval: tuple
    tv_reward_interval: tuple
    intersection_interval: tuple
    reference_probabilities: np.ndarray
    actual_probabilities: np.ndarray
    reference_tilted_weights: np.ndarray
    joint_log_change: np.ndarray


def finite_vector(value):
    result = np.asarray(value, dtype=np.float64)
    if result.ndim != 1 or not result.size or not np.all(np.isfinite(result)):
        raise ValueError("A nonempty finite paired-support vector is required")
    return result


def compare_laws(reference_logits, reference_payoffs, actual_logits, actual_payoffs, *, eta):
    """Normalize two positive log-weight laws, then compare their full CE.

    Logits may differ by a common finite shift; their softmax is the physical
    law. Callers must establish leaf pairing and include all action, innovation,
    context and stopping masses. Internal feedback states need not be equal.
    """
    if isinstance(eta, bool) or not isinstance(eta, (int, float)) or not math.isfinite(eta) or eta <= 0:
        raise ValueError("A fixed positive finite scalar eta is required")
    q_logits, reference, p_logits, actual = map(finite_vector,
        (reference_logits, reference_payoffs, actual_logits, actual_payoffs))
    if not (q_logits.shape == reference.shape == p_logits.shape == actual.shape):
        raise ValueError("Both laws and payoffs must have identical paired support")
    kernel = load_kernel()
    q = kernel.entropic_backup(reference, q_logits, eta)
    p = kernel.entropic_backup(actual, p_logits, eta)
    cross = kernel.entropic_backup(reference, p_logits, eta)
    reward_change = actual-reference
    delta = np.log(p.probabilities)-np.log(q.probabilities)-eta*reward_change
    if not np.all(np.isfinite(reward_change)) or not np.all(np.isfinite(delta)):
        raise FloatingPointError("Unrepresentable paired log change")
    terms = np.log(q.payoff_cotangent)+delta
    maximum = float(np.max(terms))
    weights = np.exp(terms-maximum)
    if not np.all(weights > 0):
        raise FloatingPointError("Positive changed tilted support underflowed")
    transferred = -(maximum+math.log(math.fsum(weights)))/eta
    minimum_delta, maximum_delta = float(np.min(delta)), float(np.max(delta))
    mean_delta = math.fsum(float(w*d) for w, d in zip(q.payoff_cotangent, delta))
    width = maximum_delta-minimum_delta
    pointwise = (-maximum_delta/eta, -minimum_delta/eta)
    tilted = (-(mean_delta+width*width/8)/eta, -mean_delta/eta)
    tv = .5*math.fsum(abs(float(a-b)) for a, b in zip(p.probabilities, q.probabilities))
    radius = kernel.sharp_tv_radius(eta, float(np.max(reference)-np.min(reference)), tv)
    tv_reward = (float(np.min(reward_change))-radius, float(np.max(reward_change))+radius)
    interval = (max(pointwise[0], tilted[0], tv_reward[0]),
                min(pointwise[1], tilted[1], tv_reward[1]))
    values = (transferred, mean_delta, *pointwise, *tilted, *tv_reward, *interval)
    if not all(math.isfinite(v) for v in values):
        raise FloatingPointError("Unrepresentable finite-law diagnostic")
    return LawComparison(q.value, p.value, p.value-q.value, transferred,
        cross.value-q.value, p.value-cross.value, tv, float(np.max(np.abs(reward_change))),
        radius, mean_delta, (minimum_delta, maximum_delta), pointwise, tilted,
        tv_reward, interval, q.probabilities, p.probabilities, q.payoff_cotangent, delta)
