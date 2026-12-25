"""Finite entropic control error bounds, not learned-kernel calibration."""

import math

import numpy as np


def conditional_kernel_bound(total_variation, value_span, risk_aversion):
    total_variation, value_span, risk_aversion = map(
        float, (total_variation, value_span, risk_aversion)
    )
    if not all(math.isfinite(value) for value in (total_variation, value_span, risk_aversion)):
        raise ValueError("Inputs must be finite")
    if not 0 <= total_variation <= 1 or value_span < 0 or risk_aversion < 0:
        raise ValueError("Invalid distance, payoff range, or risk coefficient")
    if risk_aversion == 0 or total_variation == 0 or value_span == 0:
        return total_variation * value_span
    if total_variation == 1:
        return value_span
    scaled_span = risk_aversion * value_span
    if not math.isfinite(scaled_span):
        raise ValueError("Scaled payoff range exceeds the supported finite range")
    if scaled_span < 1e-4:
        return math.log1p(total_variation * math.expm1(scaled_span)) / risk_aversion
    log_partition = np.logaddexp(
        math.log1p(-total_variation), math.log(total_variation) + scaled_span
    )
    return float(log_partition / risk_aversion)
