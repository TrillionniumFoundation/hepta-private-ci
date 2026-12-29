"""Directed-decimal enclosure of the complete continuous event stem.

All model data are exact Q40 integers. Binary64 source constants are converted
exactly, then arithmetic is enclosed in real intervals. This is an independent
forward evaluator: no native tape, AD implementation, or fitted error tolerance.
"""
from decimal import Decimal, Context, ROUND_FLOOR, ROUND_CEILING, ROUND_HALF_EVEN
from fractions import Fraction
import math

PRECISION = 80
LOW = Context(prec=PRECISION, rounding=ROUND_FLOOR)
HIGH = Context(prec=PRECISION, rounding=ROUND_CEILING)
NEAREST = Context(prec=PRECISION, rounding=ROUND_HALF_EVEN)
ZERO = Decimal(0)
ONE = Decimal(1)
Q = 1 << 40
D, L, INPUT, HEADS, PARAMETERS = 64, 2, 32, 28, 37212
FAMILIES = ("PERC", "MEM", "PRED", "CTRL", "VERIFY", "ACT", "LEARN")

class Interval:
    __slots__ = ("lo", "hi")
    def __init__(self, lo, hi=None):
        self.lo = lo if isinstance(lo, Decimal) else Decimal(lo)
        self.hi = self.lo if hi is None else (hi if isinstance(hi, Decimal) else Decimal(hi))
        if not self.lo.is_finite() or not self.hi.is_finite() or self.lo > self.hi:
            raise ValueError("invalid finite interval")

    @staticmethod
    def of(value):
        return value if isinstance(value, Interval) else Interval(value)

    @staticmethod
    def ratio(numerator, denominator):
        a, b = Decimal(numerator), Decimal(denominator)
        if b <= 0:
            raise ValueError("positive denominator required")
        return Interval(LOW.divide(a, b), HIGH.divide(a, b))

    @staticmethod
    def binary64(value):
        if not isinstance(value, float) or not math.isfinite(value):
            raise ValueError("finite binary64 constant required")
        return Interval(Decimal.from_float(value))

    def __neg__(self):
        # Decimal unary minus could round through the unrelated default context.
        return Interval(self.hi.copy_negate(), self.lo.copy_negate())

    def __add__(self, other):
        b = self.of(other)
        return Interval(LOW.add(self.lo, b.lo), HIGH.add(self.hi, b.hi))
    __radd__ = __add__

    def __sub__(self, other):
        return self + -self.of(other)

    def __rsub__(self, other):
        return self.of(other) + -self

    def __mul__(self, other):
        b = self.of(other)
        low = [LOW.multiply(a, c) for a in (self.lo, self.hi) for c in (b.lo, b.hi)]
        high = [HIGH.multiply(a, c) for a in (self.lo, self.hi) for c in (b.lo, b.hi)]
        return Interval(min(low), max(high))
    __rmul__ = __mul__

    def scale(self, value):
        """Exact-point coefficient; all frozen weights use this cheaper path."""
        if not isinstance(value, Decimal):
            value = Decimal(value)
        if value >= 0:
            return Interval(LOW.multiply(self.lo, value), HIGH.multiply(self.hi, value))
        return Interval(LOW.multiply(self.hi, value), HIGH.multiply(self.lo, value))

    def __truediv__(self, other):
        b = self.of(other)
        if b.lo <= 0 <= b.hi:
            raise ZeroDivisionError("interval contains zero")
        inverse = Interval(LOW.divide(ONE, b.hi), HIGH.divide(ONE, b.lo))
        return self * inverse

    def __rtruediv__(self, other):
        return self.of(other) / self

    def square(self):
        if self.lo >= 0:
            return Interval(LOW.multiply(self.lo, self.lo), HIGH.multiply(self.hi, self.hi))
        if self.hi <= 0:
            return (-self).square()
        return Interval(0, max(HIGH.multiply(self.lo, self.lo), HIGH.multiply(self.hi, self.hi)))

    def exp(self):
        # exp is correctly rounded to nearest by Decimal's contract; adjacent
        # representable values outwardly enclose the exact endpoint exponential.
        lo = NEAREST.exp(self.lo)
        hi = NEAREST.exp(self.hi)
        return Interval(NEAREST.next_minus(lo), NEAREST.next_plus(hi))

    def sqrt(self):
        if self.lo < 0:
            raise ValueError("negative square-root interval")
        lo, hi = NEAREST.sqrt(self.lo), NEAREST.sqrt(self.hi)
        return Interval(max(ZERO, NEAREST.next_minus(lo)), NEAREST.next_plus(hi))

    def clip(self, low=ZERO, high=ONE):
        return Interval(max(low, min(high, self.lo)), max(low, min(high, self.hi)))

    def positive(self):
        return Interval(max(ZERO, self.lo), max(ZERO, self.hi))

    def negative(self):
        return Interval(min(ZERO, self.lo), min(ZERO, self.hi))

    def hull(self, other):
        return Interval(min(self.lo, other.lo), max(self.hi, other.hi))

    def record(self):
        return {"lower": str(self.lo), "upper": str(self.hi),
                "width_upper": str(HIGH.subtract(self.hi, self.lo))}


