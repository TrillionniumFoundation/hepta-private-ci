"""Finite independent controls; no real capsule, model, or numerical search.

The caller pins source bytes, sets process limits, and persists emit events.
Importing this module defines functions only. run_controls is the sole entry.
"""
import copy
import hashlib
import json
import math
import struct
from fractions import Fraction

EPS = Fraction(1, 5000)
CASE_IDS = (
    "P01_primal_at_budget", "P02_primal_upper_above_budget",
    "P03_bad_teacher", "P04_bad_protection", "P05_positive_joint_dual",
    "P06_negative_joint_dual", "P07_equal_budget_not_strict",
    "P08_lower_bound_only", "P09_joint_KKT_above_budget",
    "P10_rank_deficient_teacher", "P11_no_strict_box_interior",
    "P12_stationary_noncomplementary", "P13_Farkas_exact_zero",
    "P14_Farkas_near_zero", "P15_Farkas_zero_alpha",
    "P16_three_output_rows",
    "R01_target_mismatch", "R02_norm_mismatch", "R03_wrong_epsilon",
    "R04_nonreduced_rational", "R05_negative_zero", "R06_zero_denominator",
    "R07_duplicate_JSON_key", "R08_float_JSON", "R09_nonfinite_JSON",
    "R10_boolean_dimension", "R11_dimension_limits", "R12_problem_integer_bits",
    "R13_witness_integer_bits", "R14_external_SHA", "R15_witness_binding",
    "R16_rational_budget", "R17_Euclidean_budget", "R18_dyadic_integer_budget",
    "R19_temporary_bits", "R20_stored_bits", "R21_input_byte_limits",
    "R22_JSON_object_count", "A01_Fraction_oracle", "A02_gcd_oracle",
    "A03_F32_integer_lift",
)


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def rational(q):
    q = Fraction(q)
    return {"n": str(q.numerator), "d": str(q.denominator)}


def matrix_json(matrix):
    return [[rational(q) for q in row] for row in matrix]


def matrix_fraction(matrix):
    return [[Fraction(q) for q in row] for row in matrix]


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def from_wire(value):
    return Fraction(int(value["n"]), int(value["d"]))


def make_problem(A, B, reference, name):
    A, B, reference = map(matrix_fraction, (A, B, reference))
    d, r, m, n = len(A), len(reference), len(A[0]), len(B[0])
    target = [[sum(reference[i][k] * A[k][j] for k in range(d))
               for j in range(m)] for i in range(r)]
    norm = sum(q * q for row in reference for q in row)
    return {
        "schema": "pft.same-target-rational-problem.v1",
        "problem_id": name, "source_scope": "PROVIDED_RATIONAL_MATRICES",
        "dimensions": {"d": d, "r": r, "m": m, "n": n},
        "A": matrix_json(A), "B": matrix_json(B),
        "reference_update": matrix_json(reference), "T": matrix_json(target),
        "epsilon": rational(EPS), "norm_budget_squared": rational(norm),
    }


def make_witness(problem_raw, kind, **matrices):
    return {
        "schema": "pft.same-target-raw-witness.v1", "problem_sha256": sha(problem_raw),
        "kind": kind, "matrices": {key: matrix_json(mat) for key, mat in matrices.items()},
    }


def independent_dual(problem, Lambda, Z):
    """Fraction oracle uses feature columns and explicit sums, not core helpers."""
    A = [[from_wire(q) for q in row] for row in problem["A"]]
    B = [[from_wire(q) for q in row] for row in problem["B"]]
    T = [[from_wire(q) for q in row] for row in problem["T"]]
    Lambda, Z = matrix_fraction(Lambda), matrix_fraction(Z)
    r, d = len(Lambda), len(A)
    S = [[sum(a * b for a, b in zip(Lambda[i], A[k], strict=True))
          - sum(a * b for a, b in zip(Z[i], B[k], strict=True))
          for k in range(d)] for i in range(r)]
    alpha = sum(a * b for u, v in zip(Lambda, T, strict=True)
                for a, b in zip(u, v, strict=True))
    alpha -= EPS * sum(abs(q) for row in Z for q in row)
    s_norm = sum(q * q for row in S for q in row)
    return S, alpha, 2 * alpha - s_norm


