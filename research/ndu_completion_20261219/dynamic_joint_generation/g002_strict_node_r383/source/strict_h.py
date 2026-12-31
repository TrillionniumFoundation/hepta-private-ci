"""SOURCE_ONLY. Strict real H enclosures and bounded inverse on [-4,0].

No Torch, NumPy, float arithmetic, transcendental library, or root oracle.
Targets are explicitly distinguished; a machine result is never an enclosure.
"""
from dataclasses import dataclass
from fractions import Fraction
from dyadic_interval import Box, Grid, IntervalFailure

PROFILE_TARGET = "PROFILE_PARAMETER_REAL_LIFT"
SOURCE_TARGET = "SOURCE_COEFFICIENT_REAL_LIFT"
DELTA_WORD = "3ff0000000000000"
RHO_WORD = "3f947ae147ae147b"
LAMBDA_WORD = "3f747ae147ae147b"
BETA_WORD = "3fb999999999999a"
SOURCE_A_WORD = "3ff051eb851eb852"
EXTERNAL_FRACTION_BITS = 2048


def _external_fraction(value):
    if type(value) is not Fraction:
        raise IntervalFailure("explicit external Fraction required")
    if max(abs(value.numerator).bit_length(),
           value.denominator.bit_length()) > EXTERNAL_FRACTION_BITS:
        raise IntervalFailure("external rational exceeds 2048-bit contract")
    return value


def binary64_fraction(word):
    if type(word) is not str or len(word) != 16:
        raise IntervalFailure("one 16-character binary64 hex word required")
    if any(c not in "0123456789abcdef" for c in word):
        raise IntervalFailure("lowercase hexadecimal word required")
    raw = int(word, 16)
    sign = -1 if raw >> 63 else 1
    exponent = (raw >> 52) & 2047
    fraction = raw & ((1 << 52) - 1)
    if exponent == 2047:
        raise IntervalFailure("non-finite binary64 word")
    if exponent == 0:
        significand, shift = fraction, -1074
    else:
        significand, shift = (1 << 52) + fraction, exponent - 1075
    if shift >= 0:
        return Fraction(sign * (significand << shift))
    return Fraction(sign * significand, 1 << (-shift))


@dataclass(frozen=True)
class HProfile:
    target: str
    a: Fraction
    b: Fraction

    @classmethod
    def fixed(cls, target):
        delta = binary64_fraction(DELTA_WORD)
        rho = binary64_fraction(RHO_WORD)
        lam = binary64_fraction(LAMBDA_WORD)
        if target == PROFILE_TARGET:
            a, b = 1 + delta * rho, delta * lam
        elif target == SOURCE_TARGET:
            a, b = binary64_fraction(SOURCE_A_WORD), binary64_fraction(LAMBDA_WORD)
        else:
            raise IntervalFailure("explicit supported H target required")
        return cls(target, a, b)

    def validate(self):
        if type(self.a) is not Fraction or type(self.b) is not Fraction:
            raise IntervalFailure("exact Fraction coefficients required")
        expected = HProfile.fixed(self.target)
        if self.a != expected.a or self.b != expected.b:
            raise IntervalFailure("fixed profile coefficient mismatch")
        if not (Fraction(1) < self.a - self.b and
                self.a < 2 and 0 < self.b < Fraction(1, 128)):
            raise IntervalFailure("fixed slope or curvature bounds failed")

    @property
    def slope_low(self):
        return self.a - self.b

    @property
    def slope_high(self):
        return self.a + self.b


