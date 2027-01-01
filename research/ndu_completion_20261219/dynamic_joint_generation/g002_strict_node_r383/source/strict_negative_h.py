"""SOURCE_ONLY: strict negative-RHS inverse for the two original H targets.

A separate successor of strict_h.py, not a relaxation of its [-4,0] guard.
Only exact integers/Fraction/directed dyadics; no float, sqrt, model or provider.
The caller owns a fresh journal before every call. No process lifecycle here.
"""
from fractions import Fraction
from strict_h import HEngine, HProfile, _external_fraction
from dyadic_interval import IntervalFailure

RHS_ABS_LIMIT = 1 << 20
OUTPUT_BITS_MIN = 16
OUTPUT_BITS_MAX = 128
WORKING_EXTRA_BITS = 32
H_WIDTH_GRID_UNITS = 1024
TAIL_POWER = 64


def _require(condition, message):
    if not condition:
        raise IntervalFailure(message)


class NegativeHEngine(HEngine):
    """H(x)=a*x+b*logcosh(x) on [-2**20,0], with original coefficients.

    Negative-side slopes are m=a-b and a, not the positive-side upper a+b.
    Public h() and the inverse retain explicit bounds and finite work budgets.
    """
    def __init__(self, target, working_bits):
        super().__init__(target, working_bits)
        _require(48 <= working_bits <= 160, "negative-H working precision")
        self.log2_series_calls = 0
        self.log2_series_terms = 0
        self.negative_exp_requests = 0
        self.negative_exp_cutoffs = 0
        self.additional_squarings = 0
        self.tail_proposals = 0
        self.tail_squarings = 0
        self.log2_certificate = None

    def log_two(self):
        if self._log_two is not None:
            return self._log_two
        g = self.grid
        self.log2_series_calls += 1
        count = g.bits
        value = g.box(0, 0)
        power = 3
        for k in range(count):
            term = Fraction(2, (2*k + 1) * power)
            value = g.add(value, g.point(term))
            power *= 9
            self.log2_series_terms += 1
        # power=3**(2K+1); positive tail <= 9/(4*(2K+1)*power).
        tail = Fraction(9, 4*(2*count + 1)*power)
        tail_box = g.point(tail)
        self._log_two = g.clip(
            g.box(value.lo, value.hi + tail_box.hi), Fraction(0), Fraction(1))
        self.log2_certificate = dict(
            terms=count, partial_sum_interval=g.endpoints(value),
            exact_tail_upper=tail, interval=g.endpoints(self._log_two),
            series="2*sum_k>=0 (1/3)**(2*k+1)/(2*k+1)")
        return self._log_two

    def exp_negative_extended(self, amount):
        g = self.grid
        amount = g.rational(amount)
        _require(Fraction(0) <= amount <= 2*RHS_ABS_LIMIT,
                 "negative exponential amount outside fixed extended domain")
        self.negative_exp_requests += 1
        if amount == 0:
            return g.box(g.scale, g.scale)
        cutoff = g.bits + 8
        if amount >= cutoff:
            # e>2 and amount>=integer cutoff imply exp(-amount)<=2**-cutoff.
            self.negative_exp_cutoffs += 1
            return g.box(0, g.point(Fraction(1, 1 << cutoff)).hi)
        reduced, count = amount, 0
        while reduced > 8:
            reduced /= 2
            count += 1
        _require(count <= 5, "proved at-most-five extra exponential squarings")
        value = super()._exp_negative(reduced)
        for _ in range(count):
            value = g.clip(g.mul_div(value, value), Fraction(0), Fraction(1))
            self.additional_squarings += 1
        return value

    def h(self, x):
        self.h_calls += 1
        g = self.grid
        x = g.rational(_external_fraction(x))
        _require(-RHS_ABS_LIMIT <= x <= 0, "extended H input outside [-2**20,0]")
        if x == 0:
            return g.box(0, 0)
        log2 = self.log_two()
        exp_value = self.exp_negative_extended(-2*x)
        exp_lo, exp_hi = g.endpoints(exp_value)
        log_lo = self._log_one_plus(exp_lo)
        log_hi = self._log_one_plus(exp_hi)
        remainder = g.box(log_lo.lo, log_hi.hi)
        value = g.add(
            g.sub(g.point(self.profile.slope_low*x), g.scale_by(log2, self.profile.b)),
            g.scale_by(remainder, self.profile.b))
        # a*x <= H(x) <= (a-b)*x for x<=0.
        value = g.clip(value, self.profile.a*x, self.profile.slope_low*x)
        _require(g.width(value) <= Fraction(H_WIDTH_GRID_UNITS, g.scale),
                 "proved extended H enclosure-width budget")
        return value

    def analytic_tail(self, rhs_low, rhs_high):
        """Return a valid root proposal, whether or not already narrow."""
        g, profile = self.grid, self.profile
        self.tail_proposals += 1
        log_lo, log_hi = g.endpoints(self.log_two())
        length = -rhs_high / profile.a
        _require(length >= 0, "negative RHS tail length")
        # x<=rhs_high/a=-L; exp(2*x)<=(1+2*L/N)**(-N).
        factor = Fraction(TAIL_POWER) / (TAIL_POWER + 2*length)
        value = g.clip(g.point(factor), Fraction(0), Fraction(1))
        powers = [g.endpoints(value)]
        for _ in range(6):
            value = g.clip(g.mul_div(value, value), Fraction(0), Fraction(1))
            powers.append(g.endpoints(value))
            self.tail_squarings += 1
        _, exp_upper = g.endpoints(value)
        low = (rhs_low + profile.b*log_lo - profile.b*exp_upper) / profile.slope_low
        high = (rhs_high + profile.b*log_hi) / profile.slope_low
        return (low, high), dict(
            length_lower=length, exponent_bound_N=TAIL_POWER,
            rational_factor=factor, power_intervals=powers,
            exponential_upper=exp_upper, log2_interval=(log_lo, log_hi),
            unrounded_root_proposal=(low, high),
            formula="[(r+b*log2_lo-b*E)/m,(s+b*log2_hi)/m]")

    def metadata(self):
        return dict(super().metadata(),
                    domain=(-RHS_ABS_LIMIT, 0),
                    fixed_profile=dict(target=self.profile.target,
                                       a=self.profile.a, b=self.profile.b,
                                       negative_slope_low=self.profile.slope_low,
                                       negative_slope_high=self.profile.a),
                    log2_series_calls=self.log2_series_calls,
                    log2_series_terms=self.log2_series_terms,
                    negative_exp_requests=self.negative_exp_requests,
                    negative_exp_cutoffs=self.negative_exp_cutoffs,
                    additional_exp_squarings=self.additional_squarings,
                    tail_proposals=self.tail_proposals,
                    tail_squarings=self.tail_squarings,
                    interval_H_width_units=H_WIDTH_GRID_UNITS,
                    inherited_exp_calls_are_base_horner_calls=True,
                    sqrt_calls=0, isqrt_calls=0, float_calls=0)