# Exactly the binary64 literal constants of the frozen continuous reference.
C = {name: Interval.binary64(value) for name, value in {
    "threshold": .825, "call_a": 469/2474, "call_u": 2944/11133,
    "call_w": 640/3711, "dt_floor": .05, "dt_range": .95,
    "residual": 2**-.5, "epsilon": 1e-6,
}.items()}
PHI_COEFFICIENTS = [Interval.ratio(1, math.factorial(k+1)) for k in range(65)]
_tail = Fraction(3, 4)**65 / math.factorial(66) / (1-Fraction(3, 4)/67)
PHI_TAIL = Interval.ratio(_tail.numerator, _tail.denominator).hi

def phi(gap):
    if max(gap.lo.copy_abs(), gap.hi.copy_abs()) > Decimal("0.75"):
        raise ValueError("phi interval exceeds the proved tail domain")
    value = PHI_COEFFICIENTS[-1]
    for coefficient in reversed(PHI_COEFFICIENTS[:-1]):
        value = coefficient - gap * value
    return value + Interval(PHI_TAIL.copy_negate(), PHI_TAIL)

def sigmoid(value):
    return 1 / (1 + (-value).exp())

def matrices(parameters):
    if len(parameters) != PARAMETERS or any(type(v) is not int for v in parameters):
        raise ValueError("37212 exact integer parameters required")
    exact = []
    for value in parameters:
        converted = Interval.ratio(value, Q)
        if converted.lo != converted.hi:
            raise ValueError("precision insufficient for exact Q40 input")
        exact.append(converted.lo)
    names = [("input", D, INPUT)]
    names += [(f"layer{layer}.{kind}", D, D) for layer in range(L)
              for kind in ("drive", "time", "gate", "out")]
    names += [("head."+name, 4, D) for name in FAMILIES]
    result, offset = {}, 0
    for name, rows, columns in names:
        end = offset + rows*columns
        result[name] = (exact[offset:end], exact[end:end+rows], rows, columns)
        offset = end+rows
    if offset != PARAMETERS:
        raise AssertionError("layout does not cover the complete model")
    return result

def matrix_apply(matrix, vector):
    weights, bias, rows, columns = matrix
    if len(vector) != columns:
        raise ValueError("matrix input shape mismatch")
    result = []
    for row in range(rows):
        total = Interval(bias[row])
        for column in range(columns):
            total = total + vector[column].scale(weights[row*columns+column])
        result.append(total)
    return result

