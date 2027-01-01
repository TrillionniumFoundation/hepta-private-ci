"""Exact direct-S witness checking for supplied rational matrices only."""
from __future__ import annotations
import hashlib
import json
import re
from dataclasses import dataclass

LIMITS = {
    "problem_bytes": 4 * 1024 * 1024, "witness_bytes": 2 * 1024 * 1024,
    "feature_dimension": 256, "output_rows": 3,
    "teacher_columns": 12, "protection_columns": 64,
    "input_rationals": 24000, "json_objects_per_file": 30000,
    "problem_integer_bits": 512, "witness_integer_bits": 1024,
    "stored_integer_bits": 8192, "temporary_integer_bits": 16385,
    "rational_operations": 1000000, "integer_operations": 8000000,
    "gcd_divisions": 2000000, "charged_bit_work": 100000000000,
}
SHA_RE = re.compile(r"[0-9a-f]{64}\Z")
ID_RE = re.compile(r"[a-z0-9][a-z0-9._-]{0,127}\Z")
INT_RE = re.compile(r"(?:0|-[1-9][0-9]*|[1-9][0-9]*)\Z")
DEN_RE = re.compile(r"[1-9][0-9]*\Z")

class Rejected(Exception):
    pass

class LimitExceeded(Exception):
    pass

@dataclass(frozen=True, slots=True)
class Q:
    n: int
    d: int

ZERO, TWO, EPSILON = Q(0, 1), Q(2, 1), Q(1, 5000)

