"""Exact bounded paired-report score; this is a leaf, not an NDU solver."""
from dataclasses import dataclass, field
from fractions import Fraction
from math import gcd
from categorical256_ndu_interval_v1 import interval_fixed as fixed

VERSION = "JOINT_BOUNDED_SCORE_V1"
INPUT_BITS = COMMON_BITS = 128
ARITHMETIC_BITS = 4096
ZERO, ONE, HALF = Fraction(0), Fraction(1), Fraction(1, 2)


@dataclass(frozen=True)
class Scope:
    version: str
    task_id: str
    law_id: str
    objective_id: str
    fee_catalog_id: str
    point_id: str
    scenario_id: str
    report_version: str
    epoch: int
    model_ids: tuple
    modality_ids: tuple
    context_ids: tuple
    label_axes: tuple


@dataclass(frozen=True)
class Input:
    scope: Scope
    predictions: tuple
    outcomes: tuple
    weights: tuple
    gamma: Fraction
    eta: tuple
    paid_mask: int


@dataclass(frozen=True)
class Result:
    source: Input
    common_denominator: int
    utility_total: Fraction
    joint_a: tuple
    joint_gram: tuple
    marginal_a: tuple
    marginal_gram: tuple
    a: tuple
    gram: tuple
    value: Fraction
    gradient: tuple
    a_intervals: tuple
    gram_intervals: tuple
    value_interval: fixed.Interval
    gradient_intervals: tuple
    execution_permission: str = "DENY_ALL"
    physical_cost: object = None
    calibration_coverage: object = None


@dataclass
class Progress:
    entered: bool = False
    returned: bool = False
    source: object = None
    expected_scope: object = None
    location: tuple = ()
    last_completed_location: tuple = ()
    attempted_steps: int = 0
    completed_steps: int = 0
    checks_attempted: int = 0
    checks_completed: int = 0
    common_denominator: int = 1
    denominator_candidate: int = 1
    fraction_inputs: int = 0
    maximum_temporary_bound: int = 0
    last_operands: tuple = ()
    last_value: object = None
    partial: dict = field(default_factory=dict)
    enclosures: list = field(default_factory=list)
    rational_attempts: int = 0
    rational_returns: int = 0
    provisional: object = None
    primary: object = None
    primary_traceback: object = None


def _need(condition, code):
    if not condition:
        raise ValueError(code)


def _fresh(p):
    if type(p) is not Progress:
        return False
    defaults = Progress().__dict__
    return (p.__dict__.keys() == defaults.keys()
        and all(type(p.__dict__[k]) is type(v) and p.__dict__[k] == v
                for k, v in defaults.items()))


def _label(value):
    return (type(value) is str and 1 <= len(value) <= 64
        and value.isascii() and all(33 <= ord(c) <= 126 for c in value))