def _intersect_proposal(engine, bracket, proposal):
    g = engine.grid
    lo, hi = proposal
    _require(lo <= hi, "ordered proven root proposal")
    low, high = g.point(lo), g.point(hi)
    result = g.box(max(bracket.lo, low.lo), min(bracket.hi, high.hi))
    _require(bracket.lo <= result.lo <= result.hi <= bracket.hi,
             "nested outward root intersection")
    return result


def _negative_inverse_impl(rhs_low, rhs_high, target, output_bits, journal):
    _require(type(output_bits) is int and
             OUTPUT_BITS_MIN <= output_bits <= OUTPUT_BITS_MAX,
             "output bits outside [16,128]")
    _external_fraction(rhs_low)
    _external_fraction(rhs_high)
    _require(-RHS_ABS_LIMIT <= rhs_low <= rhs_high <= 0,
             "ordered RHS interval inside [-2**20,0]")
    engine = NegativeHEngine(target, output_bits + WORKING_EXTRA_BITS)
    journal["engine"] = engine
    g, profile = engine.grid, engine.profile
    tolerance = Fraction(1, 1 << output_bits)
    _require(rhs_high-rhs_low <= profile.slope_low*tolerance/4,
             "RHS interval too wide for requested output")
    initial = (rhs_low/profile.slope_low, rhs_high/profile.a)
    low, high = g.point(initial[0]), g.point(initial[1])
    bracket = g.box(max(-RHS_ABS_LIMIT*g.scale, low.lo), min(0, high.hi))
    journal["initial_analytic_bracket"] = initial
    journal["initial_dyadic_bracket"] = g.endpoints(bracket)
    journal["tolerance"] = tolerance
    journal["tail"] = None
    journal["steps"] = []
    maximum_iterations = 2 + (output_bits + 31)//8
    journal["maximum_midpoint_H_calls"] = maximum_iterations

    def completed(method):
        lo, hi = g.endpoints(bracket)
        _require(lo <= hi and hi-lo <= tolerance, "final outward width")
        return dict(status="ENCLOSED", target=target, rhs=(rhs_low, rhs_high),
                    bracket=(lo, hi), width=hi-lo, tolerance=tolerance,
                    method=method, midpoint_H_calls=len(journal["steps"]),
                    maximum_midpoint_H_calls=maximum_iterations,
                    global_negative_inverse_domain=(-RHS_ABS_LIMIT, 0),
                    independent_random_risk_qualification=False,
                    original_costs_or_H_coefficients_changed=False,
                    work=engine.metadata())

    if g.width(bracket) <= tolerance:
        return completed("INITIAL_ANALYTIC_BRACKET")
    journal["tail"] = dict(status="STARTED")
    proposal, certificate = engine.analytic_tail(rhs_low, rhs_high)
    journal["tail"].update(certificate)
    bracket = _intersect_proposal(engine, bracket, proposal)
    journal["tail"].update(status="COMPLETE", intersected_bracket=g.endpoints(bracket))
    journal["log2_certificate"] = engine.log2_certificate
    if g.width(bracket) <= tolerance:
        return completed("ANALYTIC_NEGATIVE_TAIL")
    for iteration in range(maximum_iterations):
        before = g.endpoints(bracket)
        middle = Fraction(bracket.lo + bracket.hi, 2*g.scale)
        row = dict(iteration=iteration, status="STARTED", before=before,
                   middle=middle, h_interval=None, after=None)
        journal["steps"].append(row)
        h_box = engine.h(middle)
        h_lo, h_hi = g.endpoints(h_box)
        row["h_interval"] = (h_lo, h_hi)
        residual_low, residual_high = rhs_low-h_hi, rhs_high-h_lo
        proposed_low = middle + residual_low/(
            profile.slope_low if residual_low < 0 else profile.a)
        proposed_high = middle + residual_high/(
            profile.a if residual_high < 0 else profile.slope_low)
        row["residuals"] = (residual_low, residual_high)
        row["unrounded_proposal"] = (proposed_low, proposed_high)
        bracket = _intersect_proposal(engine, bracket, (proposed_low, proposed_high))
        row.update(status="COMPLETE", after=g.endpoints(bracket))
        if g.width(bracket) <= tolerance:
            return completed("TAIL_THEN_NEGATIVE_SLOPE_REFINEMENT")
    raise IntervalFailure("proved finite negative inverse iteration budget exhausted")


