"""Exact certificates for four-reference strict margin; no solver or model calls."""
from fractions import Fraction as F
import time

DIM, ROWS, FRACTION_BITS, PROOF_CHECK_CAP = 64, 4, 16384, 20000
LABELS = ("root_CE", "quality", "negative_pixel_error", "negative_MAC")


def need(ok, name):
    if not ok:
        raise ValueError(name)


def scalar(value):
    need(type(value) is F, "Fraction_required")
    bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
    need(bits <= FRACTION_BITS, "fraction_bit_cap")
    return value


class ProofArithmetic:
    """Independent proof checks; not part of the 700m simplex operation counter."""
    def __init__(self):
        self.attempted = self.returned = self.largest_bits = 0

    def checked(self, value):
        need(self.attempted < PROOF_CHECK_CAP, "proof_fraction_check_cap")
        self.attempted += 1
        need(type(value) is F, "Fraction_required")
        self.largest_bits = max(self.largest_bits,
            abs(value.numerator).bit_length(), value.denominator.bit_length())
        scalar(value)
        self.returned += 1
        return value

    def add(self, a, b):
        return self.checked(a + b)

    def mul(self, a, b):
        return self.checked(a * b)

    def div(self, a, b):
        return self.checked(a / b)

    def total(self, values):
        answer = self.checked(F(0))
        for value in values:
            answer = self.add(answer, value)
        return answer

    def report(self):
        return {"checked_attempted": self.attempted, "checked_returned": self.returned,
                "maximum_fraction_bits": self.largest_bits, "fraction_bit_cap": FRACTION_BITS,
                "checked_value_cap": PROOF_CHECK_CAP,
                "scope": "Proof input/derived Fraction checks; not all CPU or simplex operations."}


def record(value):
    scalar(value)
    return {"numerator_hex": hex(value.numerator), "denominator_hex": hex(value.denominator)}


def vector(values, work=None):
    need(type(values) in (list, tuple) and len(values) == DIM, "64_vector")
    return tuple((work.checked(x) if work is not None else scalar(x)) for x in values)


def rows(g0, g1, g2, cost, work=None):
    checked = tuple(vector(x, work) for x in (g0, g1, g2, cost))
    negative = tuple((work.checked(-x) if work is not None else scalar(-x)) for x in checked[3])
    return checked[:3] + (negative,)


def dot(left, right, work):
    return work.total(work.mul(a, b) for a, b in zip(left, right, strict=True))


def normalized(original, work):
    need(len(original) == ROWS, "four_reference_rows")
    values = tuple(vector(row, work) for row in original)
    norms = tuple(work.total(work.checked(abs(x)) for x in row) for row in values)
    zeros = tuple(i for i, value in enumerate(norms) if value == 0)
    if zeros:
        return norms, None, zeros
    return norms, tuple(tuple(work.div(x, norm) for x in row)
                        for row, norm in zip(values, norms, strict=True)), zeros


def zero_row_certificate(original, work):
    norms, _, zeros = normalized(original, work)
    need(bool(zeros), "actual_zero_reference_row")
    return {"kind": "zero_reference_row", "indices": list(zeros),
            "labels": [LABELS[i] for i in zeros],
            "row_l1_norms": [record(x) for x in norms],
            "status": "no_common_strict_reference_direction",
            "maxmin_LP_solved": False,
            "scope": "Only simultaneous strict first-order improvement of all four saved references."}


