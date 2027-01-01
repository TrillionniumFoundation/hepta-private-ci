"""SOURCE_ONLY: bounded real logcosh-H bridge over an explicit root domain.

Reuses pinned directed exp/log1p primitives without calling their public H
or inverse. No floating arithmetic, sqrt, isqrt, model, provider, or I/O.
The original coefficient-real lift and parameter-real lift stay distinct.
"""
from dataclasses import dataclass
from fractions import Fraction

from dyadic_interval import IntervalFailure
from strict_h import HProfile, PROFILE_TARGET, SOURCE_TARGET
from strict_negative_h import NegativeHEngine

DECLARED_TARGET = "DECLARED_RATIONAL_A_B"
COEFFICIENT_BITS = 256
EXTERNAL_BITS = 512
INTERNAL_BITS = 4096
DOMAIN_LIMIT = 1 << 20
COEFFICIENT_LIMIT = 1 << 16
WORKING_MIN = 48
WORKING_MAX = 160
GRID_OPERATION_LIMIT = 1000000


def _need(condition, message):
    if not condition:
        raise IntervalFailure(message)


def _fraction(value, bits, message):
    _need(type(value) is Fraction, "explicit Fraction required")
    _need(max(abs(value.numerator).bit_length(),
              value.denominator.bit_length()) <= bits, message)
    return value


def _internal(value):
    return _fraction(value, INTERNAL_BITS, "internal rational bit budget")


@dataclass(frozen=True)
class HSpec:
    target: str
    a: Fraction
    b: Fraction
    domain_low: Fraction
    domain_high: Fraction


def original_spec(target, domain_low, domain_high):
    """Explicit original target; no default and no machine inverse claim."""
    profile = HProfile.fixed(target)
    return HSpec(target, profile.a, profile.b, domain_low, domain_high)


def _admit(spec):
    _need(type(spec) is HSpec, "exact HSpec required")
    _need(type(spec.target) is str and spec.target in
          (SOURCE_TARGET, PROFILE_TARGET, DECLARED_TARGET), "explicit H target required")
    for value in (spec.a, spec.b):
        _fraction(value, COEFFICIENT_BITS, "coefficient exceeds 256 bits")
    _need(abs(spec.a) <= COEFFICIENT_LIMIT and abs(spec.b) <= COEFFICIENT_LIMIT,
          "coefficient magnitude outside fixed cap")
    _need(spec.a > abs(spec.b), "strict global slope a>|b| required")
    if spec.target != DECLARED_TARGET:
        expected = HProfile.fixed(spec.target)
        _need((spec.a, spec.b) == (expected.a, expected.b),
              "original target coefficient mismatch")
    for value in (spec.domain_low, spec.domain_high):
        _fraction(value, EXTERNAL_BITS, "domain endpoint exceeds 512 bits")
    _need(-DOMAIN_LIMIT <= spec.domain_low < spec.domain_high <= DOMAIN_LIMIT,
          "ordered root domain inside [-2**20,2**20] required")
    return spec.a - abs(spec.b), spec.a + abs(spec.b)


def _spec_record(spec):
    if type(spec) is not HSpec:
        return {"type": type(spec).__name__}
    return dict(target=spec.target, a=spec.a, b=spec.b,
                domain=(spec.domain_low, spec.domain_high))


def _work_bound(bits, point_calls, steps):
    degree = bits + (bits & 1)
    terms = (bits + 9) // 2
    per_point = 26 * degree + 30 * terms + 256
    return dict(exp_degree=degree, log_terms=terms,
                log2_first_call_bound=5 * bits + 16,
                per_point_grid_bound=per_point,
                maximum_point_calls=point_calls, maximum_steps=steps,
                grid_bound=5 * bits + 16 + point_calls * per_point + 64 + 32 * steps)


