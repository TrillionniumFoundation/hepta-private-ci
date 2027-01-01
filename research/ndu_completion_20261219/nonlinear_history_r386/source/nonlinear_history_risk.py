"""Variance-F only, extracted explicitly from the frozen affine prototype.

No affine H Profile or admission is invoked. Exact mean/second-moment LP
bounds may lose dependence; intersections only tighten valid enclosures.
"""
from variance_history_types import (
    Band, ONE, ZERO, extremum, intersect, require, square, wire,
)


def risk_band(profile, payoffs, probabilities, arithmetic, row, label):
    mean = Band(
        extremum(probabilities, [x.lo for x in payoffs], False,
                 arithmetic, row["lp"], label + ".mean.lower"),
        extremum(probabilities, [x.hi for x in payoffs], True,
                 arithmetic, row["lp"], label + ".mean.upper"))
    row["mean"] = wire(mean)
    if profile.beta == ZERO or len(payoffs) == 1:
        value = mean
        row["risk_reason"] = "BETA_ZERO" if profile.beta == ZERO else "ONE_ATOM"
        row["variance"] = None if profile.beta == ZERO else wire(Band(ZERO, ZERO))
    else:
        squares = []
        row["event_square_bands"] = []
        for payoff in payoffs:
            item = square(payoff, arithmetic)
            squares.append(item)
            row["event_square_bands"].append(wire(item))
        second = Band(
            extremum(probabilities, [x.lo for x in squares], False,
                     arithmetic, row["lp"], label + ".second.lower"),
            extremum(probabilities, [x.hi for x in squares], True,
                     arithmetic, row["lp"], label + ".second.upper"))
        mean_square = square(mean, arithmetic)
        span = arithmetic.sub(profile.payoff.hi, profile.payoff.lo)
        variance = Band(
            max(ZERO, arithmetic.sub(second.lo, mean_square.hi)),
            min(arithmetic.div(arithmetic.mul(span, span), arithmetic.q(4 * ONE)),
                arithmetic.sub(second.hi, mean_square.lo)))
        require(ZERO <= variance.lo <= variance.hi, "variance enclosure inconsistent")
        row.update(second_moment=wire(second), mean_square=wire(mean_square),
                   variance=wire(variance))
        low_arg = arithmetic.add(ONE, arithmetic.div(variance.lo, profile.delta))
        high_arg = arithmetic.add(ONE, arithmetic.div(variance.hi, profile.delta))
        lower_root = (Band(ONE, ONE) if variance.lo == ZERO else
                      arithmetic.root(low_arg, profile.sqrt_bits, label + ".lower"))
        upper_root = (lower_root if high_arg == low_arg else
                      arithmetic.root(high_arg, profile.sqrt_bits, label + ".upper"))
        beta_delta = arithmetic.mul(profile.beta, profile.delta)
        value = Band(
            arithmetic.sub(mean.lo, arithmetic.mul(
                beta_delta, arithmetic.sub(upper_root.hi, ONE))),
            arithmetic.sub(mean.hi, arithmetic.mul(
                beta_delta, arithmetic.sub(lower_root.lo, ONE))))
        row["square_root_enclosure"] = wire(Band(lower_root.lo, upper_root.hi))
    value = intersect(value, Band(min(x.lo for x in payoffs), max(x.hi for x in payoffs)))
    row["F_enclosure"] = wire(value)
    return value