def certificate(original, u, kappa, weights, work):
    """Recompute every constraint independently of the simplex dictionary."""
    norms, normal, zeros = normalized(original, work)
    need(not zeros, "zero_rows_require_separate_certificate")
    point, kappa = vector(u, work), work.checked(kappa)
    need(0 <= kappa <= 1, "bounded_nonnegative_kappa")
    need(type(weights) in (list, tuple) and len(weights) == ROWS, "four_dual_weights")
    weights = tuple(work.checked(x) for x in weights)
    need(all(x >= 0 for x in weights), "nonnegative_dual_Fractions")
    need(work.total(weights) == 1, "dual_simplex_sum_exact")
    need(all(work.checked(abs(x)) <= 1 for x in point), "primal_box_exact")
    products = tuple(dot(row, point, work) for row in normal)
    need(all(value >= kappa for value in products), "all_four_primal_margins")
    combined = tuple(work.total(work.mul(weights[i], normal[i][j]) for i in range(ROWS))
                     for j in range(DIM))
    bound = work.total(work.checked(abs(x)) for x in combined)
    need(kappa == bound, "exact_primal_dual_equality")
    status = ("positive_reference_margin" if kappa > 0
              else "no_common_strict_reference_direction")
    if kappa == 0:
        need(all(x == 0 for x in combined), "zero_convex_hull_certificate")
    direction = tuple(work.div(x, F(16)) for x in point)
    return {"kind": "exact_maxmin_primal_dual", "status": status,
            "row_labels": list(LABELS), "row_l1_norms": [record(x) for x in norms],
            "primal_u": [record(x) for x in point], "kappa": record(kappa),
            "primal_normalized_products": [record(x) for x in products],
            "dual_weights": [record(x) for x in weights],
            "dual_combined": [record(x) for x in combined],
            "dual_bound": record(bound), "primal_dual_equal": True,
            "direction_radius": record(F(1, 16)), "direction": [record(x) for x in direction],
            "scope": "Saved smooth references only; no F64 candidate or q+ endpoint guarantee."}


def parse_record(value, work):
    need(type(value) is dict and set(value) == {"numerator_hex", "denominator_hex"},
         "exact_fraction_record_fields")
    numerator, denominator = value["numerator_hex"], value["denominator_hex"]
    need(type(numerator) is str and type(denominator) is str
         and len(numerator) <= 4100 and len(denominator) <= 4100, "bounded_hex_record")
    n, d = int(numerator, 16), int(denominator, 16)
    need(d > 0 and max(abs(n).bit_length(), d.bit_length()) <= FRACTION_BITS, "fraction_input_bit_cap")
    result = work.checked(F(n, d))
    need(record(result) == value, "canonical_reduced_fraction_record")
    return result



def identical(left, right):
    """JSON value equality must also preserve bool/int and list/dict types."""
    if type(left) is not type(right):
        return False
    if type(left) is dict:
        return set(left) == set(right) and all(identical(left[k], right[k]) for k in left)
    if type(left) in (list, tuple):
        return len(left) == len(right) and all(identical(a, b) for a, b in zip(left, right))
    return left == right

def verify_saved(g0, g1, g2, cost, proof, observation):
    """Caller binds source/owner separately; retain this fresh independent observation."""
    need(type(observation) is dict and not observation, "fresh_verifier_observation")
    work = ProofArithmetic()
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    try:
        original = rows(g0, g1, g2, cost, work)
        need(type(proof) is dict, "proof_object")
        if proof.get("kind") == "zero_reference_row":
            expected = zero_row_certificate(original, work)
        else:
            need(proof.get("kind") == "exact_maxmin_primal_dual", "known_certificate_kind")
            need(type(proof.get("primal_u")) is list and len(proof["primal_u"]) == DIM
                 and type(proof.get("dual_weights")) is list and len(proof["dual_weights"]) == ROWS,
                 "bounded_saved_vectors")
            expected = certificate(original,
                tuple(parse_record(x, work) for x in proof["primal_u"]),
                parse_record(proof["kappa"], work),
                tuple(parse_record(x, work) for x in proof["dual_weights"]), work)
        need(identical(proof, expected), "complete_saved_certificate_exact_type_and_value")
        observation.update(complete=True, status=expected["status"])
        return expected["status"]
    except BaseException as error:
        observation.update(complete=False, status="unresolved_incomplete",
            failure={"type": type(error).__name__, "message": str(error)})
        raise
    finally:
        observation.update(fraction_checks=work.report(), wall_ns=time.perf_counter_ns()-wall,
                           cpu_ns=time.process_time_ns()-cpu)