class Budget:
    def __init__(self):
        self.counts = dict.fromkeys(
            ("input_rationals", "rational_operations", "integer_operations",
             "gcd_divisions", "charged_bit_work"), 0)
        self.max_input_bits = self.max_stored_bits = self.max_temporary_bits = 0

    def charge(self, **amounts):
        for name, amount in amounts.items():
            if type(amount) is not int or amount < 0:
                raise Rejected("INTERNAL_INVALID_CHARGE")
            if self.counts[name] + amount > LIMITS[name]:
                raise LimitExceeded("BUDGET_" + name.upper())
        for name, amount in amounts.items():
            self.counts[name] += amount

    def temporary(self, n):
        bits = abs(n).bit_length()
        if bits > LIMITS["temporary_integer_bits"]:
            raise LimitExceeded("TEMPORARY_INTEGER_BITS")
        self.max_temporary_bits = max(self.max_temporary_bits, bits)
        return n

    def stored(self, n, d):
        bits = max(abs(n).bit_length(), d.bit_length())
        if bits > LIMITS["stored_integer_bits"]:
            raise LimitExceeded("STORED_INTEGER_BITS")
        self.max_stored_bits = max(self.max_stored_bits, bits)
        return Q(n, d)

    def mul_int(self, a, b):
        la, lb = abs(a).bit_length(), abs(b).bit_length()
        if la + lb > LIMITS["temporary_integer_bits"]:
            raise LimitExceeded("PREMULTIPLICATION_BITS")
        self.charge(integer_operations=1,
                    charged_bit_work=max(1, la) * max(1, lb))
        return self.temporary(a * b)

    def add_int(self, a, b):
        bits = max(abs(a).bit_length(), abs(b).bit_length()) + 1
        if bits > LIMITS["temporary_integer_bits"]:
            raise LimitExceeded("PREADDITION_BITS")
        self.charge(integer_operations=1, charged_bit_work=bits)
        return self.temporary(a + b)

    def quotient(self, a, b):
        if b <= 0:
            raise Rejected("INTERNAL_INVALID_DIVISOR")
        self.charge(integer_operations=1,
                    charged_bit_work=max(1, abs(a).bit_length())
                    * max(1, b.bit_length()))
        return self.temporary(a // b)

    def gcd(self, a, b):
        a, b = abs(a), abs(b)
        self.temporary(a)
        self.temporary(b)
        # gcd(a, 2**k) is the smaller of 2**k and a's lowest set bit.
        # Charge the predicate and all fast-path bit operations before use;
        # the generic Euclidean division budget is unchanged.
        if b:
            bits = max(1, a.bit_length(), b.bit_length())
            self.charge(integer_operations=3, charged_bit_work=3 * bits)
            if b & (b - 1) == 0:
                self.charge(integer_operations=4, charged_bit_work=4 * bits)
                if a == 0:
                    return b
                low_bit = self.temporary(a & (-a))
                return low_bit if low_bit < b else b
        while b:
            self.charge(gcd_divisions=1, integer_operations=1,
                        charged_bit_work=max(1, a.bit_length())
                        * max(1, b.bit_length()))
            a, b = b, a % b
        return a

    def canonical(self, n, d):
        if d == 0:
            raise Rejected("INTERNAL_ZERO_DENOMINATOR")
        if d < 0:
            n, d = -n, -d
        if n == 0:
            return ZERO
        g = self.gcd(n, d)
        if g != 1:
            n, d = self.quotient(n, g), self.quotient(d, g)
        return self.stored(n, d)

    def add(self, a, b):
        self.charge(rational_operations=1)
        if a.n == 0:
            return b
        if b.n == 0:
            return a
        n = self.add_int(self.mul_int(a.n, b.d), self.mul_int(b.n, a.d))
        return self.canonical(n, self.mul_int(a.d, b.d))

    def neg(self, a):
        self.charge(rational_operations=1,
                    charged_bit_work=max(1, abs(a.n).bit_length()))
        return Q(-a.n, a.d)

    def sub(self, a, b):
        return self.add(a, self.neg(b))

    def absolute(self, a):
        self.charge(rational_operations=1,
                    charged_bit_work=max(1, abs(a.n).bit_length()))
        return Q(abs(a.n), a.d)

    def mul(self, a, b):
        self.charge(rational_operations=1)
        if a.n == 0 or b.n == 0:
            return ZERO
        return self.canonical(self.mul_int(a.n, b.n), self.mul_int(a.d, b.d))

    def compare(self, a, b):
        self.charge(rational_operations=1)
        left, right = self.mul_int(a.n, b.d), self.mul_int(b.n, a.d)
        self.charge(integer_operations=1,
                    charged_bit_work=max(1, abs(left).bit_length(),
                                         abs(right).bit_length()))
        return (left > right) - (left < right)

    def equal(self, a, b):
        self.charge(rational_operations=1, integer_operations=2,
                    charged_bit_work=max(1, abs(a.n).bit_length(),
                                         abs(b.n).bit_length())
                    + max(a.d.bit_length(), b.d.bit_length()))
        return a.n == b.n and a.d == b.d

    def parse_q(self, value, bits_limit):
        exact_keys(value, {"n", "d"}, "RATIONAL_FIELDS")
        n, d = value["n"], value["d"]
        if type(n) is not str or type(d) is not str:
            raise Rejected("RATIONAL_INTEGER_STRINGS_REQUIRED")
        digits = (bits_limit * 30103 + 99999) // 100000
        if len(n) > digits + 1 or len(d) > digits:
            raise LimitExceeded("INPUT_INTEGER_DECIMAL_LENGTH")
        if INT_RE.fullmatch(n) is None or DEN_RE.fullmatch(d) is None:
            raise Rejected("NONCANONICAL_INTEGER_STRING")
        ni, di = int(n), int(d)
        bits = max(abs(ni).bit_length(), di.bit_length())
        if bits > bits_limit:
            raise LimitExceeded("INPUT_INTEGER_BITS")
        self.charge(input_rationals=1)
        self.max_input_bits = max(self.max_input_bits, bits)
        if (ni == 0 and di != 1) or self.gcd(ni, di) != 1:
            raise Rejected("RATIONAL_NOT_REDUCED")
        return self.stored(ni, di)

    def snapshot(self):
        return dict(self.counts, max_input_bits=self.max_input_bits,
                    max_stored_bits=self.max_stored_bits,
                    max_temporary_bits=self.max_temporary_bits)

def exact_keys(value, expected, code):
    if type(value) is not dict or set(value) != expected:
        raise Rejected(code)

def rational_json(value):
    return {"n": str(value.n), "d": str(value.d)}

def parse_json(raw, max_bytes):
    if type(raw) is not bytes or not 0 < len(raw) <= max_bytes:
        raise LimitExceeded("INPUT_BYTE_LIMIT")
    object_count = 0
    def pairs(items):
        nonlocal object_count
        object_count += 1
        if object_count > LIMITS["json_objects_per_file"]:
            raise LimitExceeded("JSON_OBJECT_COUNT")
        result = {}
        for key, value in items:
            if key in result:
                raise Rejected("DUPLICATE_JSON_KEY")
            result[key] = value
        return result
    def integer(text):
        if len(text) > 8:
            raise LimitExceeded("JSON_INTEGER_TOKEN_LENGTH")
        return int(text)
    def reject_float(_):
        raise Rejected("JSON_FLOAT_OR_CONSTANT_FORBIDDEN")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                          parse_int=integer, parse_float=reject_float,
                          parse_constant=reject_float)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
        raise Rejected("INVALID_OR_EXCESSIVELY_NESTED_JSON") from error