def inverse_negative_interval(rhs_low, rhs_high, target, output_bits=80, journal=None):
    """Rigorous inverse interval with a caller-owned arithmetic failure prefix.

    The target is mandatory. Negative costs are not rescaled. Positive RHS,
    overlarge external words and excessive requested widths are rejected.
    """
    if journal is None:
        journal = {}
    _require(type(journal) is dict and not journal, "fresh caller-owned inverse journal")
    journal.update(status="STARTED", target=target, output_bits=output_bits,
                   rhs=(rhs_low, rhs_high), steps=[], first_error=None,
                   sqrt_calls=0, isqrt_calls=0, model_calls=0)
    primary = None
    try:
        result = _negative_inverse_impl(rhs_low, rhs_high, target, output_bits, journal)
        journal.update(status="ENCLOSED", result=result)
        return result
    except BaseException as error:
        primary = error
        try:
            journal.update(status="FAILED", first_error=dict(
                type=type(error).__name__, message=str(error)))
        except BaseException as retention_error:
            try:
                error.add_note("inverse-journal retention also failed: " +
                               type(retention_error).__name__)
            except BaseException:
                pass
        raise
    finally:
        engine = journal.pop("engine", None)
        if engine is not None:
            try:
                journal["work"] = engine.metadata()
                journal["log2_certificate"] = engine.log2_certificate
            except BaseException as retention_error:
                try:
                    journal["status"] = "FAILED"
                    journal["final_retention_error"] = dict(
                        type=type(retention_error).__name__,
                        message=str(retention_error))
                    if primary is None:
                        journal["first_error"] = journal["final_retention_error"]
                except BaseException:
                    pass
                if primary is None:
                    raise