def _inverse_plan(spec, m, output_bits, journal):
    tolerance = Fraction(1, 1 << output_bits)
    width_constant = 4 + 8192 * abs(spec.b)
    noise_constant = _internal(width_constant / m + 2)
    width = spec.domain_high - spec.domain_low
    domain_exponent = 0
    while (1 << domain_exponent) < max(Fraction(1), width):
        domain_exponent += 1
    iterations = output_bits + domain_exponent + 1
    plan = dict(tolerance=tolerance, point_width_constant=width_constant,
                inverse_noise_constant=noise_constant,
                maximum_steps=iterations, precision_attempts=0,
                last_working_bits=None, work_bound=None)
    journal["plan"] = plan
    for bits in range(WORKING_MIN, WORKING_MAX + 1):
        plan["precision_attempts"] += 1
        plan["last_working_bits"] = bits
        if noise_constant / (1 << bits) <= tolerance / 4:
            plan["working_bits"] = bits
            plan["rounding_noise_bound"] = noise_constant / (1 << bits)
            bound = _work_bound(bits, iterations + 2, iterations)
            plan["work_bound"] = bound
            _need(bound["grid_bound"] <= GRID_OPERATION_LIMIT,
                  "proved grid operation plan exceeds fixed budget")
            return bits, iterations, tolerance, width_constant
    raise IntervalFailure("inverse precision plan exceeds 160 bits")


class _PointEngine:
    def __init__(self, spec, bits, journal):
        self.spec = spec
        self.journal = journal
        # This fixed profile initializes the unchanged primitive provider only.
        # The evaluated H target is always self.spec, never this carrier profile.
        self.primitive = NegativeHEngine(SOURCE_TARGET, bits)
        self.grid = self.primitive.grid
        self.m = spec.a - abs(spec.b)
        self.M = spec.a + abs(spec.b)
        self.width_constant = 4 + 8192 * abs(spec.b)

    def point(self, x, role):
        _internal(x)
        _need(self.spec.domain_low <= x <= self.spec.domain_high,
              "H point outside declared root domain")
        row = dict(index=len(self.journal["points"]), role=role, x=x,
                   status="STARTED", value=None, first_error=None)
        self.journal["points"].append(row)
        self.journal["h_calls_entered"] += 1
        g, p = self.grid, self.primitive
        try:
            if x == 0:
                value = g.box(0, 0)
            else:
                log_two = p.log_two()
                row["log_two_interval"] = g.endpoints(log_two)
                exponential = p.exp_negative_extended(2 * abs(x))
                exp_low, exp_high = g.endpoints(exponential)
                row["exp_negative_interval"] = (exp_low, exp_high)
                lower = p._log_one_plus(exp_low)
                row["log1p_lower_endpoint_interval"] = g.endpoints(lower)
                upper = p._log_one_plus(exp_high)
                row["log1p_upper_endpoint_interval"] = g.endpoints(upper)
                logarithm = g.box(lower.lo, upper.hi)
                log_cosh = g.clip(
                    g.sub(g.add(g.point(abs(x)), logarithm), log_two),
                    Fraction(0), abs(x))
                row["log_cosh_interval"] = g.endpoints(log_cosh)
                value = g.add(g.point(self.spec.a * x),
                              g.scale_by(log_cosh, self.spec.b))
                value = g.clip(value, min(self.m * x, self.M * x),
                               max(self.m * x, self.M * x))
            low, high = g.endpoints(value)
            width = high - low
            _need(width <= self.width_constant / g.scale,
                  "proved logcosh-H point width violated")
            row.update(status="ENCLOSED", value=(low, high), width=width)
            self.journal["h_calls_returned"] += 1
            return low, high
        except BaseException as error:
            try:
                row.update(status="FAILED", first_error=dict(
                    type=type(error).__name__, message=str(error)))
            except BaseException as retention_error:
                try:
                    error.add_note("point prefix also failed: " +
                                   type(retention_error).__name__)
                except BaseException:
                    pass
            raise

    def metadata(self):
        p = self.primitive
        return dict(
            grid=self.grid.metadata(),
            primitive_initialization_target=SOURCE_TARGET,
            evaluated_target=self.spec.target,
            old_public_h_calls=p.h_calls, old_inverse_calls=0,
            base_exp_horner_calls=p.exp_calls, log1p_calls=p.log_calls,
            log2_series_calls=p.log2_series_calls,
            log2_series_terms=p.log2_series_terms,
            extended_exp_requests=p.negative_exp_requests,
            exp_cutoffs=p.negative_exp_cutoffs,
            additional_squarings=p.additional_squarings,
            sqrt_calls=0, isqrt_calls=0, model_calls=0, provider_calls=0)