def run_controls(core, binding, emit):
    counts = {"cases_started": 0, "cases_passed": 0, "verify_attempts": 0,
              "verify_returns": 0, "verify_raises": 0, "oracle_dual_checks": 0,
              "F32_attempts": 0, "F32_returns": 0, "F32_refusals": 0}
    records = []

    def case(name, operation):
        require(name == CASE_IDS[counts["cases_started"]], "fixed case ordering")
        counts["cases_started"] += 1
        emit({"event": "EXACT_CONTROL_STARTED", "case": name, "counts": dict(counts)})
        value = operation()
        records.append({"case": name, "status": "PASSED", "details": value})
        counts["cases_passed"] += 1
        emit({"event": "EXACT_CONTROL_PASSED", "case": name, "counts": dict(counts)})

    def invoke(problem_raw, witness_raw, expected_p=None, expected_w=None, budget=None):
        counts["verify_attempts"] += 1
        try:
            result = core.verify(problem_raw, witness_raw,
                                 expected_p if expected_p is not None else sha(problem_raw),
                                 expected_w if expected_w is not None else sha(witness_raw),
                                 budget if budget is not None else core.Budget())
        except (core.Rejected, core.LimitExceeded):
            counts["verify_raises"] += 1
            raise
        counts["verify_returns"] += 1
        return result

    def rejected(operation, exception, code):
        try:
            operation()
        except exception as error:
            require(str(error) == code, "exact rejection code: " + str(error))
            return {"type": exception.__name__, "code": code}
        raise AssertionError("expected refusal: " + code)

    def verify_case(problem, kind, status, accepted, expected_twice=None, **matrices):
        p_raw = encoded(problem)
        w = make_witness(p_raw, kind, **matrices)
        result = invoke(p_raw, encoded(w))
        require(result["status"] == status and result["witness_accepted"] is accepted,
                "status/acceptance")
        if "Lambda" in matrices:
            S, alpha, twice = independent_dual(problem, matrices["Lambda"], matrices["Z"])
            require(from_wire(result["dual"]["alpha"]) == alpha, "independent alpha")
            require(from_wire(result["dual"]["twice_lower_bound"]) == twice,
                    "independent dual bound")
            require(result["dual"]["S_is_exactly_zero"] is
                    all(q == 0 for row in S for q in row), "independent exact zero")
            if expected_twice is not None:
                require(twice == expected_twice, "hand-derived dual value")
            counts["oracle_dual_checks"] += 1
        if "D" in matrices:
            D = matrix_fraction(matrices["D"])
            A = [[from_wire(q) for q in row] for row in problem["A"]]
            B = [[from_wire(q) for q in row] for row in problem["B"]]
            T = [[from_wire(q) for q in row] for row in problem["T"]]
            DA = [[sum(d * a for d, a in zip(row, col, strict=True))
                   for col in zip(*A, strict=True)] for row in D]
            DB = [[sum(d * b for d, b in zip(row, col, strict=True))
                   for col in zip(*B, strict=True)] for row in D]
            dn = sum(q * q for row in D for q in row)
            require(result["primal"]["teacher"]["passed"] is (DA == T),
                    "independent primal teacher")
            require(result["primal"]["protection"]["passed"] is
                    all(abs(q) <= EPS for row in DB for q in row),
                    "independent primal protection")
            require(from_wire(result["primal"]["norm_squared"]) == dn,
                    "independent primal norm")
            require(result["primal"]["within_budget"] is
                    (dn <= from_wire(problem["norm_budget_squared"])),
                    "independent budget")
        return result

    base = make_problem([[1], [0]], [[0], [1]], [[EPS, 0]], "tiny-base")
    boundary = make_problem([[1], [0]], [[0], [1]], [[EPS, EPS]], "tiny-boundary")
    joint = make_problem([[1], [0], [0]], [[1, 1], [1, 0], [0, 1]],
                         [[2 * EPS, EPS, 0]], "tiny-joint")
    joint_opt = [[2 * EPS, -EPS, -EPS]]
    case(CASE_IDS[0], lambda: verify_case(boundary, "PRIMAL_UPPER",
         "FEASIBLE_AT_OR_BELOW_BUDGET", True, D=[[EPS, EPS]]))
    case(CASE_IDS[1], lambda: verify_case(base, "PRIMAL_UPPER",
         "FEASIBLE_UPPER_ABOVE_BUDGET", True, D=[[EPS, EPS]]))
    case(CASE_IDS[2], lambda: verify_case(base, "PRIMAL_UPPER",
         "WITNESS_REJECTED", False, D=[[0, 0]]))
    case(CASE_IDS[3], lambda: verify_case(base, "PRIMAL_UPPER",
         "WITNESS_REJECTED", False, D=[[EPS, 2 * EPS]]))
    case(CASE_IDS[4], lambda: verify_case(joint, "DUAL_LOWER",
         "NO_SAME_TARGET_UPDATE_WITHIN_BUDGET", True, 6 * EPS * EPS,
         Lambda=[[4 * EPS]], Z=[[EPS, EPS]]))
    negative = make_problem([[1], [0], [0]], [[1, 1], [1, 0], [0, 1]],
                            [[-2 * EPS, -EPS, 0]], "tiny-negative-joint")
    case(CASE_IDS[5], lambda: verify_case(negative, "DUAL_LOWER",
         "NO_SAME_TARGET_UPDATE_WITHIN_BUDGET", True, 6 * EPS * EPS,
         Lambda=[[-4 * EPS]], Z=[[-EPS, -EPS]]))
    equal = make_problem([[1], [0], [0]], [[1, 1], [1, 0], [0, 1]],
                         joint_opt, "tiny-equal-budget")
    case(CASE_IDS[6], lambda: verify_case(equal, "DUAL_LOWER", "LOWER_BOUND_ONLY",
         True, 6 * EPS * EPS, Lambda=[[4 * EPS]], Z=[[EPS, EPS]]))
    case(CASE_IDS[7], lambda: verify_case(joint, "DUAL_LOWER", "LOWER_BOUND_ONLY",
         True, 4 * EPS * EPS, Lambda=[[2 * EPS]], Z=[[0, 0]]))
    case(CASE_IDS[8], lambda: verify_case(joint, "KKT_OPTIMUM", "EXACT_OPTIMUM_CERTIFIED",
         True, 6 * EPS * EPS, D=joint_opt, Lambda=[[4 * EPS]], Z=[[EPS, EPS]]))

    rank_def = make_problem([[1, 1], [0, 0]], [[0], [1]], [[EPS, 0]], "tiny-rank-def")
    case(CASE_IDS[9], lambda: verify_case(rank_def, "KKT_OPTIMUM",
         "EXACT_OPTIMUM_CERTIFIED", True, EPS * EPS, D=[[EPS, 0]],
         Lambda=[[EPS / 2, EPS / 2]], Z=[[0]]))
    no_interior = make_problem([[1], [0]], [[1], [0]], [[EPS, 0]], "tiny-no-box-interior")
    case(CASE_IDS[10], lambda: verify_case(no_interior, "KKT_OPTIMUM",
         "EXACT_OPTIMUM_CERTIFIED", True, EPS * EPS, D=[[EPS, 0]], Lambda=[[EPS]], Z=[[0]]))
    not_comp = make_problem([[1], [0]], [[1], [0]], [[EPS / 2, 0]], "tiny-not-complementary")
    case(CASE_IDS[11], lambda: verify_case(not_comp, "KKT_OPTIMUM", "WITNESS_REJECTED",
         False, D=[[EPS / 2, 0]], Lambda=[[1 + EPS / 2]], Z=[[1]]))
    impossible = make_problem([[1], [0]], [[1], [0]], [[2 * EPS, 0]], "tiny-farkas")
    case(CASE_IDS[12], lambda: verify_case(impossible, "FARKAS_INFEASIBLE",
         "CONSTRAINTS_INFEASIBLE", True, 2 * EPS, Lambda=[[1]], Z=[[1]]))
    case(CASE_IDS[13], lambda: verify_case(impossible, "FARKAS_INFEASIBLE",
         "WITNESS_REJECTED", False, Lambda=[[1 + Fraction(1, 1 << 256)]], Z=[[1]]))
    case(CASE_IDS[14], lambda: verify_case(no_interior, "FARKAS_INFEASIBLE",
         "WITNESS_REJECTED", False, 0, Lambda=[[1]], Z=[[1]]))
    multi = make_problem([[1], [0], [0]], [[1, 1], [1, 0], [0, 1]],
                         [[2 * EPS, EPS, 0], [-2 * EPS, -EPS, 0], [0, 0, 0]], "tiny-three-rows")
    case(CASE_IDS[15], lambda: verify_case(multi, "DUAL_LOWER",
         "NO_SAME_TARGET_UPDATE_WITHIN_BUDGET", True, 12 * EPS * EPS,
         Lambda=[[4 * EPS], [-4 * EPS], [0]], Z=[[EPS, EPS], [-EPS, -EPS], [0, 0]]))

    def bad_problem(mutator, error, code):
        value = copy.deepcopy(base)
        mutator(value)
        raw = encoded(value)
        w = encoded(make_witness(raw, "DUAL_LOWER", Lambda=[[0]], Z=[[0]]))
        return rejected(lambda: invoke(raw, w), error, code)

    def replace(path, replacement):
        def mutate(value):
            for key in path[:-1]:
                value = value[key]
            value[path[-1]] = replacement
        return mutate

    bad_cases = (
        (("T", 0, 0), rational(0), core.Rejected, "REFERENCE_TEACHER_TARGET_MISMATCH"),
        (("norm_budget_squared",), rational(0), core.Rejected, "REFERENCE_NORM_BUDGET_MISMATCH"),
        (("epsilon",), rational(EPS / 2), core.Rejected, "EPSILON_MUST_BE_EXACTLY_1_OVER_5000"),
        (("A", 0, 0), {"n": "2", "d": "2"}, core.Rejected, "RATIONAL_NOT_REDUCED"),
        (("A", 0, 0), {"n": "-0", "d": "1"}, core.Rejected, "NONCANONICAL_INTEGER_STRING"),
        (("A", 0, 0), {"n": "1", "d": "0"}, core.Rejected, "NONCANONICAL_INTEGER_STRING"),
    )
    for index, (path, replacement, error, code) in enumerate(bad_cases, 16):
        case(CASE_IDS[index], lambda path=path, replacement=replacement, error=error, code=code:
             bad_problem(replace(path, replacement), error, code))

    p_raw = encoded(base)
    def malformed(raw, code):
        witness = encoded(make_witness(raw, "DUAL_LOWER", Lambda=[[0]], Z=[[0]]))
        return rejected(lambda: invoke(raw, witness), core.Rejected, code)
    case(CASE_IDS[22], lambda: malformed(b'{"schema":"duplicate",' + p_raw[1:], "DUPLICATE_JSON_KEY"))
    case(CASE_IDS[23], lambda: malformed(p_raw.replace(b'"d":2', b'"d":2.0', 1),
                                      "JSON_FLOAT_OR_CONSTANT_FORBIDDEN"))
    case(CASE_IDS[24], lambda: malformed(p_raw.replace(b'"d":2', b'"d":NaN', 1),
                                      "JSON_FLOAT_OR_CONSTANT_FORBIDDEN"))
    case(CASE_IDS[25], lambda: bad_problem(replace(("dimensions", "d"), True),
                                        core.Rejected, "DIMENSION_LIMIT_d"))
    def dimension_limits():
        output = []
        for key, value in (("d", 257), ("r", 4), ("m", 13), ("n", 65)):
            output.append(bad_problem(replace(("dimensions", key), value), core.Rejected,
                                      "DIMENSION_LIMIT_" + key))
        return {"dimensions_checked": 4, "refusals": output}
    case(CASE_IDS[26], dimension_limits)
    case(CASE_IDS[27], lambda: bad_problem(replace(("A", 0, 0), rational(1 << 512)),
                                        core.LimitExceeded, "INPUT_INTEGER_BITS"))
    def oversized_witness():
        w = make_witness(p_raw, "DUAL_LOWER", Lambda=[[1 << 1024]], Z=[[0]])
        return rejected(lambda: invoke(p_raw, encoded(w)), core.LimitExceeded, "INPUT_INTEGER_BITS")
    case(CASE_IDS[28], oversized_witness)
    w_good = make_witness(p_raw, "DUAL_LOWER", Lambda=[[0]], Z=[[0]])
    case(CASE_IDS[29], lambda: rejected(lambda: invoke(p_raw, encoded(w_good), expected_p="0" * 64),
                                      core.Rejected, "EXTERNAL_INPUT_SHA_MISMATCH"))
    def wrong_binding():
        w = copy.deepcopy(w_good)
        w["problem_sha256"] = "0" * 64
        return rejected(lambda: invoke(p_raw, encoded(w)), core.Rejected, "WITNESS_PROBLEM_SHA_MISMATCH")
    case(CASE_IDS[30], wrong_binding)

    def exhausted(counter, operation, code):
        budget = core.Budget()
        budget.charge(**{counter: core.LIMITS[counter]})
        value = rejected(lambda: operation(budget), core.LimitExceeded, code)
        return {"refusal": value, "synthetic_precharge": {counter: core.LIMITS[counter]},
                "arithmetic": budget.snapshot()}
    case(CASE_IDS[31], lambda: exhausted("rational_operations", lambda b: b.add(core.ZERO, core.ZERO),
                                       "BUDGET_RATIONAL_OPERATIONS"))
    case(CASE_IDS[32], lambda: exhausted("gcd_divisions", lambda b: b.gcd(42, 30),
                                       "BUDGET_GCD_DIVISIONS"))
    case(CASE_IDS[33], lambda: exhausted("integer_operations", lambda b: b.gcd(3, 1 << 100),
                                       "BUDGET_INTEGER_OPERATIONS"))
    case(CASE_IDS[34], lambda: rejected(lambda: core.Budget().mul_int(1 << 8192, 1 << 8192),
                                      core.LimitExceeded, "PREMULTIPLICATION_BITS"))
    case(CASE_IDS[35], lambda: rejected(lambda: core.Budget().stored(1 << 8192, 1),
                                      core.LimitExceeded, "STORED_INTEGER_BITS"))
    def byte_limits():
        out = []
        for p, w, code in ((b"x" * (core.LIMITS["problem_bytes"] + 1), encoded(w_good), "PROBLEM_BYTES"),
                           (p_raw, b"x" * (core.LIMITS["witness_bytes"] + 1), "WITNESS_BYTES")):
            out.append(rejected(lambda p=p, w=w: invoke(p, w), core.LimitExceeded, code))
        return out
    case(CASE_IDS[36], byte_limits)
    case(CASE_IDS[37], lambda: rejected(lambda: core.parse_json(
         b"[" + b",".join([b"{}"] * (core.LIMITS["json_objects_per_file"] + 1)) + b"]",
         core.LIMITS["problem_bytes"]), core.LimitExceeded, "JSON_OBJECT_COUNT"))

    def fraction_oracle():
        pairs = ((Fraction(0), Fraction(1, 2)), (Fraction(1, 3), Fraction(-5, 7)),
                 (Fraction(-(1 << 60), 1 << 149), Fraction(81, 15625)),
                 (Fraction(-17, 32), Fraction(13, 64)),
                 (Fraction((1 << 511) - 1, 1 << 510), Fraction(1, 3)))
        budget, checks = core.Budget(), 0
        for a, b in pairs:
            qa = budget.parse_q(rational(a), 512)
            qb = budget.parse_q(rational(b), 512)
            for got, wanted in ((budget.add(qa, qb), a + b), (budget.sub(qa, qb), a - b),
                                (budget.mul(qa, qb), a * b), (budget.absolute(qa), abs(a)),
                                (budget.neg(qb), -b)):
                require(Fraction(got.n, got.d) == wanted and math.gcd(got.n, got.d) == 1,
                        "independent Fraction arithmetic")
                checks += 1
            require(budget.compare(qa, qb) == (a > b) - (a < b), "independent ordering")
            require(budget.equal(qa, qb) is (a == b), "independent equality")
            checks += 2
        require(checks == 35, "fixed Fraction check count")
        return {"pairs": 5, "checks": checks, "arithmetic": budget.snapshot()}
    case(CASE_IDS[38], fraction_oracle)

    def gcd_oracle():
        pairs = ((0, 0), (0, 1), (0, 1 << 200), (17, 1), (17, 1 << 127),
                 (3 << 150, 1 << 200), (3 << 250, 1 << 200), (-40, -64),
                 (42, 30), (5 ** 20 << 111, 5 ** 10 << 109),
                 ((1 << 8192) - 1, 1 << 8191))
        details = []
        for a, b in pairs:
            budget = core.Budget()
            got = budget.gcd(a, b)
            require(got == math.gcd(a, b), "independent builtin gcd")
            power = abs(b) > 0 and abs(b) & (abs(b) - 1) == 0
            if power or b == 0:
                require(budget.counts["gcd_divisions"] == 0, "dyadic route has no Euclidean divisions")
            else:
                require(budget.counts["gcd_divisions"] > 0, "generic route remains active")
            details.append({"a_bits": abs(a).bit_length(), "b_bits": abs(b).bit_length(),
                            "gcd": str(got), "arithmetic": budget.snapshot()})
        return {"cases": len(pairs), "details": details}
    case(CASE_IDS[39], gcd_oracle)

    def f32_oracle():
        positives = (
            (0x00000000, 0), (0x80000000, 0), (0x00000001, 1),
            (0x007fffff, (1 << 23) - 1), (0x00800000, 1 << 23),
            (0x3f800000, 1 << 149), (0xbf800000, -(1 << 149)),
            (0x7f7fffff, ((1 << 24) - 1) << 253),
            (0xff7fffff, -(((1 << 24) - 1) << 253)),
            (0x3f000000, 1 << 148), (0x80000001, -1), (0x80800000, -(1 << 23)),
        )
        budget = core.Budget()
        for word, expected in positives:
            independent = Fraction.from_float(struct.unpack("<f", struct.pack("<I", word))[0]) * (1 << 149)
            require(independent.denominator == 1 and independent.numerator == expected,
                    "explicit F32 value matches standard decoder")
            counts["F32_attempts"] += 1
            value = binding.f32_fixed149(word, core, budget)
            counts["F32_returns"] += 1
            require(value == expected, "fixed149 versus two independent references")
        for word, code in ((0x7f800000, "F32_NONFINITE"), (0xff800000, "F32_NONFINITE"),
                           (0x7fc00000, "F32_NONFINITE"), (True, "F32_WORD_RANGE"),
                           (-1, "F32_WORD_RANGE"), (1 << 32, "F32_WORD_RANGE")):
            counts["F32_attempts"] += 1
            rejected(lambda word=word: binding.f32_fixed149(word, core, budget), core.Rejected, code)
            counts["F32_refusals"] += 1
        return {"finite_values": 12, "specific_refusals": 6, "arithmetic": budget.snapshot()}
    case(CASE_IDS[40], f32_oracle)

    expected_counts = {"cases_started": 41, "cases_passed": 41, "verify_attempts": 36,
                       "verify_returns": 16, "verify_raises": 20, "oracle_dual_checks": 12,
                       "F32_attempts": 18, "F32_returns": 12, "F32_refusals": 6}
    require(counts == expected_counts, "fixed qualification counts: " + str(counts))
    require([record["case"] for record in records] == list(CASE_IDS), "complete case roster")
    return {"schema": "pft.exact-witness-finite-controls.v1", "status": "PASSED",
            "counts": counts, "cases": records, "real_capsule_reads": 0,
            "actual_bind_actual_calls": 0, "real_checkpoint_witness_checks": 0,
            "numerical_searches": 0, "model_forwards": 0, "native_HIA_calls": 0,
            "synthetic_budget_precharges_are_not_computations": True,
            "oracle": "stdlib Fraction and gcd, explicit finite formulas, standard F32 decoder",
            "caller_must_bind_source_limits_and_external_terminal": True}