class _Run:
    def __init__(self, work, progress):
        self.work, self.p = work, progress

    def check(self):
        self.p.checks_attempted += 1
        self.work.check()
        self.p.checks_completed += 1

    def step(self, kind, location, function, units=1):
        p = self.p
        p.location = (kind,) + location
        p.attempted_steps += 1
        self.check()
        self.work.take("joint_score." + kind, units)
        result = function()
        p.last_value = result
        p.last_completed_location = p.location
        p.completed_steps += 1
        self.check()
        return result

    def fraction(self, value, location):
        def admit():
            if type(value) is not Fraction:
                raise TypeError("FRACTION_TYPE")
            n, d = value.numerator, value.denominator
            _need(type(n) is int and type(d) is int, "FRACTION_INTEGER")
            _need(n.bit_length() <= INPUT_BITS and d.bit_length() <= INPUT_BITS,
                  "INPUT_BITS")
            _need(0 <= n <= d and d > 0, "UNIT_FRACTION")
            _need(gcd(n, d) == 1, "FRACTION_CANONICAL")
            old = self.p.common_denominator
            candidate = (old // gcd(old, d)) * d
            self.p.denominator_candidate = candidate
            _need(candidate.bit_length() <= COMMON_BITS, "COMMON_DENOMINATOR_BITS")
            self.p.common_denominator = candidate
            self.p.fraction_inputs += 1
            return value
        return self.step("input_fraction", location, admit)

    def op(self, kind, x, y, location):
        def compute():
            self.p.last_operands = (x, y)
            a, b = x.numerator.bit_length(), x.denominator.bit_length()
            c, d = y.numerator.bit_length(), y.denominator.bit_length()
            bound = (max(a + c, b + d) if kind == "mul"
                     else max(a + d, c + b) + 1)
            bound = max(bound, b + d)
            self.p.maximum_temporary_bound = max(self.p.maximum_temporary_bound, bound)
            _need(bound <= ARITHMETIC_BITS, "ARITHMETIC_BITS")
            result = x * y if kind == "mul" else x + y if kind == "add" else x - y
            _need(max(result.numerator.bit_length(), result.denominator.bit_length())
                  <= ARITHMETIC_BITS, "ARITHMETIC_RESULT_BITS")
            return result
        return self.step(kind, location, compute)

    def interval(self, value, location):
        def convert():
            self.p.rational_attempts += 1
            out = fixed.rational(value.numerator, value.denominator)
            self.p.rational_returns += 1
            self.p.enclosures.append((location, out))
            _need(type(out) is fixed.Interval and out.hi - out.lo <= 1,
                  "P256_INTERVAL")
            scaled = value.numerator * fixed.SCALE
            _need(out.lo * value.denominator <= scaled <= out.hi * value.denominator,
                  "P256_CONTAINMENT")
            return out
        return self.step("p256", location, convert, 10)

    def scope(self, scope, role):
        self.step("scope", (role,), lambda: _need(type(scope) is Scope, "SCOPE_TYPE"))
        self.step("version", (role,), lambda: _need(type(scope.version) is str
            and scope.version == VERSION, "SCORE_VERSION"))
        for name in ("task_id", "law_id", "objective_id", "fee_catalog_id",
                     "point_id", "scenario_id", "report_version"):
            self.step("identity", (role, name),
                      lambda: _need(_label(getattr(scope, name)), "SCOPE_LABEL"))
        self.step("epoch", (role,), lambda: _need(type(scope.epoch) is int
            and 0 <= scope.epoch < 1 << 64, "EPOCH"))
        for name in ("model_ids", "modality_ids"):
            values = getattr(scope, name)
            self.step("axis", (role, name), lambda: _need(type(values) is tuple
                and 1 <= len(values) <= 4, "BUNDLE_MODALITY_AXIS"))
            for i, value in enumerate(values):
                self.step("name", (role, name, i),
                          lambda: _need(_label(value), "AXIS_LABEL"))
            self.step("unique", (role, name),
                      lambda: _need(len(set(values)) == len(values), "DUPLICATE_ID"))
        d = len(scope.modality_ids)
        self.step("paired_axes", (role,), lambda: _need(
            type(scope.context_ids) is tuple and len(scope.context_ids) == d
            and type(scope.label_axes) is tuple and len(scope.label_axes) == d,
            "PAIRED_AXES"))
        for m, (context, labels) in enumerate(zip(scope.context_ids, scope.label_axes)):
            self.step("context", (role, m), lambda: _need(_label(context), "CONTEXT_ID"))
            self.step("labels", (role, m), lambda: _need(type(labels) is tuple
                and 1 <= len(labels) <= 256, "LABEL_AXIS"))
            for i, label in enumerate(labels):
                self.step("name", (role, m, i),
                          lambda: _need(_label(label), "AXIS_LABEL"))
            self.step("unique", (role, m),
                      lambda: _need(len(set(labels)) == len(labels), "DUPLICATE_LABEL"))


def _evaluate(value, expected_scope, r):
    p = r.p
    r.step("input", (), lambda: _need(type(value) is Input, "INPUT_TYPE"))
    r.step("grid", (), lambda: _need(fixed.BITS == 256
        and fixed.SCALE == 1 << 256, "P256_PROFILE"))
    r.scope(expected_scope, "expected")
    r.scope(value.scope, "declared")
    r.step("binding", (), lambda: _need(value.scope == expected_scope, "SCOPE_MISMATCH"))
    k, d = len(value.scope.model_ids), len(value.scope.modality_ids)
    r.step("shape", (), lambda: _need(type(value.predictions) is tuple
        and len(value.predictions) == d and type(value.outcomes) is tuple
        and len(value.outcomes) == d and type(value.weights) is tuple
        and len(value.weights) == k and type(value.eta) is tuple
        and len(value.eta) == d and type(value.paid_mask) is int
        and 0 < value.paid_mask < 1 << k, "INPUT_SHAPE"))
    total = ZERO
    for i, weight in enumerate(value.weights):
        r.fraction(weight, ("weight", i))
        r.step("paid_face", (i,), lambda: _need(
            bool(value.paid_mask & (1 << i)) or weight == 0, "UNPAID_WEIGHT"))
        total = r.op("add", total, weight, ("weight_sum", i))
    r.step("weights_normalized", (), lambda: _need(total == 1, "WEIGHT_SUM"))
    utility = r.fraction(value.gamma, ("gamma",))
    for m, eta in enumerate(value.eta):
        r.fraction(eta, ("eta", m))
        utility = r.op("add", utility, eta, ("utility_sum", m))
    r.step("utility_total", (), lambda: _need(utility <= 1, "UTILITY_TOTAL"))
    p.partial["utility_total"] = utility
    p.partial["row_sums"] = []
    for m, (table, labels, outcome) in enumerate(zip(
            value.predictions, value.scope.label_axes, value.outcomes)):
        r.step("modality_table", (m,), lambda: _need(type(table) is tuple
            and len(table) == k and type(outcome) is int and 0 <= outcome < len(labels),
            "PAIRED_TABLE"))
        for i, row in enumerate(table):
            r.step("row", (m, i), lambda: _need(type(row) is tuple
                and len(row) == len(labels), "COMPLETE_ROW"))
            total = ZERO
            for j, probability in enumerate(row):
                r.fraction(probability, ("probability", m, i, j))
                total = r.op("add", total, probability, ("row_sum", m, i, j))
            p.partial["row_sums"].append((m, i, total))
            r.step("row_normalized", (m, i), lambda: _need(total == 1, "ROW_SUM"))
    def allocate():
        p.partial.update(marginal_a=[], marginal_gram=[],
            joint_a=[ONE] * k, joint_gram=[[ONE] * k for _ in range(k)],
            a=[None] * k, gram=[[None] * k for _ in range(k)],
            gw=[ZERO] * k, gradient=[None] * k)
    r.step("allocate", (), allocate)
    z = p.partial
    for m, (table, outcome) in enumerate(zip(value.predictions, value.outcomes)):
        r.step("marginal_a", (m,), lambda: z["marginal_a"].append(
            tuple(row[outcome] for row in table)))
        z["marginal_gram"].append([[None] * k for _ in range(k)])
        for i in range(k):
            z["joint_a"][i] = r.op("mul", z["joint_a"][i],
                z["marginal_a"][m][i], ("joint_a", m, i))
            for j in range(k):
                dot = ZERO
                for l, (x, y) in enumerate(zip(table[i], table[j])):
                    term = r.op("mul", x, y, ("gram_term", m, i, j, l))
                    dot = r.op("add", dot, term, ("gram_sum", m, i, j, l))
                z["marginal_gram"][m][i][j] = dot
                z["joint_gram"][i][j] = r.op("mul",
                    z["joint_gram"][i][j], dot, ("joint_gram", m, i, j))
    for i in range(k):
        a = r.op("mul", value.gamma, z["joint_a"][i], ("a", i))
        for m in range(d):
            a = r.op("add", a, r.op("mul", value.eta[m],
                z["marginal_a"][m][i], ("a_term", i, m)), ("a_sum", i, m))
        z["a"][i] = a
        for j in range(k):
            g = r.op("mul", value.gamma, z["joint_gram"][i][j], ("G", i, j))
            for m in range(d):
                g = r.op("add", g, r.op("mul", value.eta[m],
                    z["marginal_gram"][m][i][j], ("G_term", i, j, m)),
                    ("G_sum", i, j, m))
            z["gram"][i][j] = g
    linear = quadratic = ZERO
    for i in range(k):
        for j in range(k):
            z["gw"][i] = r.op("add", z["gw"][i], r.op("mul",
                z["gram"][i][j], value.weights[j], ("gw_term", i, j)),
                ("gw_sum", i, j))
        z["gradient"][i] = r.op("sub", z["a"][i], z["gw"][i], ("gradient", i))
        linear = r.op("add", linear, r.op("mul", z["a"][i],
            value.weights[i], ("linear_term", i)), ("linear_sum", i))
        quadratic = r.op("add", quadratic, r.op("mul", value.weights[i],
            z["gw"][i], ("quadratic_term", i)), ("quadratic_sum", i))
    score = r.op("sub", r.op("sub", linear, r.op("mul", HALF, quadratic,
        ("half_quadratic",)), ("linear_less_quadratic",)),
        r.op("mul", HALF, utility, ("half_utility",)), ("score",))
    z["value"] = score
    r.step("score_range", (), lambda: _need(-utility <= score <= 0
        and all(-utility <= x <= utility for x in z["gradient"]), "SCORE_RANGE"))
    ai = tuple(r.interval(x, ("a", i)) for i, x in enumerate(z["a"]))
    gi = tuple(tuple(r.interval(x, ("G", i, j)) for j, x in enumerate(row))
               for i, row in enumerate(z["gram"]))
    vi = r.interval(score, ("score",))
    di = tuple(r.interval(x, ("gradient", i)) for i, x in enumerate(z["gradient"]))
    def finish():
        matrix = lambda rows: tuple(tuple(row) for row in rows)
        p.provisional = Result(value, p.common_denominator, utility,
            tuple(z["joint_a"]), matrix(z["joint_gram"]), tuple(z["marginal_a"]),
            tuple(matrix(rows) for rows in z["marginal_gram"]),
            tuple(z["a"]), matrix(z["gram"]), score, tuple(z["gradient"]), ai, gi, vi, di)
        return p.provisional
    result = r.step("return", (), finish)
    p.returned = True
    return result


def evaluate(value, *, expected_scope, work, progress):
    """One leaf call; the caller owns the cumulative Work and complete Progress."""
    if not _fresh(progress):
        raise TypeError("FRESH_PROGRESS_REQUIRED")
    progress.entered, progress.source = True, value
    progress.expected_scope = expected_scope
    try:
        if not callable(getattr(work, "take", None)) or not callable(getattr(work, "check", None)):
            raise TypeError("SHARED_WORK_REQUIRED")
        return _evaluate(value, expected_scope, _Run(work, progress))
    except BaseException as exc:
        progress.primary, progress.primary_traceback = exc, exc.__traceback__
        raise
