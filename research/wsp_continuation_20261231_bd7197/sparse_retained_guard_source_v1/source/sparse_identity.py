"""Saved rational identities only. No LP, primal solver, scorer or model import."""
from fractions import Fraction as Q
import re

N = 12
MAX_INPUT_BITS = 2048
MAX_DERIVED_BITS = 65536
MAX_OUTPUT_BITS = 12000
NONNEGATIVE_SUPPORT = (1, 2, 3, 6, 7, 8, 11)
GUARD_SPEC = (
    (27, 24020014, 14, "selected_static_truth", 1),
    (173, 24220062, 190, "dynamic_old_sign", -1),
    (177, 24220066, 194, "dynamic_old_sign", -1),
    (190, 24220079, 207, "dynamic_old_sign", 1),
    (233, 24220122, 250, "dynamic_old_sign", -1),
)
ORIGINAL_SUPPORT = NONNEGATIVE_SUPPORT + tuple(x[0] for x in GUARD_SPEC) + (400,)
ARM_LOCAL = {
    "PAIR_RELEASE375": (1, 2, 3, 6, 7, 8, 11, 27, 171, 175, 188, 229, 396),
    "WRONG22_RELAX357": (1, 2, 3, 6, 7, 8, 11, 27, 169, 171, 182, 217, 378),
}
TRUTH_INDICES = (26,27,42,43,56,57,64,65,68,69,70,71,84,85,88,89,
                 92,93,102,103,108,109,110,111,114,115,116,117,118,119)
DOMAIN_ID = {"bytes": 771029,
             "sha256": "3b075bc9b6d7465d97627c7b191fadef89410ae53649c31b41890a38df74c22e"}
TRUTH_ID = {"bytes": 189963,
            "sha256": "d1a8c70a8602d5ca262b63b427494da912d712a6489dda40513ee9072948de66"}

def need(condition, code):
    if not condition:
        raise ValueError(code)

class Arithmetic:
    def __init__(self, due):
        self.due = due
        self.counts = {"rational_objects_decoded": 0, "wrapped_additions": 0,
                       "wrapped_multiplications": 0, "wrapped_divisions": 0,
                       "wrapped_negations": 0, "bounded_results_checked": 0,
                       "maximum_derived_bits_observed": 0}

    def bounded(self, x):
        self.due()
        need(type(x) is Q, "EXACT_FRACTION_TYPE")
        bits = max(abs(x.numerator).bit_length(), x.denominator.bit_length())
        need(bits <= MAX_DERIVED_BITS, "DERIVED_RATIONAL_BIT_BOUND")
        self.counts["bounded_results_checked"] += 1
        self.counts["maximum_derived_bits_observed"] = max(
            self.counts["maximum_derived_bits_observed"], bits)
        return x

    def q(self, x):
        need(type(x) is dict and set(x) == {"numerator", "denominator"},
             "CANONICAL_RATIONAL_OBJECT")
        ns, ds = x["numerator"], x["denominator"]
        need(type(ns) is str and type(ds) is str and
             len(ns) <= 651 and len(ds) <= 650 and
             re.fullmatch(r"0|-?[1-9][0-9]*", ns) is not None and
             re.fullmatch(r"[1-9][0-9]*", ds) is not None,
             "BOUNDED_DECIMAL_INTEGER_STRINGS")
        n, d = int(ns), int(ds)
        need(max(abs(n).bit_length(), d.bit_length()) <= MAX_INPUT_BITS,
             "INPUT_RATIONAL_BIT_BOUND")
        z = Q(n, d)
        need(z.numerator == n and z.denominator == d, "REDUCED_RATIONAL")
        self.counts["rational_objects_decoded"] += 1
        return self.bounded(z)

    def add(self, a, b):
        self.counts["wrapped_additions"] += 1
        return self.bounded(a + b)

    def mul(self, a, b):
        self.counts["wrapped_multiplications"] += 1
        return self.bounded(a * b)

    def div(self, a, b):
        need(b != 0, "NONZERO_DIVISOR")
        self.counts["wrapped_divisions"] += 1
        return self.bounded(a / b)

    def neg(self, a):
        self.counts["wrapped_negations"] += 1
        return self.bounded(-a)

    def total(self, xs):
        z = Q()
        for x in xs:
            z = self.add(z, x)
        return z

def encoded(x):
    need(type(x) is Q and max(abs(x.numerator).bit_length(),
         x.denominator.bit_length()) <= MAX_OUTPUT_BITS, "OUTPUT_RATIONAL_BIT_BOUND")
    return {"denominator": str(x.denominator), "numerator": str(x.numerator)}

