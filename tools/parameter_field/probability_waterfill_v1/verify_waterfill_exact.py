"""Independent exact KKT verification; no producer imports or active-set solver."""
from fractions import Fraction
import json
import re

PROFILE = "python-fraction-bounded-active-set-v1"
ROW_SCHEMA = "hepta.waterfill-row-exact.v1"
STEP_SCHEMA = "hepta.probability-waterfill-step-exact.v1"
LIMITS = {
    "max_elements": 256, "max_input_bits": 256, "max_value_bits": 4096,
    "max_temporary_bits": 8192, "max_arithmetic_operations": 100000,
    "max_record_bytes": 4194304, "max_record_nodes": 32768, "max_record_depth": 16,
}
SIGNED = re.compile(r"(?:0|-[1-9][0-9]*|[1-9][0-9]*)\Z")
POSITIVE = re.compile(r"[1-9][0-9]*\Z")
Q0, Q1 = Fraction(0), Fraction(1)


class VerificationError(ValueError):
    def __init__(self, code, *, budget=False, **details):
        super().__init__(code)
        self.code, self.details = code, details
        self.category = "budget" if budget else "invalid_certificate_or_input"

    def to_record(self):
        return dict(schema="hepta.waterfill-verification-refusal.v1", status="refused",
                    category=self.category, code=self.code, details=dict(self.details),
                    approximate_fallback=False)


def demand(condition, code):
    if not condition:
        raise VerificationError(code)


def fields(value, expected):
    demand(type(value) is dict and len(value) == len(expected) and set(value) == set(expected),
           "WV_FIELDS")


def rational(value, *, certificate=False):
    cap = 4096 if certificate else 256
    if type(value) is dict:
        fields(value, ("numerator", "denominator"))
        n, d = value["numerator"], value["denominator"]
        demand(type(n) is str and type(d) is str, "WV_RATIONAL_STRINGS")
        decimal_limit = cap*30103//100000+1
        if len(n) > decimal_limit+1 or len(d) > decimal_limit:
            raise VerificationError("WV_BUDGET_RATIONAL_BITS", budget=True, limit=cap)
        demand(SIGNED.fullmatch(n) is not None and POSITIVE.fullmatch(d) is not None,
               "WV_RATIONAL_DECIMAL")
        ni, di = int(n), int(d)
        if max(abs(ni).bit_length(), di.bit_length()) > cap:
            raise VerificationError("WV_BUDGET_RATIONAL_BITS", budget=True, limit=cap)
        result = Fraction(ni, di)
        if certificate:
            demand((result.numerator, result.denominator) == (ni, di), "WV_NONCANONICAL_RATIONAL")
    elif not certificate and type(value) in (int, Fraction):
        if type(value) is int:
            if abs(value).bit_length() > cap:
                raise VerificationError("WV_BUDGET_RATIONAL_BITS", budget=True, limit=cap)
            result = Fraction(value)
        else:
            result = value
    else:
        raise VerificationError("WV_EXACT_RATIONAL_REQUIRED")
    if max(abs(result.numerator).bit_length(), result.denominator.bit_length()) > cap:
        raise VerificationError("WV_BUDGET_RATIONAL_BITS", budget=True, limit=cap)
    return result


def vector(value, size=None, *, certificate=False):
    allowed = (list,) if certificate else (list, tuple)
    demand(type(value) in allowed and len(value) > 0, "WV_VECTOR_SHAPE")
    if len(value) > 256:
        raise VerificationError("WV_BUDGET_ELEMENTS", budget=True, limit=256)
    if size is not None:
        demand(len(value) == size, "WV_VECTOR_SHAPE")
    return tuple(rational(x, certificate=certificate) for x in value)


def matrix(value):
    demand(type(value) in (list, tuple) and len(value) > 0, "WV_MATRIX_SHAPE")
    if len(value) > 256:
        raise VerificationError("WV_BUDGET_ELEMENTS", budget=True, limit=256)
    demand(type(value[0]) in (list, tuple) and len(value[0]) > 0, "WV_MATRIX_SHAPE")
    width = len(value[0])
    if len(value)*width > 256:
        raise VerificationError("WV_BUDGET_ELEMENTS", budget=True, limit=256)
    demand(all(type(row) in (list, tuple) and len(row) == width for row in value),
           "WV_MATRIX_SHAPE")
    return tuple(vector(row, width) for row in value)