class HEngine:
    def __init__(self, target, working_bits):
        self.profile = HProfile.fixed(target)
        self.profile.validate()
        self.grid = Grid(working_bits)
        self.exp_degree = working_bits + (working_bits & 1)
        self.log_terms = (working_bits + 9) // 2
        self.h_calls = 0
        self.exp_calls = 0
        self.log_calls = 0
        self._log_two = None

    def _exp_horner(self, u, degree):
        g = self.grid
        one = g.box(g.scale, g.scale)
        value = one
        for k in range(degree, 0, -1):
            value = g.sub(one, g.mul_div(u, value, k))
            value = g.clip(value, Fraction(1, 2), Fraction(1))
        return value

    def _exp_negative(self, amount):
        # amount in [0,8]; e**(-amount) = (e**(-amount/16))**16.
        g = self.grid
        amount = g.rational(amount)
        if not 0 <= amount <= 8:
            raise IntervalFailure("negative exponential outside [0,8]")
        self.exp_calls += 1
        if amount == 0:
            return g.box(g.scale, g.scale)
        u = g.clip(g.point(amount / 16), Fraction(0), Fraction(1, 2))
        even = self._exp_horner(u, self.exp_degree)
        odd = self._exp_horner(u, self.exp_degree + 1)
        value = g.clip(g.box(odd.lo, even.hi), Fraction(0), Fraction(1))
        for _ in range(4):
            value = g.clip(g.mul_div(value, value), Fraction(0), Fraction(1))
        return value

    def _log_one_plus(self, argument):
        # 2 atanh(z), z=argument/(2+argument), z in [0,1/3].
        g = self.grid
        argument = g.rational(argument)
        if not 0 <= argument <= 1:
            raise IntervalFailure("log1p argument outside [0,1]")
        self.log_calls += 1
        if argument == 0:
            return g.box(0, 0)
        z = g.clip(g.point(argument / (2 + argument)),
                   Fraction(0), Fraction(1, 2))
        square = g.clip(g.mul_div(z, z), Fraction(0), Fraction(1, 4))
        count = self.log_terms
        value = g.point(Fraction(1, 2 * count - 1))
        for j in range(count - 2, -1, -1):
            value = g.add(g.point(Fraction(1, 2 * j + 1)),
                          g.mul_div(square, value))
            value = g.clip(value, Fraction(0), Fraction(2))
        value = g.scale_by(g.mul_div(z, value), Fraction(2))
        # Exact positive remainder <= 4**(-count).
        tail = g.point(Fraction(1, 1 << (2 * count)))
        return g.clip(g.box(value.lo, value.hi + tail.hi),
                      Fraction(0), Fraction(1))

    def _log_cosh(self, x):
        g = self.grid
        x = g.rational(x)
        if not -4 <= x <= 0:
            raise IntervalFailure("H input outside [-4,0]")
        if x == 0:
            return g.box(0, 0)
        if self._log_two is None:
            self._log_two = self._log_one_plus(Fraction(1))
        exponential = self._exp_negative(2 * abs(x))
        lo, hi = g.endpoints(exponential)
        lower = self._log_one_plus(lo)
        upper = self._log_one_plus(hi)
        logarithm = g.box(lower.lo, upper.hi)
        value = g.sub(g.add(g.point(abs(x)), logarithm), self._log_two)
        return g.clip(value, Fraction(0), abs(x))

    def h(self, x):
        self.h_calls += 1
        g = self.grid
        x = g.rational(_external_fraction(x))
        if not -4 <= x <= 0:
            raise IntervalFailure("H input outside [-4,0]")
        if x == 0:
            return g.box(0, 0)
        value = g.add(g.point(self.profile.a * x),
                      g.scale_by(self._log_cosh(x), self.profile.b))
        # H(x) <= 0 throughout the declared domain.
        value = g.clip(value, -4 * self.profile.a, Fraction(0))
        if g.width(value) > Fraction(128, g.scale):
            raise IntervalFailure("proved H width bound violated")
        return value

    def metadata(self):
        return dict(self.grid.metadata(), target=self.profile.target,
                    h_calls=self.h_calls, exp_calls=self.exp_calls,
                    log_calls=self.log_calls, exp_degree=self.exp_degree,
                    log_terms=self.log_terms)