def matrix(value, rows, columns, budget, bits_limit):
    if type(value) is not list or len(value) != rows:
        raise Rejected("MATRIX_ROW_COUNT")
    result = []
    for row in value:
        if type(row) is not list or len(row) != columns:
            raise Rejected("MATRIX_COLUMN_COUNT")
        result.append([budget.parse_q(x, bits_limit) for x in row])
    return result

def right_features(weights, features, budget):
    result = []
    for row in weights:
        out = []
        for j in range(len(features[0])):
            value = ZERO
            for k in range(len(features)):
                value = budget.add(value, budget.mul(row[k], features[k][j]))
            out.append(value)
        result.append(out)
    return result

def norm_squared(value, budget):
    answer = ZERO
    for row in value:
        for x in row:
            answer = budget.add(answer, budget.mul(x, x))
    return answer

def equal_matrix(actual, expected, budget):
    first = None
    checked = 0
    for i, row in enumerate(actual):
        for j, value in enumerate(row):
            checked += 1
            if not budget.equal(value, expected[i][j]) and first is None:
                first = {"row": i, "column": j, "actual": rational_json(value),
                         "expected": rational_json(expected[i][j])}
    return {"passed": first is None, "checked": checked, "first_failure": first}

def protected_matrix(actual, epsilon, budget):
    first = None
    checked = 0
    for i, row in enumerate(actual):
        for j, value in enumerate(row):
            checked += 1
            if budget.compare(budget.absolute(value), epsilon) > 0 and first is None:
                first = {"row": i, "column": j, "actual": rational_json(value)}
    return {"passed": first is None, "checked": checked, "first_failure": first}

def read_problem(value, budget):
    exact_keys(value, {"schema", "problem_id", "source_scope", "dimensions",
                      "A", "B", "reference_update", "T", "epsilon",
                      "norm_budget_squared"}, "PROBLEM_FIELDS")
    if value["schema"] != "pft.same-target-rational-problem.v1":
        raise Rejected("PROBLEM_SCHEMA")
    if type(value["problem_id"]) is not str or ID_RE.fullmatch(value["problem_id"]) is None:
        raise Rejected("PROBLEM_ID")
    if value["source_scope"] != "PROVIDED_RATIONAL_MATRICES":
        raise Rejected("GENERIC_SOURCE_SCOPE")
    dims = value["dimensions"]
    exact_keys(dims, {"d", "r", "m", "n"}, "DIMENSION_FIELDS")
    for key, limit in (("d", "feature_dimension"), ("r", "output_rows"),
                       ("m", "teacher_columns"), ("n", "protection_columns")):
        if type(dims[key]) is not int or not 1 <= dims[key] <= LIMITS[limit]:
            raise Rejected("DIMENSION_LIMIT_" + key)
    d, r, m, n = (dims[k] for k in ("d", "r", "m", "n"))
    bits = LIMITS["problem_integer_bits"]
    parsed = {
        "A": matrix(value["A"], d, m, budget, bits),
        "B": matrix(value["B"], d, n, budget, bits),
        "reference_update": matrix(value["reference_update"], r, d, budget, bits),
        "T": matrix(value["T"], r, m, budget, bits),
        "epsilon": budget.parse_q(value["epsilon"], bits),
        "N": budget.parse_q(value["norm_budget_squared"], bits),
        "dimensions": dims, "problem_id": value["problem_id"],
    }
    if not budget.equal(parsed["epsilon"], EPSILON):
        raise Rejected("EPSILON_MUST_BE_EXACTLY_1_OVER_5000")
    if parsed["N"].n < 0:
        raise Rejected("NEGATIVE_NORM_BUDGET")
    teacher = right_features(parsed["reference_update"], parsed["A"], budget)
    join = equal_matrix(teacher, parsed["T"], budget)
    if not join["passed"]:
        raise Rejected("REFERENCE_TEACHER_TARGET_MISMATCH")
    ref_norm = norm_squared(parsed["reference_update"], budget)
    if not budget.equal(ref_norm, parsed["N"]):
        raise Rejected("REFERENCE_NORM_BUDGET_MISMATCH")
    parsed["reference_checks"] = {
        "teacher_entries_checked": r * m, "norm_terms_checked": r * d,
        "T_equals_reference_update_A": True, "N_equals_reference_norm_squared": True}
    return parsed