def _inverse_result(spec, rhs, bracket, m, M, tolerance, method, journal):
    low, high = bracket
    inherited_width = (rhs[1] - rhs[0]) / m
    _need(spec.domain_low <= low <= high <= spec.domain_high,
          "final inverse outside declared root domain")
    _need(high - low <= inherited_width + tolerance,
          "final inverse additive-width budget")
    return dict(
        status="ENCLOSED", target=spec.target, coefficients=(spec.a, spec.b),
        domain=(spec.domain_low, spec.domain_high), rhs=rhs, bracket=bracket,
        width=high - low, rhs_width_over_m=inherited_width,
        additive_tolerance=tolerance, width_goal=inherited_width + tolerance,
        slopes=(m, M), method=method,
        midpoint_calls=len(journal["steps"]), work=None,
        original_machine_inverse_enclosed=False,
        original_F_evaluated=False, original_policy_improvement_claimed=False)


def _inverse_impl(spec, rhs_low, rhs_high, output_bits, m, M, journal):
    _need(type(output_bits) is int and 16 <= output_bits <= 128,
          "output bits outside [16,128]")
    for value in (rhs_low, rhs_high):
        _fraction(value, EXTERNAL_BITS, "RHS endpoint exceeds 512 bits")
    _need(rhs_low <= rhs_high, "ordered RHS interval required")
    rhs = (rhs_low, rhs_high)
    tolerance = Fraction(1, 1 << output_bits)
    if rhs_low == rhs_high == 0:
        _need(spec.domain_low <= 0 <= spec.domain_high,
              "zero root outside declared domain")
        journal["domain_certified"] = True
        return _inverse_result(spec, rhs, (Fraction(0), Fraction(0)), m, M,
                               tolerance, "EXACT_ZERO_ROOT", journal)
    if spec.b == 0:
        bracket = (_internal(rhs_low / spec.a), _internal(rhs_high / spec.a))
        _need(spec.domain_low <= bracket[0] <= bracket[1] <= spec.domain_high,
              "linear roots outside declared domain")
        journal["domain_certified"] = True
        return _inverse_result(spec, rhs, bracket, m, M, tolerance,
                               "EXACT_AFFINE_H", journal)

    bits, iterations, tolerance, _ = _inverse_plan(spec, m, output_bits, journal)
    engine = _PointEngine(spec, bits, journal)
    journal["_engine"] = engine
    lower_h = engine.point(spec.domain_low, "DOMAIN_LOW")
    journal["domain_low_h"] = lower_h
    upper_h = engine.point(spec.domain_high, "DOMAIN_HIGH")
    journal["domain_high_h"] = upper_h
    _need(lower_h[1] <= rhs_low and rhs_high <= upper_h[0],
          "declared root domain not certified")
    journal["domain_certified"] = True
    bracket = (spec.domain_low, spec.domain_high)
    goal = _internal((rhs_high - rhs_low) / m + tolerance)
    journal["width_goal"] = goal
    if bracket[1] - bracket[0] <= goal:
        return _inverse_result(spec, rhs, bracket, m, M, tolerance,
                               "CERTIFIED_INITIAL_DOMAIN", journal)
    for index in range(iterations):
        before = bracket
        middle = _internal((before[0] + before[1]) / 2)
        row = dict(index=index, status="STARTED", before=before, middle=middle,
                   h_point_index=len(journal["points"]), h_interval=None,
                   residuals=None, proposal=None, rounded_proposal=None, after=None)
        journal["steps"].append(row)
        journal["current_step_index"] = index
        h_low, h_high = engine.point(middle, "MIDPOINT")
        row["h_interval"] = (h_low, h_high)
        d_low = _internal(rhs_low - h_high)
        d_high = _internal(rhs_high - h_low)
        row["residuals"] = (d_low, d_high)
        proposal_low = _internal(middle + d_low / (m if d_low < 0 else M))
        proposal_high = _internal(middle + d_high / (M if d_high < 0 else m))
        _need(proposal_low <= proposal_high, "ordered slope proposal required")
        row["proposal"] = (proposal_low, proposal_high)
        g = engine.grid
        low_box = g.point(proposal_low)
        high_box = g.point(proposal_high)
        rounded = (Fraction(low_box.lo, g.scale), Fraction(high_box.hi, g.scale))
        row["rounded_proposal"] = rounded
        low, high = max(before[0], rounded[0]), min(before[1], rounded[1])
        if h_high < rhs_low:
            row["branch"] = "ROOT_RIGHT"
            low = max(low, middle)
        elif h_low > rhs_high:
            row["branch"] = "ROOT_LEFT"
            high = min(high, middle)
        else:
            row["branch"] = "OVERLAP"
        _need(before[0] <= low <= high <= before[1],
              "empty or nonnested inverse intersection")
        bracket = (low, high)
        row.update(status="ENCLOSED", after=bracket, width=high - low)
        journal["steps_completed"] = index + 1
        if high - low <= goal:
            return _inverse_result(spec, rhs, bracket, m, M, tolerance,
                                   "SLOPE_AND_BISECTION", journal)
    raise IntervalFailure("proved inverse iteration budget exhausted")