def encoded_list(xs):
    return [encoded(x) for x in xs]

def guard_origin(spec):
    _, ident, index, role, sign = spec
    return {"kind": "ORIGINAL_PROTECTED_TRAIN_ROW", "row_id": ident,
            "original_index": index, "role": role, "sign": sign}

def verify(documents, emit, due):
    """Three already byte-bound JSON values. emit persists before mathematical gates."""
    a = Arithmetic(due)
    saved = documents["COUNTERFACTUAL_RESULT.private.json"]
    domain = documents["SPARSE_DOMAIN_PROJECTION.private.json"]
    truth = documents["UNPROTECTED_TRUTH_ROWS.private.json"]
    need(type(saved) is dict and saved.get("schema") == "hepta.train30.mirror-release.result.v1"
         and saved.get("execution_id") ==
         "wsp-bd719729-train30-wrong-guard-margin-counterfactual-v2",
         "SAVED_V2_RESULT_IDENTITY")
    need(saved.get("all_two_exact_optima_verified") is True and
         saved.get("actual_backend_qualified") is False and
         saved.get("unchanged_truth_rows") == 30 and
         saved.get("parent_budget") == 4, "SAVED_RESULT_SCOPE")
    need(saved["original_input_identities"]["domain"] == DOMAIN_ID and
         saved["original_input_identities"]["truth"] == TRUTH_ID, "SAVED_INPUT_IDENTITY")
    need(type(domain) is dict and domain.get("schema") ==
         "hepta.two-release-sparse-domain-projection.v1" and
         domain.get("original_domain") == DOMAIN_ID, "SPARSE_DOMAIN_PROVENANCE")
    need(type(saved.get("results")) is dict and set(saved["results"]) == set(ARM_LOCAL),
         "EXACT_TWO_ARMS")
    supports = []
    for arm, local in ARM_LOCAL.items():
        result = saved["results"][arm]
        need(result.get("status") == "EXACT_LP_OPTIMUM_VERIFIED" and
             result.get("negative_original_indices") == [157,158,215,216],
             "SAVED_ARM_STATUS")
        support = result.get("positive_dual_support")
        need(type(support) is list and len(support) == 13, "THIRTEEN_SUPPORT_ROWS")
        clean = []
        for item, expected_index, original in zip(support, local, ORIGINAL_SUPPORT):
            need(type(item) is dict and set(item) ==
                 {"index","original_index","name","origin","multiplier"} and
                 type(item["index"]) is int and item["index"] == expected_index and
                 type(item["original_index"]) is int and item["original_index"] == original,
                 "EXACT_SUPPORT_INDEX_MAP")
            clean.append({k:v for k,v in item.items() if k != "index"})
        need(result["dual_upper_bound"] == result["primal_lower_bound"],
             "SAVED_PRIMAL_DUAL_LITERAL_EQUALITY")
        supports.append(clean)
    need(supports[0] == supports[1] and
         saved["results"]["PAIR_RELEASE375"]["dual_upper_bound"] ==
         saved["results"]["WRONG22_RELAX357"]["dual_upper_bound"],
         "COMMON_SAVED_DUAL_LITERAL_EQUALITY")
    support = supports[0]
    need(support[-1]["name"] == "truth_24020109" and
         support[-1]["origin"] == {"kind":"UNPROTECTED_TRAIN_TRUTH","label":-1,
          "model":"IDEAL","original_index":109,"row_id":24020109} and
         support[-1]["multiplier"] == {"denominator":"1","numerator":"1"},
         "ONE_TRUTH109_MULTIPLIER")
    upper = a.q(saved["results"]["PAIR_RELEASE375"]["dual_upper_bound"])
    need(upper < 0, "SAVED_UPPER_STRICTLY_NEGATIVE")
    emit("SAVED_STRUCTURE", {"both_arms_same_support_and_upper":True,
         "support_original_indices":list(ORIGINAL_SUPPORT), "truth_multiplier_one":True,
         "full_primal_KKT_recomputed":False})

    nonnegative = domain.get("all_original_nonnegative_rows")
    need(type(nonnegative) is list and len(nonnegative) == N, "ALL_TWELVE_NONNEGATIVE_ROWS")
    for j, row in enumerate(nonnegative):
        need(type(row) is dict and set(row) == {"coefficients","constant","name","origin"}
             and row["name"] == "a_nonnegative_"+str(j) and
             row["origin"] == {"kind":"NONNEGATIVE_PRIMARY_TYPE","coordinate":j},
             "ORIGINAL_NONNEGATIVE_METADATA")
        need(type(row["coefficients"]) is list and len(row["coefficients"]) == N,
             "NONNEGATIVE_ROW_DIMENSION")
        c = a.q(row["constant"])
        v = [a.q(x) for x in row["coefficients"]]
        need(c == 0 and v == [Q(int(k == j)) for k in range(N)],
             "ORIGINAL_NONNEGATIVE_UNIT_ROW")
    eta = {}
    for item, j in zip(support[:7], NONNEGATIVE_SUPPORT):
        need(item["name"] == "a_nonnegative_"+str(j) and
             item["origin"] == {"kind":"NONNEGATIVE_PRIMARY_TYPE","coordinate":j},
             "SUPPORTED_NONNEGATIVE_METADATA")
        eta[j] = a.q(item["multiplier"])
        need(eta[j] > 0, "STRICTLY_POSITIVE_NONNEGATIVE_MULTIPLIER")
    rows = domain.get("rows")
    need(type(rows) is list and len(rows) == 5, "EXACT_FIVE_GUARDS")
    guards, weights = [], []
    for row, spec, item in zip(rows, GUARD_SPEC, support[7:12]):
        original, ident, _, _, _ = spec
        need(type(row) is dict and set(row) ==
             {"original_index","coefficients","constant","name","origin"} and
             type(row["original_index"]) is int and row["original_index"] == original and
             row["name"] == "protected_"+str(ident) and row["origin"] == guard_origin(spec),
             "EXACT_GUARD_METADATA")
        need(item["name"] == row["name"] and item["origin"] == row["origin"],
             "DUAL_GUARD_IDENTITY")
        need(type(row["coefficients"]) is list and len(row["coefficients"]) == N,
             "GUARD_ROW_DIMENSION")
        guards.append((a.q(row["constant"]), [a.q(x) for x in row["coefficients"]]))
        weights.append(a.q(item["multiplier"]))
        need(weights[-1] > 0, "STRICTLY_POSITIVE_GUARD_MULTIPLIER")
    need(type(truth) is list and len(truth) == 30 and
         [r.get("original_index") for r in truth] == list(TRUTH_INDICES) and
         [r.get("row_id") for r in truth] == [24020000+i for i in TRUTH_INDICES],
         "UNCHANGED_THIRTY_TRUTH_ID_MAP")
    selected = {}
    for index, label in ((108,1),(109,-1)):
        row = truth[TRUTH_INDICES.index(index)]
        need(type(row.get("label")) is int and row["label"] == label and
             type(row.get("linear")) is list and len(row["linear"]) == N,
             "TWO_FIXED_TRUTH_ROWS")
        signed_bias = a.mul(Q(label), a.q(row["bias"]))
        signed_linear = [a.mul(Q(label), a.q(x)) for x in row["linear"]]
        selected[index] = (signed_bias, signed_linear)
    need(type(domain.get("cost")) is list and len(domain["cost"]) == N,
         "TWELVE_ORIGINAL_COSTS")
    costs = [a.q(x) for x in domain["cost"]]
    old_cost = a.q(domain["old_cost"])
    budget = a.add(Q(4), a.neg(old_cost))
    need(all(x > 0 for x in costs) and old_cost >= 0 and budget >= 0,
         "POSITIVE_COSTS_AND_AVAILABLE_BUDGET")
    emit("BOUND_INPUTS", {"original_nonnegative_rows_exactly_checked":12,
         "guard_rows_decoded":5, "mathematically_used_truth_indices":[108,109],
         "complete_truth_JSON_rows":30, "old_cost":encoded(old_cost),
         "posterior_budget":encoded(budget), "costs":encoded_list(costs),
         "support_eta":[{"coordinate":j,"value":encoded(eta[j])} for j in NONNEGATIVE_SUPPORT],
         "support_lambda":[{"original_index":s[0],"row_id":s[1],"value":encoded(w)}
                           for s,w in zip(GUARD_SPEC,weights)]})
    bias, linear = selected[109]
    coordinate_records, residuals = [], []
    for j in range(N):
        products = [a.mul(w, row[1][j]) for w,row in zip(weights,guards)]
        eta_j = eta.get(j, Q())
        residual = a.total([linear[j]] + products + [eta_j])
        residuals.append(residual)
        coordinate_records.append({"coordinate":j, "truth109":encoded(linear[j]),
            "weighted_guard_terms":encoded_list(products), "eta":encoded(eta_j),
            "residual":encoded(residual)})
    constant_products = [a.mul(w,row[0]) for w,row in zip(weights,guards)]
    constant = a.total([bias] + constant_products)
    constant_residual = a.add(constant, a.neg(upper))
    identity = {"coordinates":coordinate_records, "truth109_bias":encoded(bias),
                "weighted_guard_constants":encoded_list(constant_products),
                "constant_sum":encoded(constant), "saved_upper":encoded(upper),
                "constant_residual":encoded(constant_residual),
                "zero_coefficient_count":sum(x == 0 for x in residuals),
                "constant_matches_saved_upper":constant_residual == 0}
    emit("WEIGHTED_IDENTITY", identity)
    need(all(x == 0 for x in residuals) and constant_residual == 0,
         "SPARSE_WEIGHTED_IDENTITY_MISMATCH")
    bias108, linear108 = selected[108]
    difference_constant = a.add(bias108, a.neg(bias))
    difference = [a.add(x,a.neg(y)) for x,y in zip(linear108,linear)]
    ratios = [a.div(d,w) for d,w in zip(difference,costs)]
    maximum = max([Q()] + ratios)
    transfer_addition = a.add(difference_constant, a.mul(budget,maximum))
    upper108 = a.add(upper,transfer_addition)
    mirror = {"difference_constant":encoded(difference_constant),
              "difference_linear":encoded_list(difference),
              "difference_over_cost":encoded_list(ratios),
              "nonnegative_budget_support_max":encoded(maximum),
              "maximizing_coordinates":[j for j,x in enumerate(ratios) if x == maximum],
              "zero_allocation_also_maximizes":maximum == 0,
              "transfer_addition":encoded(transfer_addition),
              "ideal_truth108_upper":encoded(upper108),
              "strictly_negative":upper108 < 0,
              "uses_original_nonnegative_parent_budget":True}
    emit("NEAR_MIRROR_TRANSFER", mirror)
    negative_cost_ratios = {j:a.div(eta[j],costs[j]) for j in NONNEGATIVE_SUPPORT}
    cone_max = max(negative_cost_ratios.values())
    need(cone_max > 0, "POSITIVE_CONE_SUPPORT")
    signed_upper = a.add(upper,a.mul(budget,cone_max))
    min_negative_cost = a.div(a.neg(upper),cone_max)
    signed = {"supported_coordinates":list(NONNEGATIVE_SUPPORT),
              "eta_over_cost":[{"coordinate":j,"value":encoded(negative_cost_ratios[j])}
                               for j in NONNEGATIVE_SUPPORT],
              "maximum_eta_over_cost":encoded(cone_max),
              "maximizing_coordinates":[j for j in NONNEGATIVE_SUPPORT
                                       if negative_cost_ratios[j] == cone_max],
              "minimum_supported_negative_L1_cost_for_margin_at_least_zero":
                  encoded(min_negative_cost),
              "budget_available":encoded(budget),
              "signed12_absolute_budget_upper":encoded(signed_upper),
              "strictly_negative":signed_upper < 0,
              "interpretation":("SIGNED12_EXCLUDED_BY_THIS_BOUND" if signed_upper < 0
                                else "NOT_EXCLUDED_FEASIBILITY_UNKNOWN"),
              "requires_true_absolute_cost_and_signed_guard_formula":True,
              "signed_model_solved":False}
    emit("SIGNED_CONE_NECESSARY_BOUND", signed)
    need(a.counts["rational_objects_decoded"] == 273, "EXACT_DECODE_COUNT")
    result = {"schema":"hepta.train30.post-release-sparse-check.result.v1",
              "weighted_identity_pass":True, "ideal_truth109_upper":encoded(upper),
              "ideal_truth109_strict_exclusion":True,
              "budget_enlargement_alone_cannot_remove_truth109_exclusion":True,
              "near_mirror":mirror, "signed_cone":signed,
              "support_is_IIS_or_individually_necessary":False,
              "actual_backend_qualified":False, "actual_binary64_exclusion":None,
              "F32_realizability_evaluated":False, "full_trajectory_NDU_evaluated":False,
              "counts":dict(a.counts, complete_saved_arm_supports_checked=2,
                           common_weighted_identities_checked=1,
                           linear_coordinates_checked=12, constant_identities_checked=1,
                           original_nonnegative_rows_checked=12, saved_guard_rows_checked=5,
                           saved_truth_rows_used=2, new_LP_calls=0, primal_KKT_rechecks=0,
                           model_calls=0, score_calls=0, gradient_calls=0, RNG_calls=0,
                           new_labels=0, candidates_created=0)}
    return result
