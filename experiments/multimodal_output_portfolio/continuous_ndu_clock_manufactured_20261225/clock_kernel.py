"""Independent bounded symmetric clock kernel; no legacy H1 API changes."""
from dataclasses import dataclass, asdict
import math

RHO, KAPPA, A = .2, .1, .25
GRIDS = (8, 16, 32, 64)
STEPS = tuple(1/(m*m) for m in GRIDS)
VARIANTS = ("correct", "risk_extra_h", "reaction_unscaled")
ROOT_TOL = 2.0**-49
MAX_ITERATIONS = 64


@dataclass
class Work:
    entered: int = 0
    completed: int = 0
    equation_evaluations: int = 0
    derivative_evaluations: int = 0
    newton_or_bisection_updates: int = 0

    def snapshot(self):
        return asdict(self)


@dataclass(frozen=True)
class Root:
    value: float
    residual: float
    iterations: int
    evaluations: int


class NumericalFailure(ArithmeticError):
    def __init__(self, message, evidence):
        super().__init__(message)
        self.evidence = evidence


def coefficients(h, variant):
    if (type(h) is not float or h not in STEPS
            or type(variant) is not str or variant not in VARIANTS):
        raise ValueError("Only the four frozen clock steps and three named variants")
    reaction_scale = 1. if variant == "reaction_unscaled" else h
    risk_scale = h if variant == "risk_extra_h" else 1.
    return 1+reaction_scale*RHO, reaction_scale*KAPPA, risk_scale*A


def solve(rhs, h, variant, work):
    """Solve a*w+b*w^3=rhs; report actual F64 residual and all equation work."""
    a, b, _ = coefficients(h, variant)
    if type(rhs) is not float or not math.isfinite(rhs) or abs(rhs) > 8.:
        raise ValueError("Finite registered RHS in [-8,8] required")
    if type(work) is not Work:
        raise ValueError("Exact local work ledger required")
    work.entered += 1
    before = work.equation_evaluations
    sign = -1. if rhs < 0 else 1.
    target = abs(rhs)
    lo, hi, w = 0., target/a, target/a
    local_updates = 0
    tolerance = ROOT_TOL*max(1., target)

    def equation(value):
        work.equation_evaluations += 1
        result = (a+b*value*value)*value-target
        if not math.isfinite(result):
            raise NumericalFailure("Nonfinite cubic evaluation", {
                "rhs":rhs, "h":h, "variant":variant, "w":value,
                "work":work.snapshot()})
        return result

    for _ in range(MAX_ITERATIONS+1):
        residual = equation(w)
        if abs(residual) <= tolerance:
            work.completed += 1
            return Root(sign*w, sign*residual, local_updates,
                        work.equation_evaluations-before)
        if residual > 0:
            hi = w
        else:
            lo = w
        if local_updates == MAX_ITERATIONS:
            break
        derivative = a+3*b*w*w
        work.derivative_evaluations += 1
        candidate = w-residual/derivative
        if not math.isfinite(candidate) or not lo < candidate < hi:
            candidate = lo+(hi-lo)/2
        if candidate == w or candidate == lo or candidate == hi:
            raise NumericalFailure("Representable bracket stagnation", {
                "rhs":rhs, "h":h, "variant":variant, "lower":lo,
                "upper":hi, "w":w, "residual":residual,
                "tolerance":tolerance, "work":work.snapshot()})
        w = candidate
        local_updates += 1
        work.newton_or_bisection_updates += 1
    raise NumericalFailure("Fixed iteration cap exhausted", {
        "rhs":rhs, "h":h, "variant":variant, "lower":lo, "upper":hi,
        "w":w, "residual":residual, "tolerance":tolerance,
        "work":work.snapshot()})


def rhs_from_children(left, right, h, variant):
    _, _, risk = coefficients(h, variant)
    if not all(type(x) is float and math.isfinite(x) and abs(x) <= 4.
               for x in (left, right)):
        raise ValueError("Finite registered children in [-4,4] required")
    z = (right-left)/2
    return (left+right)/2-risk*math.tanh(z)**2