def read_witness(value, problem_sha256, problem, budget):
    exact_keys(value, {"schema", "problem_sha256", "kind", "matrices"},
               "WITNESS_FIELDS")
    if value["schema"] != "pft.same-target-raw-witness.v1":
        raise Rejected("WITNESS_SCHEMA")
    if value["problem_sha256"] != problem_sha256:
        raise Rejected("WITNESS_PROBLEM_SHA_MISMATCH")
    kinds = {
        "PRIMAL_UPPER": {"D"}, "DUAL_LOWER": {"Lambda", "Z"},
        "FARKAS_INFEASIBLE": {"Lambda", "Z"}, "KKT_OPTIMUM": {"D", "Lambda", "Z"}}
    kind = value["kind"]
    if type(kind) is not str or kind not in kinds:
        raise Rejected("WITNESS_KIND")
    exact_keys(value["matrices"], kinds[kind], "WITNESS_MATRIX_FIELDS")
    dims = problem["dimensions"]
    d, r, m, n = (dims[k] for k in ("d", "r", "m", "n"))
    sizes = {"D": (r, d), "Lambda": (r, m), "Z": (r, n)}
    bits = LIMITS["witness_integer_bits"]
    matrices = {key: matrix(value["matrices"][key], *sizes[key], budget, bits)
                for key in sorted(kinds[kind])}
    return kind, matrices

def primal_checks(D, problem, budget):
    teacher = right_features(D, problem["A"], budget)
    protected = right_features(D, problem["B"], budget)
    checks = {"teacher": equal_matrix(teacher, problem["T"], budget),
              "protection": protected_matrix(protected, problem["epsilon"], budget)}
    norm = norm_squared(D, budget)
    checks["norm_squared"] = rational_json(norm)
    checks["within_budget"] = budget.compare(norm, problem["N"]) <= 0
    return checks, protected, norm

def direct_dual(Lambda, Z, problem, budget):
    A, B, T = problem["A"], problem["B"], problem["T"]
    dims = problem["dimensions"]
    d, r, m, n = (dims[k] for k in ("d", "r", "m", "n"))
    S = []
    for i in range(r):
        row = []
        for k in range(d):
            teacher_part, protection_part = ZERO, ZERO
            for j in range(m):
                teacher_part = budget.add(
                    teacher_part, budget.mul(Lambda[i][j], A[k][j]))
            for j in range(n):
                protection_part = budget.add(
                    protection_part, budget.mul(Z[i][j], B[k][j]))
            row.append(budget.sub(teacher_part, protection_part))
        S.append(row)
    linear, absolute_sum = ZERO, ZERO
    for i in range(r):
        for j in range(m):
            linear = budget.add(linear, budget.mul(Lambda[i][j], T[i][j]))
        for j in range(n):
            absolute_sum = budget.add(absolute_sum, budget.absolute(Z[i][j]))
    alpha = budget.sub(linear, budget.mul(problem["epsilon"], absolute_sum))
    s_norm = norm_squared(S, budget)
    twice_lower = budget.sub(budget.mul(TWO, alpha), s_norm)
    checked, is_zero = 0, True
    for row in S:
        for value in row:
            checked += 1
            is_zero = budget.equal(value, ZERO) and is_zero
    report = {
        "method": "DIRECT_S_FROM_A_AND_B_NO_GRAM",
        "S_entries_checked": checked, "S_is_exactly_zero": is_zero,
        "S_norm_squared": rational_json(s_norm),
        "alpha": rational_json(alpha),
        "twice_lower_bound": rational_json(twice_lower),
        "strictly_exceeds_norm_budget": budget.compare(twice_lower, problem["N"]) > 0,
    }
    return report, S, alpha, twice_lower

