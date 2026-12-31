"""Paired moment bounds for the prefix mixture of conditional outcome laws.

The martingale target is a realized, predictable prefix mixture, not an IID
population or the next deployment law. The proof is in the adjacent document.
Inputs do not authenticate pairing, a filtration, frozen versions or TV bounds.
"""
from dataclasses import dataclass
from fractions import Fraction as F

from paired_gain_calibration import (
    paired_moment_bounds, variance_difference, calibrated_backup_gain,
)
from paired_value_gain import Interval, rational

PREFIX = "conditional-prefix-mixture"
TRANSPORTED = "externally-bounded-target-law"


def _probability(value, name):
    rational(value)
    if (not 0 <= value <= 1 or
            max(value.numerator.bit_length(), value.denominator.bit_length()) > 128):
        raise ValueError(name + " must be a bounded exact probability")
    return value


@dataclass(frozen=True)
class PredictableMomentBounds:
    magnitude: F
    old_mean: Interval
    mean_difference: Interval
    second_moment_difference: Interval
    variance_difference: Interval
    proposal: int
    sample_count: int
    sampling_failure_probability: F
    additional_failure_probability: F
    target_scope: str
    baseline_tv: F
    candidate_tv: F

    @property
    def failure_probability(self):
        return self.sampling_failure_probability + self.additional_failure_probability


def conditional_prefix_bounds(old, new, *, scale, magnitude_units, proposal, delta):
    """Enclose moments of n^-1 sum Law((old_t,new_t) | F_{t-1}).

    Requires bounded adapted observations and a genuine pre-outcome filtration.
    Within-pair or across-time independence is not required. Candidate/version,
    information and reveal selection determine which target the theorem covers.
    """
    bounds = paired_moment_bounds(old, new, scale=scale,
        magnitude_units=magnitude_units, proposal=proposal, delta=delta)
    return PredictableMomentBounds(bounds.magnitude, bounds.old_mean,
        bounds.mean_difference, bounds.second_moment_difference,
        bounds.variance_difference, bounds.proposal, bounds.sample_count,
        bounds.global_failure_probability, F(0), PREFIX, F(0), F(0))


def transport_to_target(bounds, *, baseline_tv, candidate_tv, drift_failure_probability=F(0)):
    """Transport once using externally justified TV bounds for both marginals.

    Both target laws must share the original [-M,0] support, output units
    and clipping definition. TV alone cannot bound an unbounded target tail.
    TV is sup_A |P(A)-Q(A)|. It is not estimated by this function. If its joint
    validity event fails with probability eta, total failure is delta + eta.
    Simultaneous transport requires this same event to cover every queried
    target, not a fresh unbudgeted eta for each call. No independence is needed.
    Zero is an asserted premise.
    """
    if not isinstance(bounds, PredictableMomentBounds) or bounds.target_scope != PREFIX:
        raise ValueError("transport requires the original conditional-prefix bounds")
    _probability(baseline_tv, "baseline TV")
    _probability(candidate_tv, "candidate TV")
    _probability(drift_failure_probability, "drift failure probability")
    if bounds.failure_probability + drift_failure_probability >= 1:
        raise ValueError("combined failure probability must remain below one")
    magnitude = bounds.magnitude
    old_radius = magnitude * baseline_tv
    change_radius = magnitude * (baseline_tv + candidate_tv)
    square_radius = magnitude * change_radius
    old = Interval(bounds.old_mean.lo - old_radius,
        bounds.old_mean.hi + old_radius).intersect(Interval(-magnitude, F(0)))
    change = Interval(bounds.mean_difference.lo - change_radius,
        bounds.mean_difference.hi + change_radius).intersect(Interval(-magnitude, magnitude))
    square = Interval(bounds.second_moment_difference.lo - square_radius,
        bounds.second_moment_difference.hi + square_radius).intersect(
            Interval(-magnitude * magnitude, magnitude * magnitude))
    variance = variance_difference(old, change, square, magnitude)
    return PredictableMomentBounds(magnitude, old, change, square, variance,
        bounds.proposal, bounds.sample_count, bounds.sampling_failure_probability,
        bounds.additional_failure_probability + drift_failure_probability,
        TRANSPORTED, baseline_tv, candidate_tv)


def predictable_backup_gain(bounds, profile, *, beta, old_fee, fee_difference, root_cost_difference):
    """Keep paired moment dependence, clipping and separately admitted cost.

    A positive lower endpoint concerns only bounds.target_scope. It cannot
    establish source rights, a future-law premise or a ledger reward by itself.
    """
    if not isinstance(bounds, PredictableMomentBounds):
        raise TypeError("explicit predictable moment target required")
    return calibrated_backup_gain(bounds, profile, beta=beta, old_fee=old_fee,
        fee_difference=fee_difference, root_cost_difference=root_cost_difference)
