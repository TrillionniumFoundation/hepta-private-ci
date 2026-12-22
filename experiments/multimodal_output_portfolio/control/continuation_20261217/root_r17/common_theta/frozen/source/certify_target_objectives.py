"""Exact certificates for two terminal target LPs and one analytic zero control.

P_arm = max v_arm dot c, A c >= d, ||c||_1 <= 1.
Every d is the original signed kappa-Q(thetaF), not max(0,kappa-Q).
No elastic t is present. Any z>=0 gives UB=||v+A^T z||inf-z dot d.
There is no sum(z)<=1 restriction.

This module accepts represented saved F64 A/v/coefficients/marginals. It does
not certify that A/v are derivatives, that a numerical LP solved the original
matrix, or that a hard codec candidate is feasible or improves any objective.
"""
from fractions import Fraction
import math
import struct

ARMS = ("mean", "ndu", "resource")
LAWS = ("continuous_q", "fine64_q", "legacy_hamilton16")
MAX_PRODUCTS = 28368
MAX_BITS = 1048576


def need(condition, explanation):
    if not condition:
        raise ValueError(explanation)


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def read_pair(token):
    need(isinstance(token, (list, tuple)) and len(token) == 2
         and all(isinstance(x, str) and len(x) <= 4096 for x in token),
         "bounded rational pair")
    n, d = int(token[0]), int(token[1])
    need(d > 0 and str(n) == token[0] and str(d) == token[1], "canonical rational integers")
    return Fraction(n, d)


def f64(token):
    need(isinstance(token, str) and len(token) <= 32, "bounded F64 hex token")
    value = float.fromhex(token)
    need(math.isfinite(value) and value.hex() == token, "canonical finite F64 value")
    return value, Fraction.from_float(value)


def power2(exponent):
    need(type(exponent) is int and -2097 <= exponent <= 2097, "bounded exact power of two")
    return Fraction(1 << exponent) if exponent >= 0 else Fraction(1, 1 << -exponent)


class ExactWork:
    def __init__(self, check):
        self.products = 0
        self.check = check

    def bounded(self, value):
        need(max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= MAX_BITS,
             "exact value bit budget")
        return value

    def mul(self, left, right):
        self.products += 1
        need(self.products <= MAX_PRODUCTS, "fixed exact product budget")
        if self.products % 48 == 0:
            self.check()
        return self.bounded(left * right)

    def dot(self, left, right):
        need(len(left) == len(right), "equal exact dot lengths")
        answer = Fraction(0)
        for x, y in zip(left, right):
            answer = self.bounded(answer + self.mul(x, y))
        return answer