def scalar(drive, time, gate_pre, b0, ready0):
    cx = C["threshold"]-drive
    y = cx.positive()
    z = (-y).exp()
    z2 = z.square()
    z4 = z2.square()
    gap = 1-z
    call = (gap.square()*(C["call_a"]*(2+z)+C["call_u"]*(3+2*z+z2))
            + C["call_w"]*(y*z4-gap)).clip()
    put = ((1+3*y)*(-3*y).exp()).clip()
    hit_pos = (Interval.ratio(5,8)+y/2)*(-2*y).exp()
    hit_neg = 1-Interval.ratio(3,8)*(2*cx.negative()).exp()
    hit = (hit_pos if cx.lo >= 0 else hit_neg if cx.hi < 0 else hit_pos.hull(hit_neg)).clip()
    dt = C["dt_floor"]+C["dt_range"]*sigmoid(time)
    lam = Interval.ratio(1,2)+hit
    equilibrium = Interval.ratio(1,2)/lam
    steady = (3*call+9*put+4*equilibrium*hit)/16
    db = (-Interval.ratio(3,4)*dt).exp()
    da = (-lam*dt).exp()
    coupling = Interval.ratio(3,16)*hit*dt*db*phi((lam-Interval.ratio(3,4))*dt)
    b = db*b0+coupling*ready0+(1-db)*steady-coupling*equilibrium
    ready = da*ready0+(1-da)*equilibrium
    boundary = 6*(b-Interval.ratio(3,8))
    return b, ready, boundary*sigmoid(gate_pre)

def objective(parameters, rows, initial, targets):
    if not 1 <= len(rows) <= 16 or len(targets) != len(rows):
        raise ValueError("one to sixteen complete target events required")
    if len(initial) != 2*L*D or any(type(v) is not int or not 0 <= v <= Q for v in initial):
        raise ValueError("exact initial state in the unit square required")
    mats = matrices(parameters)
    state = [Interval.ratio(value, Q) for value in initial]
    total, head_intervals, rms_intervals = Interval(0), [], []
    for (reset, features), target in zip(rows, targets):
        if type(reset) is not int or reset not in (0,1) or len(features) != INPUT:
            raise ValueError("invalid event")
        if any(type(v) is not int for v in features):
            raise ValueError("exact event integers required")
        if len(target) != HEADS or any(type(v) is not int or not -Q <= v <= Q for v in target):
            raise ValueError("exact seven-head targets required")
        if reset:
            state = [Interval.ratio(1,2) for _ in state]
        x = matrix_apply(mats["input"], [Interval.ratio(v,Q) for v in features])
        event_rms = []
        for layer in range(L):
            rms = (sum((v.square() for v in x), Interval(0))/D+C["epsilon"]).sqrt()
            event_rms.append(rms.record())
            norm = [v/rms for v in x]
            drive, time, gate = [matrix_apply(mats[f"layer{layer}.{kind}"], norm)
                                 for kind in ("drive","time","gate")]
            mix = []
            at = 2*D*layer
            for row in range(D):
                b, ready, value = scalar(drive[row],time[row],gate[row],state[at+row],state[at+D+row])
                state[at+row], state[at+D+row] = b, ready
                mix.append(value)
            out = matrix_apply(mats[f"layer{layer}.out"],mix)
            x = [v+C["residual"]*o for v,o in zip(x,out)]
        heads = [v for family in FAMILIES for v in matrix_apply(mats["head."+family],x)]
        for value, desired in zip(heads,target):
            total = total+(value-Interval.ratio(desired,Q)).square()
        head_intervals.append([v.record() for v in heads])
        rms_intervals.append(event_rms)
    loss = total/(2*len(rows))
    return {"loss":loss.record(),"heads":head_intervals,"rms":rms_intervals,
            "state":[v.record() for v in state],"parameter_count":PARAMETERS,
            "precision_decimal_digits":PRECISION,"phi_degree":64,
            "phi_tail_upper":str(PHI_TAIL),"semantics":"real arithmetic; exact Q40 data and frozen binary64 source constants"}
