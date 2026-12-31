"""Unexecuted source draft: exact projection of four positive rational masses.

The first three entries are editable-token masses; entry 3 is the entire
unedited outside mass.  `outside_max_fraction` is the maximum outside token's
mass divided by that outside total.  It is not another normalized token.

Only the supplied rational problem is exact.  A caller deriving its inputs
from binary64 exp/fsum must retain that approximation boundary.  This module
does not read files, run a model, call exp/log, or construct a weight matrix.
"""
from fractions import Fraction
from math import isfinite
from time import perf_counter, process_time

BIT_CAP = 8192
WORK_CAP = 4096
SCHEMA = "pft.positive-four-mass-kl-projection.v1"


class ProjectionError(ValueError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _read_clock(clock, trace, label):
    try:
        value = clock()
        if type(value) is not float or not isfinite(value):
            raise ValueError("NONFINITE_OR_NONFLOAT_CLOCK")
        return value
    except Exception as error:
        trace["timing_errors"].append({"point": label, "type": type(error).__name__})
        return None


def _finish_clock(clock, trace, start, key):
    end = _read_clock(clock, trace, key + "_end")
    if start is None or end is None:
        trace[key] = None
        return
    try:
        value = end - start
        if not isfinite(value) or value < 0:
            raise ValueError("INVALID_CLOCK_INTERVAL")
        trace[key] = value
    except Exception as error:
        trace["timing_errors"].append({"point": key + "_difference", "type": type(error).__name__})
        trace[key] = None


class _Work:
    """Trusted implementation state, not a sandbox against malicious Python."""
    def __init__(self, trace):
        self.trace = trace

    def step(self, name):
        counts = self.trace["counts"]
        counts[name + "_attempted"] = counts.get(name + "_attempted", 0) + 1
        if self.trace["admitted_work"] >= WORK_CAP:
            raise ProjectionError("WORK_CAP")
        self.trace["admitted_work"] += 1

    def done(self, name):
        counts = self.trace["counts"]
        counts[name + "_completed"] = counts.get(name + "_completed", 0) + 1

    def scalar(self, value):
        self.step("scalar_check")
        if type(value) is not Fraction:
            raise ProjectionError("EXACT_FRACTION_REQUIRED")
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        self.trace["max_observed_fraction_bits"] = max(
            self.trace["max_observed_fraction_bits"], bits)
        if bits > BIT_CAP:
            raise ProjectionError("FRACTION_BITS")
        self.done("scalar_check")
        return value

    def add(self, x, y):
        self.step("add")
        value = self.scalar(x + y)
        self.done("add")
        return value

    def sub(self, x, y):
        self.step("sub")
        value = self.scalar(x - y)
        self.done("sub")
        return value

    def mul(self, x, y):
        self.step("mul")
        value = self.scalar(x * y)
        self.done("mul")
        return value

    def div(self, x, y):
        self.step("div")
        if y == 0:
            raise ProjectionError("DIVISION_BY_ZERO")
        value = self.scalar(x / y)
        self.done("div")
        return value

    def le(self, x, y):
        self.step("comparison")
        value = x <= y
        self.done("comparison")
        return value

    def eq(self, x, y):
        self.step("equality")
        value = x == y
        self.done("equality")
        return value

    def require(self, condition, code):
        self.step("condition")
        if not condition:
            raise ProjectionError(code)
        self.done("condition")


def project_compressed(p, target, alpha, outside_max_fraction, *, trace=None):
    """Return the unique KL(p||q) minimizer of q_y >= a_c*q_c.

    p: exactly four strictly positive Fractions summing to one.
    target: int 0, 1, or 2, never outside index 3.
    alpha: exact Fraction > 1; coefficients for the other two editable tokens.
    outside_max_fraction: Fraction in (0,1]; outside coefficient is its product
        with alpha.  A provenance adapter must bind this ratio to the same p.
    trace: optional initially empty caller-owned dict.  Normal exceptions keep
        partial counters.  A preexisting trace is rejected without overwriting.

    Output Fractions are typed values; use a separate canonical record encoder
    before JSON.  The trace contains only JSON-safe scalar/dictionary values.
    """
    if trace is None:
        trace = {}
    if type(trace) is not dict:
        raise ProjectionError("CALLER_TRACE_DICT_REQUIRED")
    if trace:
        raise ProjectionError("EMPTY_CALLER_TRACE_REQUIRED")
    trace.update(schema=SCHEMA, attempted=1, completed=0, status="entered",
                 bit_cap=BIT_CAP, work_cap=WORK_CAP, admitted_work=0,
                 max_observed_fraction_bits=0, counts={}, prefix_candidates=0,
                 wall_seconds=None, cpu_seconds=None, timing_errors=[])
    wall0 = cpu0 = None
    try:
        wall0 = _read_clock(perf_counter, trace, "wall_seconds_start")
        cpu0 = _read_clock(process_time, trace, "cpu_seconds_start")
        w = _Work(trace)
        zero, one = Fraction(0), Fraction(1)
        w.require(type(p) in (tuple, list) and len(p) == 4, "FOUR_MASSES_REQUIRED")
        w.require(type(target) is int and 0 <= target < 3, "EDITABLE_TARGET_REQUIRED")
        masses = tuple(w.scalar(v) for v in p)
        aa = w.scalar(alpha)
        rr = w.scalar(outside_max_fraction)
        for value in masses:
            w.require(not w.le(value, zero), "STRICTLY_POSITIVE_MASSES_REQUIRED")
        total = zero
        for value in masses:
            total = w.add(total, value)
        w.require(w.eq(total, one), "NORMALIZATION")
        w.require(not w.le(aa, one), "ALPHA_GT_ONE_REQUIRED")
        w.require(not w.le(rr, zero) and w.le(rr, one), "OUTSIDE_MAX_FRACTION")
        competitors = tuple(j for j in range(4) if j != target)
        coefficient = {j: aa for j in competitors}
        coefficient[3] = w.mul(aa, rr)
        threshold = {j: w.mul(coefficient[j], masses[j]) for j in competitors}

        # Stable insertion order: decreasing exact threshold, index ascending
        # for ties.  Every comparison is charged; no floating sort key.
        ordered = []
        for j in competitors:
            at = len(ordered)
            while at and not w.le(threshold[j], threshold[ordered[at - 1]]):
                at -= 1
            ordered.insert(at, j)

        numerator, denominator = masses[target], one
        selected = None
        t = None
        for r in range(4):
            trace["prefix_candidates"] += 1
            candidate = w.div(numerator, denominator)
            valid = True
            for position, j in enumerate(ordered):
                side = (w.le(candidate, threshold[j]) if position < r
                        else w.le(threshold[j], candidate))
                valid = valid and side
            if valid:
                selected, t = r, candidate
                break
            if r < 3:
                j = ordered[r]
                numerator = w.add(numerator, masses[j])
                denominator = w.add(denominator, w.div(one, coefficient[j]))
        w.require(selected is not None and t is not None, "NO_VALID_ACTIVE_PREFIX")

        q = list(masses)
        q[target] = t
        multiplier = {}
        active, ties = [], []
        for j in competitors:
            cap = w.div(t, coefficient[j])
            q[j] = masses[j] if w.le(masses[j], cap) else cap
            raw_mu = w.sub(w.div(masses[j], t), w.div(one, coefficient[j]))
            multiplier[j] = zero if w.le(raw_mu, zero) else raw_mu
            if w.eq(threshold[j], t):
                ties.append(j)
            elif not w.le(threshold[j], t):
                active.append(j)

        # These are checked conclusions, never assumptions supplied by caller.
        total_q, total_mu = zero, zero
        for value in q:
            w.require(not w.le(value, zero), "NONPOSITIVE_PROJECTED_MASS")
            total_q = w.add(total_q, value)
        w.require(w.eq(total_q, one), "PROJECTED_NORMALIZATION")
        for j in competitors:
            gap = w.sub(w.mul(coefficient[j], q[j]), t)
            w.require(w.le(gap, zero), "MARGIN_CONSTRAINT")
            w.require(w.le(zero, multiplier[j]), "NEGATIVE_MULTIPLIER")
            w.require(w.eq(w.mul(multiplier[j], gap), zero), "COMPLEMENTARITY")
            stationarity = w.sub(
                w.add(one, w.mul(coefficient[j], multiplier[j])),
                w.div(masses[j], q[j]))
            w.require(w.eq(stationarity, zero), "COMPETITOR_STATIONARITY")
            total_mu = w.add(total_mu, multiplier[j])
        target_stationarity = w.sub(w.sub(one, w.div(masses[target], t)), total_mu)
        w.require(w.eq(target_stationarity, zero), "TARGET_STATIONARITY")
        exp_delta = tuple(w.div(w.mul(q[j], masses[3]),
                                w.mul(masses[j], q[3])) for j in range(3))
        for value in exp_delta:
            w.require(not w.le(value, zero), "NONPOSITIVE_LOG_ARGUMENT")
        result = {"schema": SCHEMA, "q": tuple(q), "target": target,
                  "t": t, "active": tuple(active), "ties": tuple(ties),
                  "ordered_competitors": tuple(ordered), "selected_prefix_size": selected,
                  "coefficients": tuple((j, coefficient[j]) for j in competitors),
                  "normalization_multiplier": one,
                  "margin_multipliers": tuple((j, multiplier[j]) for j in competitors),
                  "exp_delta": exp_delta,
                  "scope": "exact supplied rational four-mass problem only"}
        trace["completed"] = 1
        trace["status"] = "completed"
        return result
    except Exception as error:
        trace["status"] = "failed"
        trace["error_type"] = type(error).__name__
        trace["error_code"] = error.code if isinstance(error, ProjectionError) else "PYTHON_EXCEPTION"
        raise
    finally:
        _finish_clock(perf_counter, trace, wall0, "wall_seconds")
        _finish_clock(process_time, trace, cpu0, "cpu_seconds")
