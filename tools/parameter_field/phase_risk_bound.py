"""Population excess log-loss bound for the declared four-phase family.

The bound compares ideal Bayes filters with fixed stored coefficients. It is
conditional on a common parameter box, uniform initial state and a schedule
independent of the hidden process and observation noise. It is not a
per-history error bound or a result for adaptive observation schedules.
"""
from fractions import Fraction
import struct

from .endpoint_counts import Interval, log_interval


def rate_divergence(actual, candidate):
    if not isinstance(actual, Fraction) or not isinstance(candidate, Fraction):
        raise ValueError("exact rational rates required")
    if min(actual, candidate) <= 0:
        raise ValueError("strictly positive rates required")
    logarithm = log_interval(actual/candidate)
    offset = candidate-actual
    return Interval(max(Fraction(0), actual*logarithm.lower+offset),
                    max(Fraction(0), actual*logarithm.upper+offset))


def emission_divergence(actual, candidate):
    if not isinstance(actual, Fraction) or not isinstance(candidate, Fraction):
        raise ValueError("exact rational emission probabilities required")
    if not 0 < actual < 1 or not 0 < candidate < 1:
        raise ValueError("strictly interior emission probabilities required")
    positive = log_interval(actual/candidate)
    negative = log_interval((1-actual)/(1-candidate))
    return Interval(max(Fraction(0), actual*positive.lower+(1-actual)*negative.lower),
                    max(Fraction(0), actual*positive.upper+(1-actual)*negative.upper))


def midpoint_f32(interval):
    """Choose an actual storage value without reading generating coefficients."""
    if not isinstance(interval, Interval):
        raise ValueError("exact parameter interval required")
    center = (interval.lower+interval.upper)/2
    stored = struct.unpack("<f", struct.pack("<f", float(center)))[0]
    value = Fraction.from_float(stored)
    if not interval.lower <= value <= interval.upper:
        raise ValueError("midpoint rounding does not give a stored value inside the region")
    return value


def population_excess_nll_bound(boxes, candidate, *, expected_horizon,
                                expected_sensor_counts):
    """Bound future expected NLL above the true family's Bayes predictor.

Convexity in each true coefficient puts its maximum at an interval endpoint.
Only the first moments of the independent observation schedule are needed.
The caller establishes that the true coefficients lie in the supplied box.
"""
    sensors = set(expected_sensor_counts)
    if (not sensors or "rate" in sensors or set(boxes) != {"rate"} | sensors
            or set(candidate) != set(boxes)):
        raise ValueError("complete common rate and sensor layout required")
    if (not isinstance(expected_horizon, Fraction) or expected_horizon < 0
            or any(not isinstance(v, Fraction) or v < 0 for v in expected_sensor_counts.values())
            or not all(isinstance(v, Interval) for v in boxes.values())
            or not all(isinstance(v, Fraction) for v in candidate.values())):
        raise ValueError("exact nonnegative schedule moments and rational parameter boxes required")
    if boxes["rate"].lower <= 0:
        raise ValueError("true rate interval must be positive")
    maxima = {"rate": max(rate_divergence(p, candidate["rate"]).upper
                           for p in (boxes["rate"].lower, boxes["rate"].upper))}
    for sensor in sorted(sensors):
        interval = boxes[sensor]
        if not 0 < interval.lower <= interval.upper < 1:
            raise ValueError("emission intervals must be strictly inside (0,1)")
        maxima[sensor] = max(emission_divergence(p, candidate[sensor]).upper
                              for p in (interval.lower, interval.upper))
    contributions = {"rate": expected_horizon*maxima["rate"]}
    contributions.update({s: expected_sensor_counts[s]*maxima[s] for s in sorted(sensors)})
    return {"expected_excess_nll_upper": sum(contributions.values(), Fraction(0)),
            "component_divergence_upper": maxima, "contributions": contributions,
            "per_history_guarantee": False, "fixed_coefficients_only": True,
            "new_task_labels_used": False,
            "scope": "Ideal declared-family Bayes predictions; common initial state and an exogenous schedule independent of hidden states and observation noise. Finite implementation error requires its own bound."}


def numerical_nll_correction(probability_floor, absolute_output_error):
    """Conditional correction when a caller has separately justified both bounds."""
    if (not isinstance(probability_floor, Fraction)
            or not isinstance(absolute_output_error, Fraction)
            or not 0 < probability_floor <= Fraction(1, 2)
            or not 0 <= absolute_output_error < probability_floor):
        raise ValueError("positive ideal label-probability floor exceeding output error required")
    return absolute_output_error/(probability_floor-absolute_output_error)