def verify(problem_raw, witness_raw, expected_problem_sha256,
           expected_witness_sha256, budget, progress=None):
    """Verify only supplied values. The caller supplies independent resource limits."""
    if progress is None:
        progress = lambda _: None
    for value in (expected_problem_sha256, expected_witness_sha256):
        if type(value) is not str or SHA_RE.fullmatch(value) is None:
            raise Rejected("EXPECTED_SHA_FORMAT")
    if type(problem_raw) is not bytes or type(witness_raw) is not bytes:
        raise Rejected("RAW_BYTES_REQUIRED")
    if not 0 < len(problem_raw) <= LIMITS["problem_bytes"]:
        raise LimitExceeded("PROBLEM_BYTES")
    if not 0 < len(witness_raw) <= LIMITS["witness_bytes"]:
        raise LimitExceeded("WITNESS_BYTES")
    p_sha = hashlib.sha256(problem_raw).hexdigest()
    w_sha = hashlib.sha256(witness_raw).hexdigest()
    if p_sha != expected_problem_sha256 or w_sha != expected_witness_sha256:
        raise Rejected("EXTERNAL_INPUT_SHA_MISMATCH")
    p_value = parse_json(problem_raw, LIMITS["problem_bytes"])
    w_value = parse_json(witness_raw, LIMITS["witness_bytes"])
    progress("strict_json_and_sha_checked")
    problem = read_problem(p_value, budget)
    progress("reference_teacher_and_budget_recomputed")
    kind, values = read_witness(w_value, p_sha, problem, budget)
    result = {
        "schema": "pft.exact-raw-witness-result.v1", "kind": kind,
        "problem_id": problem["problem_id"], "problem_sha256": p_sha,
        "witness_sha256": w_sha, "dimensions": problem["dimensions"],
        "reference_checks": problem["reference_checks"],
        "epsilon": rational_json(problem["epsilon"]),
        "norm_budget_squared": rational_json(problem["N"]),
        "scope": "PROVIDED_RATIONAL_MATRICES_ONLY",
        "original_f32_source_binding_checked": False,
        "model_or_solver_called": False,
    }
    primal = protected = d_norm = None
    dual = S = alpha = twice_lower = None
    if "D" in values:
        primal, protected, d_norm = primal_checks(values["D"], problem, budget)
        result["primal"] = primal
        progress("direct_primal_constraints_checked")
    if "Lambda" in values:
        dual, S, alpha, twice_lower = direct_dual(
            values["Lambda"], values["Z"], problem, budget)
        result["dual"] = dual
        progress("direct_dual_lower_bound_computed")
    if kind == "PRIMAL_UPPER":
        accepted = primal["teacher"]["passed"] and primal["protection"]["passed"]
        status = ("FEASIBLE_AT_OR_BELOW_BUDGET" if primal["within_budget"]
                  else "FEASIBLE_UPPER_ABOVE_BUDGET") if accepted else "WITNESS_REJECTED"
    elif kind == "DUAL_LOWER":
        accepted = True
        status = ("NO_SAME_TARGET_UPDATE_WITHIN_BUDGET"
                  if dual["strictly_exceeds_norm_budget"] else "LOWER_BOUND_ONLY")
    elif kind == "FARKAS_INFEASIBLE":
        accepted = dual["S_is_exactly_zero"] and budget.compare(alpha, ZERO) > 0
        status = "CONSTRAINTS_INFEASIBLE" if accepted else "WITNESS_REJECTED"
    else:
        stationarity = equal_matrix(S, values["D"], budget)
        first, checked = None, 0
        for i, row in enumerate(values["Z"]):
            for j, value in enumerate(row):
                checked += 1
                target = (problem["epsilon"] if value.n > 0
                          else budget.neg(problem["epsilon"]) if value.n < 0 else None)
                if target is not None and not budget.equal(protected[i][j], target):
                    if first is None:
                        first = {"row": i, "column": j}
        gap_twice = budget.sub(d_norm, twice_lower)
        gap_zero = budget.equal(gap_twice, ZERO)
        result["kkt"] = {
            "stationarity": stationarity,
            "complementarity": {"checked": checked, "passed": first is None,
                                "first_failure": first},
            "twice_primal_dual_gap": rational_json(gap_twice),
            "gap_is_exactly_zero": gap_zero,
        }
        accepted = (primal["teacher"]["passed"] and primal["protection"]["passed"]
                    and stationarity["passed"] and first is None and gap_zero)
        status = "EXACT_OPTIMUM_CERTIFIED" if accepted else "WITNESS_REJECTED"
        progress("kkt_and_exact_gap_checked")
    result["witness_accepted"] = accepted
    result["status"] = status
    result["arithmetic"] = budget.snapshot()
    result["limits"] = dict(LIMITS)
    return result
