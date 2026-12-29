"""Fixed auxiliary checks using Fraction, integer inequalities, and analytic bounds."""
from fractions import Fraction
from time import monotonic

from enclosure.arithmetic import Interval, SCALE, MAX_OPERATIONS, Work
from enclosure.transcendental import (exp_point, log1p_unit,
                                      log_cosh_nonpositive, tanh_nonpositive)
from interval_config import AUXILIARY, AUXILIARY_SECONDS
from interval_evidence import error_info


def fraction_wire(value):
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > 4096:
        raise RuntimeError("auxiliary Fraction representation cap")
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def check(row, stats, label, passed, details=None):
    stats["checks_attempted"] += 1
    if stats["checks_attempted"] > 256:
        raise RuntimeError("auxiliary explicit comparison cap")
    item = {"label": label, "passed": bool(passed), "details": details}
    row["checks"].append(item)
    if not item["passed"]:
        raise AssertionError(label)


def hull_check(row, stats, label, actual, truth):
    lo, hi = Fraction(actual.lo, SCALE), Fraction(actual.hi, SCALE)
    low, high = min(truth), max(truth)
    details = {"interval": actual.wire(), "true_min": fraction_wire(low),
               "true_max": fraction_wire(high), "oracle": "stdlib Fraction"}
    check(row, stats, label + ":lower", lo <= low, details)
    check(row, stats, label + ":upper", hi >= high)
    check(row, stats, label + ":lower_one_ulp", low-lo < Fraction(1, SCALE))
    check(row, stats, label + ":upper_one_ulp", hi-high < Fraction(1, SCALE))


def endpoints(lo, hi, work):
    left, right = Interval.ratio(*lo, work), Interval.ratio(*hi, work)
    if left.lo != left.hi or right.lo != right.hi:
        raise AssertionError("predeclared auxiliary endpoints must be exact dyadics")
    return Interval(left.lo, right.hi, work)


def positive(index, row, stats, work):
    if index == 0:
        x = endpoints((-3, 2), (5, 4), work)
        y = endpoints((-7, 4), (3, 8), work)
        xs, ys = (Fraction(-3, 2), Fraction(5, 4)), (Fraction(-7, 4), Fraction(3, 8))
        hull_check(row, stats, "add", x+y, [a+b for a in xs for b in ys])
        hull_check(row, stats, "subtract", x-y, [a-b for a in xs for b in ys])
        hull_check(row, stats, "multiply", x*y, [a*b for a in xs for b in ys])
    elif index == 1:
        x = endpoints((-7, 8), (13, 16), work)
        xs = (Fraction(-7, 8), Fraction(13, 16))
        for label, low, high in (("positive", (3, 8), (7, 4)),
                                 ("negative", (-7, 4), (-3, 8))):
            y = endpoints(low, high, work)
            ys = (Fraction(*low), Fraction(*high))
            hull_check(row, stats, label, x/y, [a/b for a in xs for b in ys])
    elif index == 2:
        x = endpoints((-3, 2), (5, 4), work)
        truth = [v*v for v in (Fraction(-3, 2), Fraction(0), Fraction(5, 4))]
        hull_check(row, stats, "square_crossing_zero", x.square(), truth)
    elif index == 3:
        x = Interval.ratio(2, 3, work)
        y = x.sqrt()
        row["observations"].append({"input": x.wire(), "output": y.wire(),
                                    "oracle": "exact square inequalities, no isqrt call"})
        check(row, stats, "sqrt_lower", y.lo*y.lo <= x.lo*SCALE)
        check(row, stats, "sqrt_lower_tight", (y.lo+1)*(y.lo+1) > x.lo*SCALE)
        check(row, stats, "sqrt_upper", y.hi*y.hi >= x.hi*SCALE)
        check(row, stats, "sqrt_upper_tight", (y.hi-1)*(y.hi-1) < x.hi*SCALE)
    elif index == 4:
        zero = Interval(0, 0, work)
        for label, result, exact in (("exp_zero", exp_point(0, work), SCALE),
                                     ("log1p_zero", log1p_unit(zero), 0),
                                     ("tanh_zero", tanh_nonpositive(zero), 0)):
            check(row, stats, label, result.lo == result.hi == exact, result.wire())
        log_two = log1p_unit(Interval(SCALE, SCALE, work))
        result = log_cosh_nonpositive(zero, log_two)
        check(row, stats, "logcosh_zero_contained", result.lo == 0 <= result.hi,
              result.wire())
    elif index == 5:
        values = (
            ("exp_one", exp_point(SCALE, work), Fraction(8, 3), Fraction(11, 4)),
            ("exp_minus_one", exp_point(-SCALE, work), Fraction(4, 11), Fraction(3, 8)),
            ("log_two", log1p_unit(Interval(SCALE, SCALE, work)),
             Fraction(2, 3), Fraction(7, 10)),
            ("tanh_minus_one", tanh_nonpositive(Interval(-SCALE, -SCALE, work)),
             Fraction(-4, 5), Fraction(-3, 4)),
        )
        for label, result, low, high in values:
            row["observations"].append({"label": label, "interval": result.wire(),
                                        "analytic_low": fraction_wire(low),
                                        "analytic_high": fraction_wire(high)})
            check(row, stats, label + ":strict_lower", Fraction(result.lo, SCALE) > low)
            check(row, stats, label + ":strict_upper", Fraction(result.hi, SCALE) < high)
    else:
        raise AssertionError("unknown fixed arithmetic group")