def check_record_envelope(record):
    state = {"nodes": 0, "bytes": 0}

    def add_bytes(size):
        state["bytes"] += size
        if state["bytes"] > LIMITS["max_record_bytes"]:
            raise VerificationError("WV_BUDGET_RECORD_BYTES", budget=True)

    def walk(value, depth):
        state["nodes"] += 1
        if depth > 16 or state["nodes"] > 32768:
            raise VerificationError("WV_BUDGET_RECORD_STRUCTURE", budget=True)
        if value is None or type(value) is bool:
            add_bytes(5)
        elif type(value) is int:
            if abs(value).bit_length() > 256:
                raise VerificationError("WV_BUDGET_RECORD_INTEGER", budget=True)
            add_bytes(len(str(value)))
        elif type(value) is str:
            if len(value) > 1235:
                raise VerificationError("WV_BUDGET_RECORD_STRING", budget=True)
            add_bytes(len(json.dumps(value, ensure_ascii=True)))
        elif type(value) is list:
            if len(value) > 32768:
                raise VerificationError("WV_BUDGET_RECORD_STRUCTURE", budget=True)
            add_bytes(2+max(len(value)-1, 0))
            for item in value:
                walk(item, depth+1)
        elif type(value) is dict:
            if len(value) > 32768:
                raise VerificationError("WV_BUDGET_RECORD_STRUCTURE", budget=True)
            add_bytes(2+max(len(value)-1, 0))
            for key, item in value.items():
                demand(type(key) is str and len(key) <= 128, "WV_RECORD_KEY")
                add_bytes(len(json.dumps(key, ensure_ascii=True))+1)
                walk(item, depth+1)
        else:
            raise VerificationError("WV_RECORD_VALUE_TYPE")

    walk(record, 0)


class ExactWork:
    def __init__(self):
        self.count, self.peak = 0, 1

    def bounded(self, value):
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        if bits > 4096:
            raise VerificationError("WV_BUDGET_VALUE_BITS", budget=True, observed=bits)
        self.peak = max(self.peak, bits)
        return value

    def calculate(self, operation, left, right):
        self.bounded(left)
        self.bounded(right)
        self.count += 1
        if self.count > 100000:
            raise VerificationError("WV_BUDGET_OPERATIONS", budget=True, observed=self.count)
        ln, ld = abs(left.numerator).bit_length(), left.denominator.bit_length()
        rn, rd = abs(right.numerator).bit_length(), right.denominator.bit_length()
        if operation in ("+", "-"):
            upper = max(max(ln+rd, rn+ld)+1, ld+rd)
        elif operation == "*":
            upper = max(ln+rn, ld+rd)
        elif operation == "/":
            demand(right.numerator != 0, "WV_ZERO_DIVISOR")
            upper = max(ln+rd, ld+rn)
        else:
            upper = max(ln+rd, rn+ld)
        if upper > 8192:
            raise VerificationError("WV_BUDGET_TEMP_BITS", budget=True, observed=upper)
        if operation == "+":
            result = left+right
        elif operation == "-":
            result = left-right
        elif operation == "*":
            result = left*right
        elif operation == "/":
            result = left/right
        else:
            x, y = left.numerator*right.denominator, right.numerator*left.denominator
            return (x > y) - (x < y)
        return self.bounded(result)

    def total(self, values):
        result = Q0
        for value in values:
            result = self.calculate("+", result, value)
        return result

    def receipt(self):
        return dict(arithmetic_operations=self.count, value_bits_peak=self.peak,
                    producer_historical_work_certified=False)


def diagnostic(record):
    fields(record, ("scope", "arithmetic_operations", "value_bits_peak", "limits"))
    demand(record["scope"] == "current-public-call", "WV_BUDGET_SCOPE")
    for key, low, high in (("arithmetic_operations", 0, 100000), ("value_bits_peak", 1, 4096)):
        demand(type(record[key]) is int and low <= record[key] <= high, "WV_BUDGET_DIAGNOSTIC")
    fields(record["limits"], LIMITS)
    demand(all(type(record["limits"][key]) is int and record["limits"][key] == value
               for key, value in LIMITS.items()), "WV_PROFILE_LIMITS")


def row_check(a, lower, record, work):
    demand(len(a) == len(lower) and len(a) > 0, "WV_ROW_SHAPE")
    demand(all(x.numerator > 0 for x in a), "WV_A_POSITIVE")
    demand(all(x.numerator >= 0 for x in lower), "WV_LOWER_NONNEGATIVE")
    demand(work.calculate("<=>", work.total(lower), Q1) < 0, "WV_LOWER_SUM")
    fields(record, ("schema", "profile", "probabilities", "lagrange_multiplier",
                    "dual_multipliers", "floor_indices", "residuals", "budget"))
    demand(record["schema"] == ROW_SCHEMA and record["profile"] == PROFILE, "WV_ROW_IDENTITY")
    diagnostic(record["budget"])
    b = vector(record["probabilities"], len(a), certificate=True)
    mu = vector(record["dual_multipliers"], len(a), certificate=True)
    lam = rational(record["lagrange_multiplier"], certificate=True)
    demand(lam.numerator > 0 and all(x.numerator > 0 for x in b), "WV_PRIMAL_POSITIVE")
    demand(all(x.numerator >= 0 for x in mu), "WV_DUAL_NONNEGATIVE")
    fields(record["residuals"], ("simplex", "lower_slacks", "stationarity", "complementarity"))
    slack = tuple(work.calculate("-", x, ell) for x, ell in zip(b, lower))
    demand(all(x.numerator >= 0 for x in slack), "WV_LOWER_BOUND")
    equality = work.calculate("-", work.total(b), Q1)
    demand(equality == Q0, "WV_SIMPLEX")
    stationarity = tuple(work.calculate("-", work.calculate("-", lam, work.calculate("/", a_i, b_i)), mu_i)
                         for a_i, b_i, mu_i in zip(a, b, mu))
    complementarity = tuple(work.calculate("*", m, s) for m, s in zip(mu, slack))
    demand(all(x == Q0 for x in stationarity), "WV_STATIONARITY")
    demand(all(x == Q0 for x in complementarity), "WV_COMPLEMENTARITY")
    expected_floors = [i for i, gap in enumerate(slack) if gap == Q0]
    floor_indices = record["floor_indices"]
    demand(type(floor_indices) is list and all(type(i) is int for i in floor_indices)
           and floor_indices == expected_floors, "WV_FLOOR_INDICES")
    residuals = record["residuals"]
    demand(rational(residuals["simplex"], certificate=True) == equality, "WV_REPORTED_RESIDUAL")
    for name, calculated in (("lower_slacks", slack), ("stationarity", stationarity),
                             ("complementarity", complementarity)):
        demand(vector(residuals[name], len(a), certificate=True) == calculated, "WV_REPORTED_RESIDUAL")
    return dict(simplex=equality, lower_slacks=slack, stationarity=stationarity,
                complementarity=complementarity)


