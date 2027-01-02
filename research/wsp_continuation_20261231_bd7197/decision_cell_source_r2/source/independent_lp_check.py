"""Independent all-row LP verification; imports no proposer or elimination.
Rational assertions describe the supplied problem, not input/backend provenance.
"""
from fractions import Fraction
import time

def need(ok, code):
    if not ok:
        raise ValueError(code)

class Check:
    def __init__(self, deadline, guard=lambda: None):
        self.deadline, self.guard, self.counts = deadline, guard, {}

    def mark(self, k, n=1):
        self.counts[k] = self.counts.get(k, 0) + n

    def q(self, x, initial=False):
        self.guard()
        if time.monotonic() >= self.deadline:
            raise TimeoutError("INDEPENDENT_CHECK_DEADLINE")
        need(type(x) is Fraction, "EXACT_RATIONAL")
        bits = 32768 if initial else 1 << 20
        need(abs(x.numerator).bit_length() <= bits and x.denominator.bit_length() <= bits,
             "INDEPENDENT_CHECK_BIT_LIMIT")
        return x

    def plus(self, x, y):
        self.mark("checked_additions")
        return self.q(x+y)

    def times(self, x, y):
        self.mark("checked_products")
        return self.q(x*y)

    def total(self, terms):
        z = Fraction()
        for term in terms:
            z = self.plus(z, term)
        return z

    def product(self, x, y):
        need(len(x) == len(y), "INDEPENDENT_DOT_DIMENSION")
        return self.total(self.times(a, b) for a, b in zip(x, y))

def validate_problem(rows, check):
    need(type(rows) is tuple and len(rows) == 409, "COMPLETE_379_PLUS_30_ROWS")
    names = set()
    for i, row in enumerate(rows):
        need(type(row) is dict and set(row) == {"name", "constant", "coefficients", "origin"},
             "INDEPENDENT_ROW_SCHEMA")
        name = row["name"]
        need(type(name) is str and 0 < len(name) <= 160 and name not in names, "UNIQUE_NAME")
        names.add(name)
        check.q(row["constant"], True)
        v = row["coefficients"]
        need(type(v) is tuple and len(v) == 13, "EXACT_13_COEFFICIENTS")
        for x in v:
            check.q(x, True)
        need(v[-1] == (0 if i < 379 else -1), "DELTA_COLUMN_IDENTITY")
        need(type(row["origin"]) is dict, "INDEPENDENT_ORIGIN")
    return rows

def check_primal(rows, point, check):
    validate_problem(rows, check)
    need(type(point) is tuple and len(point) == 13, "EXACT_13_POINT")
    for x in point:
        check.q(x)
    values = tuple(check.plus(row["constant"], check.product(row["coefficients"], point))
                   for row in rows)
    need(all(s >= 0 for s in values), "ALL_409_PRIMAL_SLACKS")
    check.mark("all_row_slacks_checked", 409)
    return values

def check_result(rows, proposal, check):
    need(type(proposal) is dict and proposal.get("status") in
         ("OPTIMUM_PROPOSED", "INCOMPLETE_CYCLE", "INCOMPLETE_ITERATION_LIMIT"),
         "ONLY_BOUNDED_LP_RETURN")
    point = proposal.get("point")
    slack = check_primal(rows, point, check)
    base = {"schema": "hepta.train30.independent-lp-check.v1", "point": point,
            "all_slacks": slack, "primal_lower_bound": point[-1],
            "optimality_verified": False, "dual_upper_bound": None,
            "actual_backend_qualified": False, "F32_materialized": False,
            "quality_or_NDU_claimed": False}
    if proposal["status"] != "OPTIMUM_PROPOSED":
        need(proposal.get("dual") == (), "NO_DUAL_IN_INCOMPLETE_RETURN")
        return dict(base, status=proposal["status"], counts=dict(check.counts))
    sparse = proposal.get("dual")
    need(type(sparse) is tuple and len(sparse) <= 13, "SPARSE_DUAL_AT_MOST_13")
    multipliers = [Fraction() for _ in rows]
    used = set()
    for pair in sparse:
        need(type(pair) is tuple and len(pair) == 2, "DUAL_PAIR")
        index, value = pair
        need(type(index) is int and 0 <= index < len(rows) and index not in used,
             "DUAL_INDEX_EXACT_INT_UNIQUE_IN_RANGE")
        used.add(index); check.q(value)
        need(value >= 0, "NONNEGATIVE_DUAL")
        multipliers[index] = value
    complementary = tuple(check.times(v, s) for v, s in zip(multipliers, slack))
    need(all(x == 0 for x in complementary), "ALL_ROW_COMPLEMENTARITY")
    check.mark("complementarity_rows_checked", 409)
    stationarity = tuple(check.plus(Fraction(int(j == 12)),
        check.total(check.times(multipliers[i], row["coefficients"][j])
                    for i, row in enumerate(rows))) for j in range(13))
    need(all(x == 0 for x in stationarity), "EXACT_LP_STATIONARITY_SIGN")
    need(check.total(multipliers[379:]) == 1, "TRUTH_DUAL_NORMALIZATION")
    upper = check.total(check.times(v, row["constant"]) for v, row in zip(multipliers, rows))
    need(upper == point[-1], "EXACT_PRIMAL_DUAL_IDENTITY")
    support = tuple({"index": i, "name": rows[i]["name"],
                      "origin": rows[i]["origin"], "multiplier": v}
                    for i, v in enumerate(multipliers) if v > 0)
    return dict(base, status="EXACT_LP_OPTIMUM_VERIFIED", optimality_verified=True,
                dual_upper_bound=upper, positive_dual_support=support,
                support_is_minimal_conflict=False, maximum_correct_subset_solved=False,
                counts=dict(check.counts))

def interpret(kind, checked):
    need(kind in ("IDEAL", "SUFFICIENT_FP64_CONDITIONAL", "NECESSARY_FP64_CONDITIONAL"),
         "FROZEN_THREE_MODELS")
    v = checked["primal_lower_bound"]
    exact = checked["optimality_verified"]
    upper = checked["dual_upper_bound"]
    return {
        "kind": kind, "verified_continuous_feasible_positive_margin": v > 0,
        "strict_margin_in_supplied_model_impossible": exact and upper <= 0,
        "all_correct_necessary_closure_impossible_conditional":
            kind == "NECESSARY_FP64_CONDITIONAL" and exact and upper < 0,
        "actual_joint_correctness_impossible": None,
        "actual_backend_qualified": False,
        "zero_boundary_remains_unknown": exact and upper == 0,
        "negative_label_zero_score_is_correct": True,
        "positive_label_zero_score_is_incorrect": True,
        "F32_candidate_found": False, "global_NDU_or_generalization_conclusion": False}