def certify_three(data, check=lambda: None):
    """Fixed 96x48, three objectives and exactly 28,368 rational products.

    Numerical adapter convention, if present:
      minimize -v/omega on c=cplus-cminus;
      quality inequalities -A/s_i <= -dbar_i/s_i.
    For its nonpositive quality marginal y_i, use
      z_i = omega * max(0,-y_i) / s_i.
    The L1 marginal and other marginals are not needed for this weak bound.
    """
    check()
    need(data["schema"] == "terminal-common-theta-target-linear-system.v1",
         "explicit terminal target schema; old proxy systems are rejected")
    need(data["terminal_collection_sha256"] ==
         "94ee7c47cd9367c0dcbc4841b3691aa79b00dfadd9bcf7c15a49b463d67dd515"
         and data["policy_frozen_to_thetaF"] is True
         and data["update_free_words"] == 535088
         and data["legacy_quality_family"] == "legacy_fixed_mass_terminal"
         and data["fine64_rows_are_continuous_proposals_only"] is True
         and data["actual_96_counts_membership_gates_required"] is True,
         "fixed new gradient provenance and unchanged actual gates")
    need(data["elastic_variable_present"] is False
         and data["global_objective_average_divisor"] == 8
         and data["quality_rows_averaged"] is False, "target and averaging semantics")
    need(isinstance(data["seed_checkpoint_sha256"], str)
         and len(data["seed_checkpoint_sha256"]) == 64, "bound seed identity")
    rows, matrix = data["quality_rows"], data["matrix_f64"]
    need(len(rows) == len(matrix) == 96 and all(len(row) == 48 for row in matrix),
         "complete original rows and common columns")
    A = tuple(tuple(f64(x)[1] for x in row) for row in matrix)
    d, dbar = [], []
    for index, row in enumerate(rows):
        law = LAWS[index//32]
        context, mode = divmod(index%32, 4)
        need((row["law"], row["context"], row["mode"]) == (law, context, mode),
             "all original quality row identities")
        exact = read_pair(row["signed_deficit"])
        numeric, upper = f64(row["upper_deficit_f64"])
        need(-1 <= exact <= 0 and upper >= exact, "same feasible seed and signed RHS")
        predecessor = math.nextafter(numeric, -math.inf)
        need(not math.isfinite(predecessor) or Fraction.from_float(predecessor) < exact,
             "least upper F64 signed deficit")
        if mode == 0:
            need(exact == 0 and all(x == 0 for x in A[index]), "protected exact-text row")
        d.append(exact)
        dbar.append(upper)
    need(all(A[i] == A[32+i] for i in range(32)),
         "fine64 uses a continuous proposal only; distinct exact anchors and actual gate required")
    row_exponents = data["row_divisor_exponents"]
    need(len(row_exponents) == 96
         and all(type(x) is int and -1074 <= x <= 1023 for x in row_exponents),
         "common positive dyadic row divisors")
    cases = data["arms"]
    need([case["arm"] for case in cases] == list(ARMS), "all three fixed objectives")
    work = ExactWork(check)
    results = []
    for case in cases:
        check()
        objective = tuple(f64(x)[1] for x in case["objective_f64"])
        need(len(objective) == 48, "all objective contractions")
        exponent = case["objective_divisor_exponent"]
        need(type(exponent) is int and -1074 <= exponent <= 1023,
             "finite positive dyadic objective divisor")
        available = case["candidate_available"]
        need(type(available) is bool, "actual candidate availability")
        if available:
            encoded = case["coefficient_f64le_hex"]
            need(isinstance(encoded, str) and len(encoded) == 768, "48 coefficient words")
            raw = bytes.fromhex(encoded)
            numbers = [v[0] for v in struct.iter_unpack("<d", raw)]
            need(all(math.isfinite(v) for v in numbers), "finite complete coefficients")
            coefficients = tuple(Fraction.from_float(v) for v in numbers)
            coefficient_origin = "saved_cleaned_candidate_words"
        else:
            need(case["coefficient_f64le_hex"] is None, "no fabricated candidate words")
            coefficients = (Fraction(0),)*48
            coefficient_origin = ("analytic_zero_resource_control" if case["arm"] == "resource"
                                  else "explicit_zero_reference_no_solver_candidate")
        if case["arm"] == "resource":
            need(case["analytic_zero_reference"] is True and not available
                 and all(x == 0 for x in objective) and all(x == 0 for x in coefficients)
                 and case["quality_marginal_f64"] is None,
                 "structural zero resource objective; canonical zero reference, no LP")
        else:
            need(case["analytic_zero_reference"] is False, "mean and NDU retain actual solver outcomes")
        l1 = sum((abs(v) for v in coefficients), Fraction(0))
        need(l1 <= 1, "exact represented coefficient L1 without tolerance")
        raw_marginals = case["quality_marginal_f64"]
        dual_available = raw_marginals is not None
        if dual_available:
            need(len(raw_marginals) == 96, "all numeric quality marginals")
            marginals = tuple(f64(x)[1] for x in raw_marginals)
        else:
            marginals = (Fraction(0),)*96
        z = tuple(work.mul(max(Fraction(0), -y), power2(exponent-row_exponents[i]))
                  for i, y in enumerate(marginals))
        contractions = tuple(work.dot(row, coefficients) for row in A)
        residuals = tuple(contractions[i]-d[i] for i in range(96))
        upper_residuals = tuple(contractions[i]-dbar[i] for i in range(96))
        original_feasible = all(v >= 0 for v in residuals)
        upper_feasible = all(v >= 0 for v in upper_residuals)
        gain = work.dot(objective, coefficients)
        atz = tuple(work.dot(tuple(A[i][j] for i in range(96)), z) for j in range(48))
        shifted = tuple(objective[j]+atz[j] for j in range(48))
        bound = work.bounded(max(abs(x) for x in shifted)-work.dot(z, tuple(d)))
        lower = max(Fraction(0), gain) if original_feasible else Fraction(0)
        need(bound >= lower >= 0, "exact weak bound contains certified zero/candidate reference")
        if case["arm"] == "resource":
            need(gain == bound == lower == 0 and original_feasible,
                 "analytic resource optimum is exactly zero in represented model")
        results.append(dict(
            arm=case["arm"], candidate_available=available, coefficient_origin=coefficient_origin,
            coefficient_l1=pair(l1), candidate_gain=pair(gain),
            original_model_feasible=original_feasible, upper_F64_model_feasible=upper_feasible,
            all_original_residuals=[pair(x) for x in residuals],
            all_upper_F64_residuals=[pair(x) for x in upper_residuals],
            dual_available=dual_available, original_unit_z=[pair(x) for x in z],
            z_sum=pair(sum(z, Fraction(0))), z_sum_constraint_applied=False,
            represented_optimum_interval=[pair(lower), pair(bound)],
            gap=pair(bound-lower), exactly_closed=(bound == lower),
            numerical_status_is_exact_optimality=False,
            actual_candidate_feasibility_or_objective_gain_proved=False))
    need(work.products == MAX_PRODUCTS, "complete fixed three-arm rational menu")
    check()
    return dict(schema="terminal-common-theta-target-linear-certificate.v1",
                seed_checkpoint_sha256=data["seed_checkpoint_sha256"],
                rational_products=work.products, arms=results,
                proof_scope="represented common 48-column terminal target model only",
                actual_LP_calls_required=2, analytic_resource_zero_controls=1,
                scientific_solver_model_or_codec_calls=0)