def refusal(index, row, stats, work, foreign_holder, deadline):
    def invoke():
        if index == 6:
            return Interval.ratio(1, 0, work)
        if index == 7:
            foreign = Work(seconds=max(0.0, min(AUXILIARY_SECONDS, deadline-monotonic())))
            foreign_holder.append(foreign)
            return Interval(0, SCALE, work) + Interval(0, SCALE, foreign)
        if index == 8:
            return Interval(SCALE, SCALE, work)/Interval(-1, 1, work)
        if index == 9:
            return Interval(-SCALE, -SCALE, work).sqrt()
        if index == 10:
            return log1p_unit(Interval(SCALE+1, SCALE+1, work))
        if index == 11:
            return exp_point(129*SCALE, work)
        if index == 12:
            return Interval.binary64(float.fromhex("0x1p-161"), work)
        raise AssertionError("unknown fixed refusal")

    messages = (
        "integer ratio required", "mixed work contexts",
        "division interval includes zero", "negative square-root interval",
        "log1p input must lie in [0,1]", "exponential argument limit",
        "input dyadic exceeds fixed exact input precision",
    )
    expected = messages[index-6]
    row["expected_error"] = {"type": "ValueError", "message": expected}
    try:
        invoke()
    except BaseException as error:
        row["observed_error"] = error_info(error)
        if type(error) is not ValueError or str(error) != expected:
            raise
        check(row, stats, "exact_declared_refusal", True)
    else:
        row["observed_error"] = None
        check(row, stats, "exact_declared_refusal", False)


def run_auxiliary(evidence, deadline, output):
    work = Work(seconds=max(0.0, min(AUXILIARY_SECONDS, deadline-monotonic())))
    foreign_holder = []
    stats = {"checks_attempted": 0}
    rows = [{"name": name, "attempted": False, "complete": False, "passed": False,
             "checks": [], "observations": [], "first_error": None} for name in AUXILIARY]
    output.update(groups=rows, complete=False, passed=False, oracle_counts=stats,
                  work=None, foreign_work=[],
                  independence="exact Fraction/integer facts and proved coarse analytic bounds",
                  scientific_forward_calls=0, new_control_solves=0,
                  new_root_searches=0, model_calls=0)
    for index, row in enumerate(rows):
        if monotonic() >= min(deadline, work.deadline) or work.total > MAX_OPERATIONS:
            row["not_attempted_reason"] = "fixed auxiliary deadline or checkpoint limit"
            if "stop_error" not in output:
                output["stop_error"] = evidence.error(
                    "auxiliary:fixed-limit", RuntimeError(row["not_attempted_reason"]))
            continue
        row["attempted"] = True
        row["checkpoint_calls_before"] = work.total
        try:
            if index < 6:
                positive(index, row, stats, work)
            else:
                refusal(index, row, stats, work, foreign_holder, deadline)
            row["complete"] = row["passed"] = True
        except BaseException as error:
            row["first_error"] = evidence.error("auxiliary:" + row["name"], error)
        finally:
            row["checkpoint_calls_after"] = work.total
    output.update(complete=all(r["complete"] for r in rows),
                  passed=all(r["passed"] for r in rows))
    try:
        output["work"] = work.report()
        output["foreign_work"] = [v.report() for v in foreign_holder]
    except BaseException as error:
        output["report_error"] = evidence.error("auxiliary:work-report", error)
        output["complete"] = output["passed"] = False
    return output
