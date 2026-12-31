"""SOURCE_ONLY: strict saved-word seeded H inverse on the original fixed profile.

This module composes the pinned strict_h v2 enclosure. It does not trust a
saved residual, change H, evaluate an NDU risk, or import a numerical library.
A saved binary64 value is only an initial anchor; every accepted bracket is
derived from a fresh outward H enclosure and exact rational slope bounds.
"""
from fractions import Fraction
from strict_h import HEngine, binary64_fraction
from dyadic_interval import IntervalFailure

EXTERNAL_FRACTION_BITS = 2048


def external_fraction(value):
    if type(value) is not Fraction:
        raise IntervalFailure("explicit Fraction required")
    if max(abs(value.numerator).bit_length(),
           value.denominator.bit_length()) > EXTERNAL_FRACTION_BITS:
        raise IntervalFailure("external rational exceeds 2048-bit contract")
    return value


def slope_displacement(residual, low_slope, high_slope, lower):
    """An outward inverse displacement for one end of a residual interval."""
    if lower:
        denominator = low_slope if residual < 0 else high_slope
    else:
        denominator = high_slope if residual < 0 else low_slope
    return residual / denominator


def _run(rhs_low, rhs_high, target, anchor_word, output_bits, journal):
    if type(output_bits) is not int or not 16 <= output_bits <= 128:
        raise IntervalFailure("output bits outside [16,128]")
    external_fraction(rhs_low)
    external_fraction(rhs_high)
    if rhs_low > rhs_high:
        raise IntervalFailure("reversed rhs interval")
    anchor = binary64_fraction(anchor_word)
    if not -4 <= anchor <= 0:
        raise IntervalFailure("saved-word anchor outside [-4,0]")
    engine = HEngine(target, output_bits + 24)
    journal["engine"] = engine
    g = engine.grid
    m = engine.profile.a - engine.profile.b
    # On the declared NEGATIVE interval, tanh(x) <= 0.  The upper slope is A,
    # not the more general whole-real-axis upper bound A+B.
    upper_slope = engine.profile.a
    tolerance = Fraction(1, 1 << output_bits)
    if rhs_high - rhs_low > m * tolerance / 4:
        raise IntervalFailure("rhs interval too wide for requested output")
    if rhs_high > 0:
        raise IntervalFailure("positive rhs outside H([-4,0])")
    journal.update(
        anchor_word=anchor_word, anchor_exact=anchor,
        slope_low=m, slope_high_negative_domain=upper_slope,
        tolerance=tolerance, h_anchor_calls_started=0,
        h_anchor_calls_completed=0,
    )
    if rhs_low >= -4 * m:
        journal["domain"] = {
            "method": "H(-4)<=-4*m", "lower_boundary_upper_bound": -4 * m,
            "additional_h_calls": 0,
        }
    else:
        domain = {"method": "STRICT_H_AT_MINUS_FOUR", "status": "STARTED"}
        journal["domain"] = domain
        boundary = g.endpoints(engine.h(Fraction(-4)))
        domain.update(status="COMPLETE", h_interval=boundary,
                      additional_h_calls=1)
        if rhs_low < boundary[1]:
            raise IntervalFailure("lower domain boundary not certified")
    bracket = g.box(-4 * g.scale, 0)
    if rhs_low == rhs_high == 0:
        bracket = g.box(0, 0)
    maximum_calls = 2 + (output_bits + 11) // 8
    journal["maximum_anchor_midpoint_calls"] = maximum_calls
    for index in range(maximum_calls + 1):
        if g.width(bracket) <= tolerance:
            lo, hi = g.endpoints(bracket)
            return {
                "status": "ENCLOSED", "target": target,
                "rhs": (rhs_low, rhs_high), "bracket": (lo, hi),
                "width": hi - lo, "tolerance": tolerance,
                "anchor_word": anchor_word,
                "anchor_is_estimate_only": True,
                "anchor_midpoint_calls": index,
                "maximum_anchor_midpoint_calls": maximum_calls,
                "domain": journal["domain"], "steps": journal["steps"],
                "work": engine.metadata(),
                "risk_evaluations": 0, "model_calls": 0,
                "machine_H_program_interval_claim": False,
            }
        if index == maximum_calls:
            break
        center = (anchor if index == 0 else
                  Fraction(bracket.lo + bracket.hi, 2 * g.scale))
        row = {
            "index": index, "kind": "SAVED_WORD_ANCHOR" if index == 0 else "MIDPOINT",
            "center": center, "before": g.endpoints(bracket),
            "status": "H_STARTED",
        }
        journal["steps"].append(row)
        journal["h_anchor_calls_started"] += 1
        h_low, h_high = g.endpoints(engine.h(center))
        journal["h_anchor_calls_completed"] += 1
        row.update(status="H_COMPLETE", h_interval=(h_low, h_high))
        residual_low, residual_high = rhs_low - h_high, rhs_high - h_low
        lower = center + slope_displacement(
            residual_low, m, upper_slope, lower=True
        )
        upper = center + slope_displacement(
            residual_high, m, upper_slope, lower=False
        )
        row.update(residual=(residual_low, residual_high),
                   unrounded=(lower, upper))
        if lower > upper:
            raise IntervalFailure("inverse slope enclosure reversed")
        lower_grid, upper_grid = g.point(lower), g.point(upper)
        old = bracket
        bracket = g.box(max(old.lo, lower_grid.lo),
                        min(old.hi, upper_grid.hi))
        if not old.lo <= bracket.lo <= bracket.hi <= old.hi:
            raise IntervalFailure("inverse intersection lost nesting")
        row.update(status="BRACKET_COMPLETE", after=g.endpoints(bracket))
    raise IntervalFailure("seeded inverse iteration budget exhausted")


def inverse_seeded(rhs_low, rhs_high, target, anchor_word, output_bits=80,
                   journal=None):
    """Enclose H^{-1}([rhs_low,rhs_high]); retain every completed prefix.

    There is no hidden fallback to the older inverse or to a machine estimate.
    Domain/bit/resource refusal is an explicit failure, not an out-of-domain
    theorem and not a statement that the saved machine computation was wrong.
    """
    if journal is None:
        journal = {}
    if type(journal) is not dict or journal:
        raise IntervalFailure("fresh seeded inverse journal required")
    journal.update(
        status="STARTED", target=target, output_bits=output_bits,
        rhs=(rhs_low, rhs_high), anchor_word=anchor_word, steps=[],
        h_anchor_calls_started=0, h_anchor_calls_completed=0,
    )
    try:
        result = _run(rhs_low, rhs_high, target, anchor_word,
                      output_bits, journal)
        journal["status"] = "ENCLOSED"
        journal["result"] = result
        return result
    except Exception as error:
        journal.update(status="FAILED", error_type=type(error).__name__,
                       error=str(error))
        raise
    finally:
        engine = journal.pop("engine", None)
        if engine is not None:
            journal["work"] = engine.metadata()