def _point_impl(spec, x, working_bits, journal):
    _fraction(x, EXTERNAL_BITS, "point input exceeds 512 bits")
    _need(type(working_bits) is int and WORKING_MIN <= working_bits <= WORKING_MAX,
          "point working bits outside [48,160]")
    _need(spec.domain_low <= x <= spec.domain_high,
          "H point outside declared root domain")
    bound = _work_bound(working_bits, 1, 0)
    journal["plan"] = dict(working_bits=working_bits, work_bound=bound)
    _need(bound["grid_bound"] <= GRID_OPERATION_LIMIT,
          "proved grid operation plan exceeds fixed budget")
    engine = _PointEngine(spec, working_bits, journal)
    journal["_engine"] = engine
    interval = engine.point(x, "EXTERNAL_POINT")
    return dict(status="ENCLOSED", target=spec.target, coefficients=(spec.a, spec.b),
                domain=(spec.domain_low, spec.domain_high), x=x, interval=interval,
                width=interval[1] - interval[0],
                point_width_bound=engine.width_constant / engine.grid.scale,
                work=None, original_machine_evaluation_enclosed=False)


def _run(mode, spec, arguments, precision, journal):
    _need(type(journal) is dict and not journal, "fresh caller-owned H journal required")
    journal.update(schema="hepta.r381.general-real-H.v1", status="STARTED",
                   mode=mode, declared_spec=_spec_record(spec), arguments=arguments,
                   precision=precision, calls_entered=1, calls_returned=0,
                   parameters_admitted=False, domain_certified=False,
                   points=[], steps=[], steps_completed=0, current_step_index=None,
                   h_calls_entered=0, h_calls_returned=0, first_error=None,
                   final_retention_error=None, result=None, work=None)
    primary = None
    try:
        m, M = _admit(spec)
        journal.update(parameters_admitted=True, slopes=(m, M))
        if mode == "INVERSE":
            result = _inverse_impl(spec, arguments[0], arguments[1], precision,
                                   m, M, journal)
        else:
            result = _point_impl(spec, arguments[0], precision, journal)
        journal.update(status="ENCLOSED", result=result)
    except BaseException as error:
        primary = error
        try:
            journal.update(status="FAILED", first_error=dict(
                type=type(error).__name__, message=str(error)))
        except BaseException as retention_error:
            try:
                error.add_note("H journal also failed: " + type(retention_error).__name__)
            except BaseException:
                pass
        raise
    finally:
        engine = journal.pop("_engine", None)
        try:
            work = (engine.metadata() if engine is not None else dict(
                grid=None, old_public_h_calls=0, old_inverse_calls=0,
                sqrt_calls=0, isqrt_calls=0, model_calls=0, provider_calls=0))
            journal["work"] = work
            if engine is not None:
                journal["log2_certificate"] = engine.primitive.log2_certificate
                _need(work["old_public_h_calls"] == 0,
                      "old public H unexpectedly called")
                _need(work["grid"]["operations"] <=
                      journal["plan"]["work_bound"]["grid_bound"],
                      "proved point-operation accounting violated")
            if journal["result"] is not None:
                journal["result"]["work"] = work
        except BaseException as retention_error:
            try:
                record = dict(type=type(retention_error).__name__,
                              message=str(retention_error))
                journal.update(status="FAILED", final_retention_error=record)
                if primary is None:
                    journal["first_error"] = record
            except BaseException:
                pass
            if primary is None:
                raise
    journal["calls_returned"] = 1
    return result


def enclose_h(spec, x, working_bits, journal):
    """Strict real H point enclosure; a machine logcosh value is not an input."""
    return _run("POINT", spec, (x,), working_bits, journal)


def inverse_enclosure(spec, rhs_low, rhs_high, output_bits, journal):
    """Enclose every inverse image of RHS; width <= RHS width/m + 2**-q.

    A failed domain gate means not certified, not necessarily out of domain.
    No process-kill or filesystem durability guarantee is made by this module.
    """
    return _run("INVERSE", spec, (rhs_low, rhs_high), output_bits, journal)