def _inverse_interval_impl(rhs_low, rhs_high, target, output_bits, journal):
    if type(output_bits) is not int or not 16 <= output_bits <= 128:
        raise IntervalFailure("output bits outside [16,128]")
    engine = HEngine(target, output_bits + 24)
    g, profile = engine.grid, engine.profile
    journal["engine"] = engine
    g.rational(_external_fraction(rhs_low))
    g.rational(_external_fraction(rhs_high))
    if rhs_low > rhs_high:
        raise IntervalFailure("reversed rhs interval")
    tolerance = Fraction(1, 1 << output_bits)
    if rhs_high - rhs_low > profile.slope_low * tolerance / 4:
        raise IntervalFailure("rhs interval too wide for requested output")
    if rhs_high > 0:
        raise IntervalFailure("positive rhs outside H([-4,0])")
    lower_h = engine.h(Fraction(-4))
    lower_boundary_interval = g.endpoints(lower_h)
    journal["domain_lower_h_interval"] = lower_boundary_interval
    _, certified_lower_boundary = lower_boundary_interval
    if rhs_low < certified_lower_boundary:
        raise IntervalFailure("lower domain boundary not certified")
    bracket = g.box(-4 * g.scale, 0)
    steps = []
    journal["steps"] = steps
    maximum_iterations = output_bits + 8
    for iteration in range(maximum_iterations + 1):
        if g.width(bracket) <= tolerance:
            lo, hi = g.endpoints(bracket)
            return {
                "status": "ENCLOSED",
                "target": target,
                "rhs": (rhs_low, rhs_high),
                "domain_lower_h_interval": lower_boundary_interval,
                "bracket": (lo, hi),
                "width": hi - lo,
                "tolerance": tolerance,
                "iterations": iteration,
                "steps": steps,
                "work": engine.metadata(),
            }
        if iteration == maximum_iterations:
            break
        middle = Fraction(bracket.lo + bracket.hi, 2 * g.scale)
        h_middle = engine.h(middle)
        h_low, h_high = g.endpoints(h_middle)
        old = bracket
        middle_grid = g.point(middle)
        if h_high < rhs_low:
            branch = "ROOT_RIGHT"
            bracket = g.box(max(bracket.lo, middle_grid.lo), bracket.hi)
        elif h_low > rhs_high:
            branch = "ROOT_LEFT"
            bracket = g.box(bracket.lo, min(bracket.hi, middle_grid.hi))
        else:
            branch = "OVERLAP_SLOPE"
            # Both residual bounds have the indicated signs in this branch.
            low = middle + (rhs_low - h_high) / profile.slope_low
            high = middle + (rhs_high - h_low) / profile.slope_low
            low_grid, high_grid = g.point(low), g.point(high)
            bracket = g.box(max(bracket.lo, low_grid.lo),
                            min(bracket.hi, high_grid.hi))
        if not old.lo <= bracket.lo <= bracket.hi <= old.hi:
            raise IntervalFailure("inverse intersection lost nesting")
        steps.append({
            "iteration": iteration, "branch": branch, "middle": middle,
            "h_interval": (h_low, h_high),
            "before": g.endpoints(old), "after": g.endpoints(bracket),
        })
    raise IntervalFailure("inverse iteration budget exhausted")


def inverse_interval(rhs_low, rhs_high, target, output_bits=80, journal=None):
    """Return an enclosure; on failure retain the completed arithmetic prefix.

    An optional caller-owned empty dict remains inspectable even if this call
    raises. It does not claim preservation after process kill or memory failure.
    """
    if journal is None:
        journal = {}
    if type(journal) is not dict or journal:
        raise IntervalFailure("fresh inverse journal required")
    journal.update(status="STARTED", target=target, output_bits=output_bits,
                   rhs=(rhs_low, rhs_high), steps=[])
    try:
        result = _inverse_interval_impl(rhs_low, rhs_high, target,
                                        output_bits, journal)
        journal["status"] = "ENCLOSED"
        journal["result"] = result
        return result
    except Exception as error:
        journal["status"] = "FAILED"
        journal["error_type"] = type(error).__name__
        journal["error"] = str(error)
        raise
    finally:
        engine = journal.pop("engine", None)
        if engine is not None:
            journal["work"] = engine.metadata()
