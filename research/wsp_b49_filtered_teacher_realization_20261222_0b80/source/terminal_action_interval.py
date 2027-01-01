"""Source-only exact action-interval interface; not executed or qualified.

The caller supplies four fixed scores as exact Fractions, a legal mask, and a
fixed teacher action. The output constrains a shared terminal score g: Q4=-g,
Q5=g. No files, model words, sigmoid, matrix, solver, or forward are evaluated.
"""
from dataclasses import dataclass
from fractions import Fraction as F


def need(condition, message):
    if not condition:
        raise ValueError(message)


def bounded_fraction(value):
    need(type(value) is F, "exact Fraction input required")
    need(max(abs(value.numerator).bit_length(), value.denominator.bit_length())
         <= 16384, "input rational bit bound")
    return value


@dataclass(frozen=True)
class Interval:
    lower: F
    upper: F
    lower_open: bool = False
    upper_open: bool = False
    empty_reason: str | None = None

    @property
    def empty(self):
        return self.empty_reason is not None

    def record(self):
        return dict(lower=str(self.lower), upper=str(self.upper),
                    lower_open=self.lower_open, upper_open=self.upper_open,
                    empty=self.empty, reason=self.empty_reason)


def canonical_interval(lower, upper, lower_open=False, upper_open=False,
                       reason="incompatible terminal-score bounds"):
    bounded_fraction(lower); bounded_fraction(upper)
    need(type(lower_open) is bool and type(upper_open) is bool, "boolean endpoints")
    empty = lower > upper or (lower == upper and (lower_open or upper_open))
    return Interval(lower, upper, lower_open, upper_open, reason if empty else None)


def intersect(left, right):
    need(type(left) is Interval and type(right) is Interval, "interval objects")
    if left.empty:
        return left
    if right.empty:
        return right
    lower = max(left.lower, right.lower)
    upper = min(left.upper, right.upper)
    lo = ((left.lower == lower and left.lower_open)
          or (right.lower == lower and right.lower_open))
    hi = ((left.upper == upper and left.upper_open)
          or (right.upper == upper and right.upper_open))
    return canonical_interval(lower, upper, lo, hi)


def teacher_interval(fixed_scores, legal, teacher):
    """Exact scalar-score condition with first-index ties.

    This constrains real g in [-1,1]; it does not assert that every such g is
    reachable by the clipped F64 sigmoid or by a shared 49-parameter head.
    """
    need(type(fixed_scores) in (tuple, list) and len(fixed_scores) == 4,
         "four fixed scores")
    q = tuple(bounded_fraction(x) for x in fixed_scores)
    need(q[0] == 0, "original STOP score is zero")
    need(type(legal) in (tuple, list) and len(legal) == 6
         and all(type(x) is bool for x in legal), "six boolean legal flags")
    need(type(teacher) is int and 0 <= teacher < 6 and legal[teacher],
         "teacher must be a legal action")
    lower, upper, lower_open, upper_open = F(-1), F(1), False, False

    def lower_bound(value, strict):
        nonlocal lower, lower_open
        if value > lower:
            lower, lower_open = value, strict
        elif value == lower:
            lower_open = lower_open or strict

    def upper_bound(value, strict):
        nonlocal upper, upper_open
        if value < upper:
            upper, upper_open = value, strict
        elif value == upper:
            upper_open = upper_open or strict

    if teacher < 4:
        c = q[teacher]
        for other in range(4):
            if other == teacher or not legal[other]:
                continue
            if (other < teacher and c <= q[other]) or (other > teacher and c < q[other]):
                return Interval(F(0), F(0), False, False,
                                "teacher loses a fixed-score comparison")
        if legal[4]:
            lower_bound(-c, False)
        if legal[5]:
            upper_bound(c, False)
    elif teacher == 4:
        for other in range(4):
            if legal[other]:
                upper_bound(-q[other], True)
        if legal[5]:
            upper_bound(F(0), False)
    else:
        for other in range(4):
            if legal[other]:
                lower_bound(q[other], True)
        if legal[4]:
            lower_bound(F(0), True)
    return canonical_interval(lower, upper, lower_open, upper_open)


def shared_score_interval(intervals):
    """Caller must establish identical H/producer semantics; no grouping here."""
    need(type(intervals) in (tuple, list) and bool(intervals), "nonempty fixed group")
    result = Interval(F(-1), F(1))
    for row in intervals:
        result = intersect(result, row)
        if result.empty:
            break
    return result
