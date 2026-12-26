"""Fixed-work rational certificates. No libm, NumPy, native worker or model.

Saved floating-point numbers may supply candidate centres. Every acceptance
inequality below is instead evaluated using integers and Fraction exactly.
"""
from dataclasses import dataclass
from fractions import Fraction as Q

S = 1 << 160
N = 64
REDUCTION = 16
EXP_DOMAIN = Q(16)
MAX_BITS = 8192
I_LO, I_HI = Q(-7, 20), Q(1)
ETA = Q(4)
REFERENCE = (Q(3, 32), Q(1, 32), Q(3, 16))


class Refused(ValueError):
    pass


class Limited(RuntimeError):
    pass


def rational(value):
    if type(value) is int:
        value = Q(value)
    if type(value) is not Q:
        raise Refused("Explicit integer or Fraction required; no implicit float")
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > MAX_BITS:
        raise Limited("Rational bit bound")
    return value


def integer(value):
    if type(value) is not int or abs(value).bit_length() > MAX_BITS:
        raise Limited("Integer bit bound")
    return value


def ceil_div(n, d):
    integer(n); integer(d)
    if d <= 0:
        raise Refused("Positive integer denominator required")
    return integer(-((-n) // d))


def floor_q(x, scale=S):
    x = rational(x)
    return integer(integer(x.numerator * scale) // x.denominator)


def ceil_q(x, scale=S):
    x = rational(x)
    return ceil_div(integer(x.numerator * scale), x.denominator)


@dataclass(frozen=True)
class Interval:
    lo: Q
    hi: Q

    def __post_init__(self):
        rational(self.lo); rational(self.hi)
        if self.lo > self.hi:
            raise Refused("Ordered interval required")

    @property
    def width(self):
        return rational(self.hi - self.lo)


def point(q):
    q = rational(q)
    return Interval(q, q)


def outward(lo, hi):
    return Interval(Q(floor_q(lo), S), Q(ceil_q(hi), S))


def candidate(hint, radius):
    hint, radius = rational(hint), rational(radius)
    if radius <= 0 or radius > Q(1, 1024) or abs(hint) > 2:
        raise Refused("Frozen finite centre/radius domain")
    # This rounding is only a proposed centre; it proves no root accuracy.
    centre = Q(floor_q(hint, 1 << 48), 1 << 48)
    return Interval(centre - radius, centre + radius)


def polynomial(y, rho, kappa):
    y, rho, kappa = map(rational, (y, rho, kappa))
    return rational((1 + rho) * y + kappa * y * y * y)


class Engine:
    """The supplied audit object retains full logical requests and returns."""
    def __init__(self, audit):
        self.audit = audit

    def exp(self, x):
        result = self.audit.call("exp_enclosure", {"x": x}, lambda: self._exp(x))
        return result["interval"]

    def _exp(self, x):
        x = rational(x)
        if abs(x) > EXP_DOMAIN:
            raise Refused("Fixed exp domain |x| <= 16")
        a = abs(x) / REDUCTION
        n, d = a.numerator, a.denominator
        lower = upper = S
        sum_lower = sum_upper = S
        terms = []
        for k in range(1, N + 1):
            self.audit.tick("exp_positive_term")
            lower = integer(integer(lower * n) // integer(d * k))
            upper = ceil_div(integer(upper * n), integer(d * k))
            sum_lower = integer(sum_lower + lower)
            sum_upper = integer(sum_upper + upper)
            terms.append((k, lower, upper))
        self.audit.tick("exp_positive_tail")
        term65 = ceil_div(integer(upper * n), integer(d * 65))
        # For all subsequent terms, the ratio is at most a/66 <= 1/66.
        tail = ceil_div(integer(term65 * 66 * d), integer(66 * d - n))
        lo, hi = sum_lower, integer(sum_upper + tail)
        squares = []
        for k in range(4):
            self.audit.tick("exp_outward_square")
            lo = integer(integer(lo * lo) // S)
            hi = ceil_div(integer(hi * hi), S)
            squares.append((k + 1, lo, hi))
        positive = (lo, hi)
        if x < 0:
            self.audit.tick("exp_outward_reciprocal")
            lo, hi = integer((S * S) // hi), ceil_div(S * S, lo)
        return {"interval": Interval(Q(lo, S), Q(hi, S)),
                "scale": S, "degree": N, "reduction": REDUCTION,
                "a": a, "positive_terms": tuple(terms),
                "sum_lower": sum_lower, "sum_upper": sum_upper,
                "term65_upper": term65, "tail_upper": tail,
                "squares": tuple(squares), "positive_final": positive,
                "reciprocal_used": x < 0}

    def tanh_squared(self, z):
        result = self.audit.call("tanh_squared", {"z": z}, lambda: self._tanh_squared(z))
        return result["interval"]

    def _tanh_squared(self, z):
        if type(z) is not Interval:
            raise Refused("An explicit Z interval is required")
        minimum = Q(0) if z.lo <= 0 <= z.hi else min(abs(z.lo), abs(z.hi))
        maximum = max(abs(z.lo), abs(z.hi))
        low_exp = self.exp(2 * minimum)
        high_exp = self.exp(2 * maximum)
        low_tanh = rational((low_exp.lo - 1) / (low_exp.lo + 1))
        high_tanh = rational((high_exp.hi - 1) / (high_exp.hi + 1))
        if low_tanh < 0 or high_tanh >= 1:
            raise Refused("Positive-exp tanh transformation domain")
        result = outward(low_tanh * low_tanh, high_tanh * high_tanh)
        return {"interval": result, "absolute_z": Interval(minimum, maximum),
                "exp_at_twice_minimum": low_exp, "exp_at_twice_maximum": high_exp,
                "crosses_zero": z.lo <= 0 <= z.hi}

    def law_gate(self, raw_weights, increments):
        def compute():
            q, p = map(rational, raw_weights)
            xm, xp = map(rational, increments)
            if min(q, p) <= 0 or xp <= xm:
                raise Refused("Positive ordered two-atom full-rank law required")
            total, d = rational(q + p), rational(xp - xm)
            qm, pp = rational(q / total), rational(p / total)
            margin = rational(min(qm, pp) * d * d - 2 * Q(1, 4) * (I_HI - I_LO))
            return {"normalized": (qm, pp), "total_raw_mass": total,
                    "increment_difference": d, "common_A_upper": Q(1, 4),
                    "entire_box_margin": margin, "passed": margin > 0}
        result = self.audit.call("law_box_gate", {"raw_weights": raw_weights,
                                 "increments": increments}, compute)
        if not result["passed"]:
            raise Refused("Fixed entire-box sufficient gate not proved")
        return result

    def cubic_certificate(self, rhs, rho, kappa, hint, radius):
        def compute():
            r, k = rational(rho), rational(kappa)
            if r < 0 or k < 0 or type(rhs) is not Interval:
                raise Refused("Monotone cubic domain rho,kappa >= 0")
            bracket = candidate(hint, radius)
            left = polynomial(bracket.lo, r, k)
            right = polynomial(bracket.hi, r, k)
            return {"interval": bracket, "rhs": rhs, "rho": r, "kappa": k,
                    "left_polynomial": left, "right_polynomial": right,
                    "passed": left <= rhs.lo and right >= rhs.hi,
                    "global_derivative_lower": 1 + r}
        result = self.audit.call("cubic_certificate", {"rhs": rhs, "rho": rho,
            "kappa": kappa, "hint": hint, "radius": radius}, compute)
        if not result["passed"]:
            raise Refused("Fixed cubic endpoints do not certify the full RHS interval")
        return result["interval"]

    def c0(self, raw_weights, increments, children, fee, hint, radius, coefficients=REFERENCE):
        gate = self.law_gate(raw_weights, increments)
        if len(children) != 2 or any(type(x) is not Interval or x.lo < I_LO or x.hi > I_HI
                                    for x in children):
            raise Refused("Both complete child intervals must remain in the common box")
        rho, kappa, amplitude = map(rational, coefficients)
        if rho < 0 or kappa < 0 or not 0 <= amplitude <= Q(1, 4):
            raise Refused("Fixed nonnegative coefficient domain")
        qm, pp = gate["normalized"]
        d = gate["increment_difference"]
        left, right = children
        mean = outward(qm * left.lo + pp * right.lo, qm * left.hi + pp * right.hi)
        z = outward((right.lo - left.hi) / d, (right.hi - left.lo) / d)
        risk = self.tanh_squared(z)
        rhs = outward(mean.lo - amplitude * risk.hi, mean.hi - amplitude * risk.lo)
        root = self.cubic_certificate(rhs, rho, kappa, hint, radius)
        net = Interval(root.lo - rational(fee), root.hi - rational(fee))
        # These are dataflow witnesses, not a second root solve.
        self.audit.record("c0_dataflow", {"raw_weights": raw_weights, "increments": increments,
            "children": children, "coefficients": coefficients, "mean": mean,
            "z": z, "risk_squared": risk, "rhs": rhs, "cubic_root": root,
            "fee_outside_cubic": fee, "net_interval": net})
        if net.lo < I_LO or net.hi > I_HI:
            raise Refused("Certified net continuation leaves the fixed comparison box")
        return net

    def mass(self, log_weights):
        def compute():
            terms = tuple(point(Q(0)) if x is None else self.exp(rational(x)) for x in log_weights)
            bounds = Interval(sum((x.lo for x in terms), Q()), sum((x.hi for x in terms), Q()))
            return {"interval": bounds, "terms": terms,
                    "passed": bounds.lo >= Q(99, 100) and bounds.hi <= Q(101, 100)}
        result = self.audit.call("saved_log_mass", {"log_weights": log_weights}, compute)
        if not result["passed"]:
            raise Refused("Saved exponential action mass not certified in [0.99,1.01]")
        return result["interval"]

    def ce(self, values, hint, radius, *, log_weights=None, rational_weights=None):
        request = {"values": values, "hint": hint, "radius": radius,
                   "log_weights": log_weights, "rational_weights": rational_weights}
        result = self.audit.call("ce_certificate", request,
            lambda: self._ce(values, hint, radius, log_weights, rational_weights))
        if not result["passed"]:
            raise Refused("Fixed CE endpoints do not certify the full input intervals")
        return result["interval"]

    def _ce(self, values, hint, radius, logs, weights):
        if (logs is None) == (weights is None) or not 1 <= len(values) <= 3:
            raise Refused("Exactly one explicit bounded mass representation required")
        if any(type(q) is not Interval for q in values):
            raise Refused("CE requires complete value intervals")
        if logs is not None:
            if len(logs) != len(values) or not any(x is not None for x in logs):
                raise Refused("Supported saved log weights required")
            coefficients = tuple(Q(0) if x is None else Q(1) for x in logs)
            logarithms = tuple(Q(0) if x is None else rational(x) for x in logs)
        else:
            coefficients = tuple(map(rational, weights))
            if len(coefficients) != len(values) or min(coefficients) < 0 or sum(coefficients) <= 0:
                raise Refused("Nonnegative rational masses with positive total required")
            logarithms = (Q(0),) * len(values)
        bracket = candidate(hint, radius)
        left_terms, right_terms = [], []
        for mass, logarithm, value in zip(coefficients, logarithms, values):
            if mass == 0:
                left_terms.append(point(Q(0))); right_terms.append(point(Q(0))); continue
            low = self.exp(logarithm - ETA * value.lo + ETA * bracket.lo)
            high = self.exp(logarithm - ETA * value.hi + ETA * bracket.hi)
            left_terms.append(Interval(mass * low.lo, mass * low.hi))
            right_terms.append(Interval(mass * high.lo, mass * high.hi))
        left_upper = rational(sum((x.hi for x in left_terms), Q()))
        right_lower = rational(sum((x.lo for x in right_terms), Q()))
        return {"interval": bracket, "left_mass_terms": tuple(left_terms),
                "right_mass_terms": tuple(right_terms),
                "left_worst_mass_upper": left_upper,
                "right_worst_mass_lower": right_lower,
                "passed": left_upper <= 1 and right_lower >= 1,
                "criterion": "sum mass*exp(-4Q+4v)=1; no implicit normalization"}