def verify_row(a, ell, record):
    """Check the supplied row certificate through exact KKT, without solving it."""
    check_record_envelope(record)
    work = ExactWork()
    residuals = row_check(vector(a), vector(ell), record, work)
    return dict(schema="hepta.waterfill-independent-check.v1", verified=True,
                kind="row", residuals=residuals, budget=work.receipt())


def verify_step(B, C, c, delta, record):
    """Bind every input row and verify updated rows or exact zero-count preservation."""
    check_record_envelope(record)
    old, counts = matrix(B), matrix(C)
    demand(len(old) == len(counts) and len(old[0]) == len(counts[0]), "WV_STEP_SHAPE")
    retention, floor = rational(c), rational(delta)
    work = ExactWork()
    op = work.calculate
    demand(retention.numerator > 0 and op("<=>", retention, Q1) < 0, "WV_RETENTION_RANGE")
    demand(floor.numerator > 0 and op("<=>", op("*", floor, Fraction(len(old[0]))), Q1) < 0,
           "WV_DELTA_RANGE")
    for parent in old:
        demand(work.total(parent) == Q1 and all(op("<=>", x, floor) >= 0 for x in parent),
               "WV_PARENT_DOMAIN")
    demand(all(x.numerator >= 0 for row in counts for x in row), "WV_COUNT_NONNEGATIVE")
    fields(record, ("schema", "profile", "c", "delta", "probabilities", "rows", "budget"))
    demand(record["schema"] == STEP_SCHEMA and record["profile"] == PROFILE, "WV_STEP_IDENTITY")
    diagnostic(record["budget"])
    demand(rational(record["c"], certificate=True) == retention
           and rational(record["delta"], certificate=True) == floor, "WV_STEP_PARAMETER_BINDING")
    demand(type(record["probabilities"]) is list and len(record["probabilities"]) == len(old)
           and type(record["rows"]) is list and len(record["rows"]) == len(old), "WV_STEP_RECORD_SHAPE")
    output = tuple(vector(row, len(old[0]), certificate=True) for row in record["probabilities"])
    results = []
    for parent, row_counts, new_row, entry in zip(old, counts, output, record["rows"]):
        fields(entry, ("status", "count_mass", "certificate"))
        mass = work.total(row_counts)
        demand(rational(entry["count_mass"], certificate=True) == mass, "WV_COUNT_MASS_BINDING")
        if mass == Q0:
            demand(entry["status"] == "zero-count-preserved" and entry["certificate"] is None,
                   "WV_ZERO_ROW_STATUS")
            demand(new_row == parent, "WV_ZERO_ROW_CHANGED")
            results.append(dict(status="zero-count-preserved", preservation_residuals=tuple(Q0 for _ in parent)))
            continue
        demand(entry["status"] == "updated", "WV_UPDATED_ROW_STATUS")
        factor = op("/", op("*", retention, mass), op("-", Q1, retention))
        weights = tuple(op("+", count, op("*", factor, probability))
                        for count, probability in zip(row_counts, parent))
        retained = tuple(op("*", retention, probability) for probability in parent)
        lower = tuple(floor if op("<=>", floor, value) >= 0 else value for value in retained)
        residuals = row_check(weights, lower, entry["certificate"], work)
        demand(vector(entry["certificate"]["probabilities"], len(parent), certificate=True) == new_row,
               "WV_STEP_ROW_BINDING")
        for key in ("arithmetic_operations", "value_bits_peak"):
            demand(entry["certificate"]["budget"][key] <= record["budget"][key],
                   "WV_CUMULATIVE_DIAGNOSTIC")
        results.append(dict(status="updated", residuals=residuals))
    return dict(schema="hepta.waterfill-independent-check.v1", verified=True,
                kind="step", rows=tuple(results), budget=work.receipt())



