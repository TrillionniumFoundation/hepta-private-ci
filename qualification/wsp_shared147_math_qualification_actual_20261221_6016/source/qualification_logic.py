"""Only new synthetic math qualification; no real-world compiler admission."""
from collections import Counter
from planning_contracts import HalfLine, RankInterval
import f32_direct_projection as projection
import shared147_inverse as shared
from literal_cases import OTHER_IDS, PROJECTION_IDS, projection_cases

ONE64 = 0x3ff0000000000000
NEG_ONE64 = 0xbff0000000000000
NEG_2_POW54 = 0xbc90000000000000
NEG_ZERO64 = 0x8000000000000000


def need(condition, message):
    if not condition:
        raise AssertionError(message)


def interval_pair(interval):
    return None if interval.empty else (interval.lower, interval.upper)


class Ledger:
    def __init__(self, check_budget):
        self.counts = Counter()
        self.total = 0
        self.check_budget = check_budget

    def check(self):
        self.check_budget()

    def hit(self, operation, amount=1):
        self.check()
        need(type(amount) is int and amount >= 0, "nonnegative declared count")
        need(self.total + amount <= 10000, "fixed high-level operation cap")
        self.total += amount
        self.counts[operation] += amount


def run_new_cases(backend, work, emit_event, observe, check_budget):
    completed, records = [], []
    intent_counts = Counter()

    def begin(name):
        check_budget()
        need(name not in completed, "no repeated completed case")
        emit_event({"kind": "STARTED", "case": name})

    def finish(name, record):
        records.append(dict(record, case=name, passed=True))
        completed.append(name)
        emit_event({"kind": "COMPLETED", "case": name})

    vectors = projection_cases()
    need(tuple(v[0] for v in vectors) == PROJECTION_IDS, "all16 literal vectors in fixed order")
    for name, numerator, denominator, expected in vectors:
        begin(name)
        actual = []
        for function, closed in ((projection.ceil_rank, True), (projection.ceil_rank, False),
                                 (projection.floor_rank, True), (projection.floor_rank, False)):
            intent_counts["direct_endpoint_query_intents"] += 1
            actual.append(function(numerator, denominator, closed, work))
            intent_counts["direct_endpoint_queries_completed"] += 1
        observe({"case": name, "stage": "endpoint_ranks", "numerator": str(numerator),
                 "denominator": str(denominator), "expected": expected, "actual": tuple(actual)})
        need(tuple(actual) == expected, "independently hand-derived exact F32 endpoint ranks")
        finish(name, {"numerator": str(numerator), "denominator": str(denominator),
                      "expected_ranks": expected, "actual_ranks": tuple(actual)})

    domain = RankInterval(0, 0xfefffffe)
    common_records = []
    for case_number in range(3):
        name = OTHER_IDS[case_number]
        begin(name)
        weights = [0] * 49
        if case_number == 0:
            hidden = [0] * 48
            hidden[7] = ONE64
            threshold = 0
            product_expected = tuple([0] * 48)
            prefix_expected = tuple([0] * 49)
            score_expected = 0
            suffix_expected = tuple([None] + [0] * 48)
            feature_checks = ((7, 1 << 1074, (0x7f7fffff, 0xfefffffe)),
                              (0, 0, (0, 0xfefffffe)))
            bias_expected = (0x7f7fffff, 0xfefffffe)
        elif case_number == 1:
            hidden = [0] * 48
            hidden[47] = NEG_ONE64
            threshold = 1
            product_expected = tuple([0] * 47 + [NEG_ZERO64])
            prefix_expected = tuple([0] * 49)
            score_expected = 0
            suffix_expected = tuple([None] + [1] * 48)
            feature_checks = ((47, -(1 << 1074), (0, 0x7f7ffffe)), (0, 0, None))
            bias_expected = (0x7f800000, 0xfefffffe)
        else:
            hidden = [ONE64] * 48
            weights[0], weights[47], weights[48] = ONE64, NEG_ONE64, ONE64
            threshold = ONE64
            product_expected = tuple([ONE64] + [0] * 46 + [NEG_ONE64])
            prefix_expected = tuple([0] + [ONE64] * 47 + [0])
            score_expected = ONE64
            suffix_expected = tuple([None] + [ONE64] * 47 + [NEG_2_POW54])
            feature_checks = ((0, 1 << 1074, (0xbeffffff, 0xfefffffe)),
                              (47, 1 << 1074, (0x3fffffff, 0xfefffffe)))
            bias_expected = (0xbeffffff, 0xfefffffe)
        intent_counts["synthetic_cache_row_intents"] += 1
        products, prefixes, score = shared._cache_row(tuple(weights), tuple(hidden), backend, work)
        observe({"case": name, "stage": "fixed_cache", "products": products,
                 "prefixes": prefixes, "score": score, "expected_products": product_expected,
                 "expected_prefixes": prefix_expected, "expected_score": score_expected})
        need(products == product_expected and prefixes == prefix_expected and score == score_expected,
             "independent literal fixed-parent product/prefix/score words")
        intent_counts["synthetic_cache_rows_completed"] += 1
        suffix = shared._shared_suffix(threshold, products, weights[48], backend, work)
        observe({"case": name, "stage": "suffix", "actual": suffix, "expected": suffix_expected})
        need(suffix == suffix_expected, "independent literal shared reverse thresholds")
        intent_counts["synthetic_suffix_caches_completed"] += 1
        checks = []
        for feature, units, expected in feature_checks:
            need(backend.signed_units1074(hidden[feature]) == units, "literal hidden integer-grid lift")
            intent_counts["synthetic_feature_inverse_intents"] += 1
            actual, trace = shared._product_winning(domain, feature, prefixes[feature],
                suffix[feature + 1], units, backend, work)
            observe({"case": name, "stage": "feature_inverse", "feature": feature,
                     "expected": expected, "actual": interval_pair(actual), "trace": trace})
            need(interval_pair(actual) == expected, "independent exact feature winning half-line")
            intent_counts["synthetic_feature_inverses_completed"] += 1
            checks.append({"feature": feature, "expected": expected,
                           "actual": interval_pair(actual), "trace": trace})
        intent_counts["synthetic_bias_cut_intents"] += 1
        actual, trace = shared._bias_winning(domain, prefixes[48], threshold, backend, work)
        observe({"case": name, "stage": "bias_cut", "expected": bias_expected,
                 "actual": interval_pair(actual), "trace": trace})
        need(interval_pair(actual) == bias_expected, "independent direct bias half-line")
        intent_counts["synthetic_bias_cuts_completed"] += 1
        record = {"synthetic_case_number": case_number, "weights49_words": tuple(weights),
                  "hidden48_words": tuple(hidden), "threshold_word": threshold,
                  "products": products, "prefixes": prefixes, "score": score,
                  "suffix_thresholds": suffix, "feature_checks": checks,
                  "bias_expected": bias_expected, "bias_actual": interval_pair(actual),
                  "bias_trace": trace}
        common_records.append(record)
        finish(name, record)

    name = OTHER_IDS[3]
    begin(name)
    bounded_domain = RankInterval(0x3fffffff, 0xbeffffff)
    winning = projection.project(HalfLine("GE", 0, 1, False), bounded_domain, work)
    losing = projection.halfline_complement(bounded_domain, winning)
    observe({"case": name, "stage": "clipped_halfline", "winning": interval_pair(winning),
             "losing": interval_pair(losing), "expected_winning": (0x7f800000, 0xbeffffff),
             "expected_losing": (0x3fffffff, 0x7f7fffff)})
    need(interval_pair(winning) == (0x7f800000, 0xbeffffff), "clipped strictly positive half-line")
    need(interval_pair(losing) == (0x3fffffff, 0x7f7fffff), "numeric-zero-inclusive complement")
    specifications = (((1, 2), (0x3fffffff, 0xbeffffff)), ((0,), None),
                      ((2,), (0x7f800000, 0xbeffffff)), ((1,), (0x3fffffff, 0x7f7fffff)))
    membership = []
    for allowed, expected in specifications:
        actual = shared._allowed_interval(bounded_domain, winning, losing, allowed, 2, 1)
        observe({"case": name, "stage": "membership", "allowed": allowed,
                 "expected": expected, "actual": interval_pair(actual)})
        need(interval_pair(actual) == expected, "all four independent membership truth-table outcomes")
        membership.append({"allowed": allowed, "expected": expected, "actual": interval_pair(actual)})
        intent_counts["synthetic_membership_checks"] += 1
    full_complement = projection.halfline_complement(bounded_domain, bounded_domain)
    empty_complement = projection.halfline_complement(bounded_domain, RankInterval(1, 0))
    observe({"case": name, "stage": "full_empty_complements", "full": interval_pair(full_complement),
             "empty": interval_pair(empty_complement), "expected_full": None,
             "expected_empty": (0x3fffffff, 0xbeffffff)})
    need(full_complement.empty, "complement of the whole declared domain")
    need(empty_complement == bounded_domain, "complement of the empty half-line")
    finish(name, {"winning": interval_pair(winning), "losing": interval_pair(losing),
                  "membership": membership, "full_empty_complement_checks": 2})

    name = OTHER_IDS[4]
    begin(name)
    rejections = []
    for label, numerator, denominator in (("denominator_zero", 1, 0),
            ("denominator_above_inclusive_bound", 1, (1 << 1075) + 1),
            ("numerator_above_bit_bound", 1 << 1617, 1)):
        intent_counts["invalid_bound_query_intents"] += 1
        try:
            returned = projection.ceil_rank(numerator, denominator, True, work)
        except ValueError as error:
            observe({"case": name, "stage": label, "expected": "ValueError",
                     "actual": type(error).__name__, "message": str(error)})
            rejections.append({"case": label, "exception_type": type(error).__name__,
                               "message": str(error)})
            intent_counts["invalid_bound_rejections_completed"] += 1
        else:
            observe({"case": name, "stage": label, "expected": "ValueError",
                     "actual_unexpected_return": returned})
            raise AssertionError("invalid bounded input was accepted")
    finish(name, {"expected_rejections": 3, "actual_rejections": rejections})

    expected_intents = {"direct_endpoint_query_intents": 64, "direct_endpoint_queries_completed": 64,
        "synthetic_cache_row_intents": 3, "synthetic_cache_rows_completed": 3,
        "synthetic_suffix_caches_completed": 3, "synthetic_feature_inverse_intents": 6,
        "synthetic_feature_inverses_completed": 6, "synthetic_bias_cut_intents": 3,
        "synthetic_bias_cuts_completed": 3, "synthetic_membership_checks": 4,
        "invalid_bound_query_intents": 3, "invalid_bound_rejections_completed": 3}
    need(dict(intent_counts) == expected_intents, "fixed literal functional call accounting")
    expected_work = {"fixed_parent_mul_completed": 144, "fixed_parent_add_completed": 147,
        "fixed_parent_literal_q_rows_completed": 3, "suffix_inverse_add_completed": 144,
        "prefix_inverse_add_completed": 6, "variable_product_midpoint_cuts": 4,
        "zero_hidden_constant_comparisons": 2, "bias_direct_midpoint_minus_prefix_cuts": 3,
        "f32_halfline_projections": 8}
    need(all(work.counts[name] == value for name, value in expected_work.items()),
         "fixed structural cache/inverse/direct-cut counts")
    need(tuple(completed) == PROJECTION_IDS + OTHER_IDS, "all21 cases completed in their frozen order")
    return {"completed_cases": completed, "records": records,
            "counts": dict(intent_counts), "work_counts": dict(work.counts),
            "work_total": work.total, "expected_structural_counts": expected_work,
            "reference_counts": dict(backend.arithmetic.counts),
            "reference_total": backend.arithmetic.total,
            "max_reference_numerator_bits": backend.arithmetic.max_numerator_bits,
            "max_reference_denominator_bits": backend.arithmetic.max_denominator_bits,
            "full_world_compiler_calls": 0, "admission_stub_calls": 0,
            "real_worlds_or_checkpoints_loaded": 0, "native_calls": 0,
            "Actor_DP_training_calls": 0, "optimized_candidates_created": False}
