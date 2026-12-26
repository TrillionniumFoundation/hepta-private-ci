"""Bounded exact scalar residual proposal helper; source-only, unexecuted.

No model, implicit solve, exp/log/tanh, or float operation. The caller must
authenticate the true probability, fixed utility map, owner, input intervals,
and complete fees. This helper does not authenticate them or certify IEEE code.
Each named algebra return is offered to retain before result-size/decision gates.
The caller owns durable storage; this module never claims an fsync occurred.
"""
from fractions import Fraction

INPUT_BITS = 128
RESULT_BITS = 4096
MAX_NAMED_RETURNS = 64
ZERO, ONE, TWO = Fraction(0), Fraction(1), Fraction(2)


class ContractFailure(ValueError):
    def __init__(self, reason, completed):
        super().__init__(reason)
        self.completed = tuple(completed)


def _fraction(value):
    if type(value) is not Fraction:
        raise ValueError("Exact Fraction required; bool/int/float are not inputs")
    if max(abs(value.numerator).bit_length(),
           value.denominator.bit_length()) > INPUT_BITS:
        raise ValueError("Input word/fraction exceeds this bounded profile")
    return value


def _interval(value):
    if type(value) is not tuple or len(value) != 2:
        raise ValueError("Two endpoint tuple required")
    lo, hi = map(_fraction, value)
    if lo > hi:
        raise ValueError("Reversed interval")
    return lo, hi


def residual_bounds(*, minus, plus, probability_plus, rho, cubic, amplitude,
                    child_box, stop, refine_fee, entry_premium, retain):
    """Return a conservative residual interval for the supplied scalar candidate.

    retain(name, exact_value) is mandatory; no callback is used to infer its own
    success or durability. An impossible branch MUST be None, as in the driver.
    The wrapper must retain the complete original request before entering here.
    Named counts exclude validation/comparisons/Fraction gcd implementation.
    """
    completed = []

    def fail(reason):
        raise ContractFailure(reason, completed)

    def calc(name, operation):
        if len(completed) >= MAX_NAMED_RETURNS:
            fail("Named algebra budget exhausted before operation")
        value = operation()
        completed.append((name, value))
        retain(name, value)  # complete result before any subsequent assertion
        if type(value) is not Fraction:
            fail("Internal arithmetic did not return Fraction")
        if max(abs(value.numerator).bit_length(),
               value.denominator.bit_length()) > RESULT_BITS:
            fail("Completed arithmetic exceeded result bit cap")
        return value

    try:
        if not callable(retain):
            fail("Explicit completed-return retainer required")
        p, r, k, a, e, c, b = map(_fraction, (
            probability_plus, rho, cubic, amplitude,
            stop, refine_fee, entry_premium))
        lo, hi = _interval(child_box)
        if not (lo < hi and ZERO <= p <= ONE):
            fail("Invalid child box or true probability")
        if min(r, k, a, c, b) < ZERO:
            fail("Nonnegative driver coefficients and current fees required")
        if not lo <= e <= hi:
            fail("Stop value outside common child comparison box")
        if (p == ZERO and plus is not None) or (p == ONE and minus is not None):
            fail("Impossible successor must be absent")
        if (p < ONE and minus is None) or (p > ZERO and plus is None):
            fail("Possible successor cannot be omitted")
        ml = mh = pl = ph = ZERO
        if p < ONE:
            ml, mh = _interval(minus)
            if not lo <= ml <= mh <= hi:
                fail("Minus interval outside common box")
        if p > ZERO:
            pl, ph = _interval(plus)
            if not lo <= pl <= ph <= hi:
                fail("Plus interval outside common box")
        width = calc("child_width", lambda: hi - lo)
        twice_a = calc("twice_amplitude", lambda: TWO * a)
        span = calc("twice_amplitude_width", lambda: twice_a * width)
        monotone = calc("monotonicity_margin", lambda: ONE - span)
        if monotone <= ZERO:
            fail("Common-box monotonicity is not proved")
        if p == ZERO:
            mean_lo = calc("mean_lower", lambda: ml)
            mean_hi = calc("mean_upper", lambda: mh)
            risk_upper = calc("risk_penalty_upper", lambda: ZERO)
        elif p == ONE:
            mean_lo = calc("mean_lower", lambda: pl)
            mean_hi = calc("mean_upper", lambda: ph)
            risk_upper = calc("risk_penalty_upper", lambda: ZERO)
        else:
            pminus = calc("probability_minus", lambda: ONE - p)
            lm = calc("minus_mean_lower", lambda: pminus * ml)
            lp = calc("plus_mean_lower", lambda: p * pl)
            mean_lo = calc("mean_lower", lambda: lm + lp)
            hm = calc("minus_mean_upper", lambda: pminus * mh)
            hp = calc("plus_mean_upper", lambda: p * ph)
            mean_hi = calc("mean_upper", lambda: hm + hp)
            gap_lo = calc("gap_lower", lambda: pl - mh)
            gap_hi = calc("gap_upper", lambda: ph - ml)
            gap = calc("gap_absolute_upper", lambda: max(abs(gap_lo), abs(gap_hi)))
            gap2 = calc("gap_square_upper", lambda: gap * gap)
            pq = calc("probability_product", lambda: p * pminus)
            z2 = calc("z_square_upper", lambda: pq * gap2)
            tanh2 = calc("tanh_square_upper", lambda: min(ONE, z2))
            risk_upper = calc("risk_penalty_upper", lambda: a * tanh2)
        y0 = calc("stop_plus_refine", lambda: e + c)
        y = calc("comparison_target", lambda: y0 + b)
        one_r = calc("linear_coefficient", lambda: ONE + r)
        linear = calc("linear_target", lambda: one_r * y)
        y2 = calc("target_square", lambda: y * y)
        y3 = calc("target_cube", lambda: y2 * y)
        cubic_term = calc("cubic_target", lambda: k * y3)
        target = calc("F_comparison_target", lambda: linear + cubic_term)
        lower_rhs = calc("rhs_lower", lambda: mean_lo - risk_upper)
        lower = calc("residual_lower", lambda: lower_rhs - target)
        upper = calc("residual_upper", lambda: mean_hi - target)
        status = ("strict_improvement" if lower > ZERO else
                  "supplied_candidate_nonpositive" if upper <= ZERO else
                  "unresolved")
        return {
            "schema": "fixed-utility-refinement-residual.v1",
            "status": status,
            "scope": "ideal-real supplied scalar intervals; not IEEE or global optimality",
            "comparison_target": y,
            "residual_interval": (lower, upper),
            "risk_penalty_interval": (ZERO, risk_upper),
            "monotonicity_margin": monotone,
            "computed_named_returns": len(completed),
            "computed_prefix": tuple(completed),
        }
    except ContractFailure:
        raise
    except Exception as exc:
        failure = ContractFailure(
            "Underlying " + type(exc).__name__ + ": " + str(exc), completed)
        failure.original_error = exc
        raise failure from exc
