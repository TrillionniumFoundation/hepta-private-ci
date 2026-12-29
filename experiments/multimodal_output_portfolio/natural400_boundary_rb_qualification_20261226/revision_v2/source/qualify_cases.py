"""Fixed scorer semantics plus Gaussian-CDF gradient checks; no RNG or model."""
from fractions import Fraction as F
import math
import boundary_counterfactual as candidate
import gaussian_boundary as gaussian
from cdf_reference import CdfReference, independent_scores
from exact_reference import ExactReference, independent_table, original_joint
import rb_fixtures as fx


class Suite:
    def __init__(self, store):
        self.store = store
        self.serial = 0
        self.rows = []
        self.reference_rows = {}
        self.counts = {"cases_passed": 0, "candidate_attempts": {}, "candidate_returns": {},
                       "candidate_errors": {}, "returned_work": {},
                       "named_auxiliary_calls": {}, "nominal_boundary_queries": 0,
                       "ascii_winner_queries": 0, "gaussian_other_winner_queries": 0, "fd_comparisons": 0}
        store.operation_counts = self.counts

    def call(self, label, function, arguments, kind, candidate_call=False):
        self.store.check_time("call_entry:" + label)
        self.serial += 1
        key = "%04d" % self.serial
        if candidate_call:
            table = self.counts["candidate_attempts"]
            table[kind] = table.get(kind, 0) + 1
        else:
            table = self.counts["named_auxiliary_calls"]
            table[kind] = table.get(kind, 0) + 1
        self.store.put("calls/" + key + "_REQUEST.json",
                       {"label": label, "kind": kind, "arguments": arguments})
        self.store.boundary("CALL_REQUEST:" + label)
        self.store.check_time("call_after_request:" + label)
        try:
            result = function(**arguments)
        except BaseException as error:
            if candidate_call:
                table = self.counts["candidate_errors"]
                table[kind] = table.get(kind, 0) + 1
            self.store.put("calls/" + key + "_ERROR.json",
                {"label": label, "type": type(error).__name__, "message": str(error)})
            self.store.boundary("CALL_ERROR:" + label)
            raise
        if candidate_call:
            table = self.counts["candidate_returns"]
            table[kind] = table.get(kind, 0) + 1
        self.store.put("calls/" + key + "_RETURN.json", result)
        self.store.boundary("CALL_RETURN:" + label)
        if candidate_call:
            for name, amount in result.get("work", {}).items():
                table = self.counts["returned_work"]
                table[name] = table.get(name, 0) + amount
        self.store.check_time("call_after_return:" + label)
        return result

    def check(self, label, details, passed, count_case=False):
        row = {"label": label, "details": details, "passed": bool(passed)}
        self.store.event("CHECK_BEFORE_ASSERT", label, record=row)
        self.store.boundary("CHECK_BEFORE_ASSERT:" + label)
        self.store.check_time("check_after_retention:" + label)
        if not passed:
            raise AssertionError("Fixed qualification check: " + label)
        if count_case:
            self.counts["cases_passed"] += 1
            self.rows.append(row)
        return row

    def table(self, request, reference, label):
        function = candidate.text_table if "mode" not in request else candidate.numeric_table
        kind = "text_table" if "mode" not in request else "numeric_table"
        actual = self.call(label, function, request, kind, True)
        expected = independent_table(request, reference, label + ":reference")
        self.store.put("references/" + label + ".json", {"rows": expected})
        self.reference_rows[label] = expected
        mode = request.get("mode", 0)
        background = (mode, request["index"], request["missing"], request["values"])
        self.check(label + ":exact_full_reference",
            {"actual_rows": actual["rows"], "expected_rows": expected},
            actual["rows"] == expected and actual["baseline_quality"] == request["qualities"]
            and actual["mode_background_exact"] == background
            and actual["baseline_gross"] == original_joint(request["qualities"])
            and actual["hard_acceptance_performed"] is False)
        return actual

    def target_inputs(self, tables, probabilities, fee, label):
        args = {"tables": tables, "probabilities": probabilities, "fee": fee}
        actual = self.call(label, candidate.finite_target_inputs, args, "finite_target_inputs", True)
        expected = tuple({"code": rows[0]["code"],
                          "gross_quality_mean_exact": sum((p * row["gross_quality"]
                              for p, row in zip(probabilities, rows)), F()),
                          "target_net_rewards_exact": tuple(row["gross_quality"] - fee for row in rows)}
                         for rows in zip(*(table["rows"] for table in tables)))
        self.check(label + ":joint_target_order",
            {"actual": actual["rows"], "expected": expected},
            actual["rows"] == expected and actual["probabilities_exact"] == probabilities
            and actual["fee_exact"] == fee and actual["eta_exact"] == F(4)
            and actual["external_moment_not_evaluated"] is True)
        return actual


def boundary_queries(mode):
    step = F(1, 32767) if mode == 2 else F(2, 255)
    pairs = (-32767, -1, 0, 32766) if mode == 2 else (0, 127, 254)
    rows = []
    for k in pairs:
        threshold = F(2 * k + 1, 2 * 32767) if mode == 2 else F(2 * k + 1, 255) - 1
        for sign, expected in ((-1, k), (1, k + 1)):
            value = threshold + sign * step / 4
            clipped = min(F(1), max(F(-1), value))
            scaled = 32767 * clipped if mode == 2 else F(255, 2) * (clipped + 1)
            rows.append({"input": value, "rounded": round(scaled), "expected": expected,
                         "threshold": threshold, "nominal_real_only": True})
    for edge, expected in ((-1, -32767 if mode == 2 else 0), (1, 32767 if mode == 2 else 255)):
        for sign in (-1, 1):
            value = F(edge) + sign * step / 8
            clipped = min(F(1), max(F(-1), value))
            scaled = 32767 * clipped if mode == 2 else F(255, 2) * (clipped + 1)
            rows.append({"input": value, "rounded": round(scaled), "expected": expected,
                         "endpoint_without_extra_jump": True, "nominal_real_only": True})
    return tuple(rows)


def ascii_queries():
    rows = []
    for j, threshold, expected in ((33, F(3, 2), (70, 33, 33)),
                                    (70, F(1, 2), (71, 70, 70))):
        for shift, wanted in zip((F(-1, 4), F(), F(1, 4)), expected):
            logits = [F()] * 94
            logits[70 - 33], logits[71 - 33] = F(3, 2), F(1, 2)
            logits[j - 33] = threshold + shift
            winner = 33 + max(range(94), key=lambda index: logits[index])
            rows.append({"coordinate": j, "logits_exact": tuple(logits), "winner": winner,
                         "expected": wanted, "smallest_index_tie": True})
    return tuple(rows)


def moment_measure(row, probabilities):
    measure = {}
    for reward, probability in zip(row["target_net_rewards_exact"], probabilities):
        measure[reward] = measure.get(reward, F()) + probability
    return tuple(sorted(measure.items()))


def run_discrete(suite, fixture, reference):
    tables = {}
    for i in range(1, 10):
        label = "P%02d" % i
        result = suite.table(fixture[label], reference, label)
        tables[label] = result
        extra, passed = {}, True
        if label == "P02":
            left, right = result["rows"][-2:]
            jump = right["quality"] - left["quality"]
            expected = -F(131069, 16000 * 65535**2)
            extra = {"quality_jump": jump, "joint_jump": right["gross_quality"] - left["gross_quality"],
                     "expected_quality_jump": expected}
            passed = jump == expected and right["gross_quality"] - left["gross_quality"] == F(5, 8) * expected
        elif label == "P04":
            a, b, c = result["rows"]
            extra = {"rows": result["rows"]}
            passed = (b["gross_quality"] - a["gross_quality"] == (b["quality"] - a["quality"]) / 8
                      and c["gross_quality"] - b["gross_quality"] == F(5, 8) * (c["quality"] - b["quality"]))
        elif label == "P05":
            extra = {"baseline_edit_quality": result["baseline_quality"][0],
                     "positional_mismatch_count": 3, "true_edit_distance": 2}
            passed = result["baseline_quality"][0] == F(1, 3)
        elif label in ("P07", "P08"):
            rows = boundary_queries(fixture[label]["mode"])
            suite.counts["nominal_boundary_queries"] += len(rows)
            extra = {"queries": rows}
            passed = all(row["rounded"] == row["expected"] for row in rows)
        elif label == "P09":
            rows = ascii_queries()
            suite.counts["ascii_winner_queries"] += len(rows)
            extra = {"queries": rows}
            passed = all(row["winner"] == row["expected"] for row in rows)
        suite.check(label, extra, passed, True)

    pair = (suite.table(fixture["P10_A"], reference, "P10_A"),
            suite.table(fixture["P10_B"], reference, "P10_B"))
    probabilities = (F(1, 3), F(2, 3))
    no_fee = suite.target_inputs(pair, probabilities, F(), "P10_zero_fee")
    fee = suite.target_inputs(pair, probabilities, F(1, 1000), "P10_fee")
    permuted = suite.target_inputs(pair[::-1], probabilities[::-1], F(1, 1000), "P10_permuted")
    measures = tuple(moment_measure(row, probabilities) for row in fee["rows"])
    other_measures = tuple(moment_measure(row, probabilities[::-1]) for row in permuted["rows"])
    qualities = tuple(table["baseline_quality"][:1] + (table["rows"][1]["quality"],)
                      + table["baseline_quality"][2:] for table in pair)
    mean_min = sum((p * min(q) for p, q in zip(probabilities, qualities)), F())
    min_mean = min(sum((p * q[m] for p, q in zip(probabilities, qualities)), F()) for m in range(4))
    translated = all(tuple(a - b for a, b in zip(old["target_net_rewards_exact"], new["target_net_rewards_exact"]))
                     == (F(1, 1000),) * 2 for old, new in zip(no_fee["rows"], fee["rows"]))
    suite.check("P10", {"formal_moment_measures": measures, "permuted_measures": other_measures,
                         "mean_of_min": mean_min, "min_of_mean": min_mean,
                         "not_a_numerical_exponential_evaluation": True},
                translated and measures == other_measures and min_mean > mean_min, True)
    return tables, pair


def run_refusals(suite, fixture, pair):
    bad_quality = dict(fixture["P01"])
    q = list(bad_quality["qualities"])
    q[1] -= F(1, 100)
    bad_quality["qualities"] = tuple(q)
    invalid_utf8 = dict(fixture["P06"])
    invalid_utf8["values"] = (195, 40, 97)
    mismatched = dict(pair[1])
    background = mismatched["mode_background_exact"]
    mismatched["mode_background_exact"] = (background[0], 1, background[2], background[3])
    law_args = {"tables": pair, "probabilities": (F(1, 3), F(2, 3)), "fee": F(1, 1000)}
    cases = (
        ("R01", candidate.numeric_table, {**fixture["P02"], "codes": (-32768,)},
         "numeric_table", "ValueError", "legal generated codes"),
        ("R02", candidate.numeric_table, {**fixture["P01"], "index": 0},
         "numeric_table", "ValueError", "missing legal index"),
        ("R03", candidate.numeric_table, bad_quality,
         "numeric_table", "ValueError", "Retained numeric quality"),
        ("R04", candidate.text_table, invalid_utf8,
         "text_table", "UnicodeDecodeError", "invalid continuation byte"),
        ("R05", candidate.finite_target_inputs, {**law_args, "probabilities": (1.0, F())},
         "finite_target_inputs", "ValueError", "fixed joint target law"),
        ("R06", candidate.finite_target_inputs, {**law_args, "probabilities": (F(1, 3), F(1, 3))},
         "finite_target_inputs", "ValueError", "fixed joint target law"),
        ("R07", candidate.finite_target_inputs, {**law_args, "tables": (pair[0], mismatched)},
         "finite_target_inputs", "ValueError", "changed-modality background"),
        ("R08", candidate.finite_target_inputs, {**law_args, "fee": F(-1, 1000)},
         "finite_target_inputs", "ValueError", "fixed joint target law"))
    for label, function, arguments, kind, error_type, message in cases:
        caught = None
        try:
            suite.call(label, function, arguments, kind, True)
        except (ValueError, TypeError) as error:
            caught = {"type": type(error).__name__, "message": str(error)}
        suite.check(label, {"error": caught, "expected_type": error_type,
                            "expected_message": message,
                            "not_an_observed_zero_work_claim": True},
                    caught is not None and caught["type"] == error_type
                    and message.lower() in caught["message"].lower(), True)


def select_columns(columns, codes):
    indices = tuple(columns["codes"].index(code) for code in codes)
    return {name: tuple(columns[name][i] for i in indices) for name in ("quality", "moment")}


def run_gaussian(suite, fixture, reference):
    ledger = gaussian.MathLedger(suite.store, suite.counts)
    suite.counts["math"] = ledger.counts
    cdf = CdfReference(ledger)
    probabilities, fee = (F(1, 3), F(2, 3)), F(1, 1000)

    def prepared(prefix):
        labels = ("G_" + prefix + "_A", "G_" + prefix + "_B")
        tables = tuple(suite.table(fixture[label], reference, label) for label in labels)
        mixed = suite.target_inputs(tables, probabilities, fee, prefix + ":joint_law")
        columns = suite.call(prefix + ":bin_values",
            lambda target_input: gaussian.score_columns(target_input, ledger),
            {"target_input": mixed}, "score_columns")
        oracle = suite.call(prefix + ":independent_bin_values",
            lambda reference_rows, probabilities, fee: independent_scores(
                reference_rows, probabilities, fee, ledger),
            {"reference_rows": tuple(suite.reference_rows[label] for label in labels),
             "probabilities": probabilities, "fee": fee}, "independent_bin_scores")
        suite.check(prefix + ":fixed_bin_comparison",
            {"actual": columns, "independent": oracle},
            columns["codes"] == oracle["codes"] and columns["quality"] == oracle["quality"]
            and columns["moment"] == oracle["moment"])
        return columns, oracle

    image, image_reference = prepared("IMAGE")
    text, text_reference = prepared("TEXT")
    exact_thresholds = tuple(F(2 * k + 1, 255) - 1 for k in range(255))
    thresholds = tuple(float(t) for t in exact_thresholds)
    other_backgrounds = fx.antithetic_other_logits()
    suite.counts["gaussian_other_winner_queries"] += 2
    suite.check("G03:actual_other_logit_maxima", {"backgrounds": other_backgrounds},
                tuple(row["winner"] for row in other_backgrounds) == (70, 71)
                and tuple(row["threshold"] for row in other_backgrounds) == (F(3, 4), F(1, 2)))
    plus_threshold, minus_threshold = tuple(float(row["threshold"]) for row in other_backgrounds)
    suite.store.put("GAUSSIAN_FIXED_INPUTS.json",
        {"mu": fx.MU, "sigma": fx.SIGMA, "h": fx.H, "atol": fx.ATOL, "rtol": fx.RTOL,
         "image_exact_nominal_thresholds": exact_thresholds,
         "image_f64_thresholds": thresholds,
         "text_single_threshold": 0.5, "antithetic_thresholds": (0.75, 0.5),
         "antithetic_other_logit_backgrounds": other_backgrounds,
         "no_random_sample_generated": True,
         "ideal_gaussian_numerical_approximation_not_ieee_certificate": True})

    def derivative(label, cuts, scores):
        return suite.call(label, lambda thresholds, scores, mu, sigma, label:
            gaussian.conditional(thresholds, scores, mu, sigma, ledger, label),
            {"thresholds": cuts, "scores": scores, "mu": fx.MU,
             "sigma": fx.SIGMA, "label": label}, "conditional")

    image_ad = derivative("G01:image", thresholds, select_columns(image, tuple(range(256))))
    text_ad = derivative("G02:text", (0.5,), select_columns(text, (70, 33)))
    plus = derivative("G03:plus", (plus_threshold,), select_columns(text, (70, 33)))
    minus = derivative("G03:minus", (minus_threshold,), select_columns(text, (71, 33)))
    pair_ad = suite.call("G03:antithetic", gaussian.antithetic, {"plus": plus, "minus": minus}, "antithetic")
    image_background = ((thresholds, select_columns(image_reference, tuple(range(256)))),)
    text_background = (((0.5,), select_columns(text_reference, (70, 33))),)
    pair_background = (((plus_threshold,), select_columns(text_reference, (70, 33))),
                       ((minus_threshold,), select_columns(text_reference, (71, 33))))
    cases = (("G01", image_ad, image_background),
             ("G02", text_ad, text_background),
             ("G03", pair_ad, pair_background))
    for label, analytic, backgrounds in cases:
        comparisons = []
        for h in fx.H:
            values = []
            for sign in (1, -1):
                mu = fx.MU + sign * h
                row = suite.call(label + ":cdf:" + mu.hex(),
                    lambda backgrounds, mu, sigma, label: cdf.mixture(backgrounds, mu, sigma, label),
                    {"backgrounds": backgrounds, "mu": mu, "sigma": fx.SIGMA,
                     "label": label + ":" + mu.hex()}, "cdf_mixture")
                suite.check(label + ":cdf_mass:" + mu.hex(),
                    {"backgrounds": row["backgrounds"]},
                    all(all(math.isfinite(p) and p >= 0.0 for p in background["masses"])
                        and abs(background["mass_sum"] - 1.0) <= fx.MASS_TOLERANCE
                        for background in row["backgrounds"]))
                values.append(row)
            for goal in ("quality", "moment"):
                derivative_fd = (values[0][goal] - values[1][goal]) / (2.0 * h)
                actual = analytic[goal + "_bar"]
                absolute = abs(actual - derivative_fd)
                tolerance = fx.ATOL + fx.RTOL * max(abs(actual), abs(derivative_fd))
                suite.counts["fd_comparisons"] += 1
                check = {"goal": goal, "h": h, "analytic": actual,
                         "central_difference": derivative_fd, "absolute_error": absolute,
                         "tolerance": tolerance, "scaled_error": absolute / tolerance,
                         "plus_cdf_expectation": values[0][goal],
                         "minus_cdf_expectation": values[1][goal],
                         "fixed_epsilon_hard_score_fd": False}
                suite.check(label + ":" + goal + ":" + h.hex(), check,
                            math.isfinite(actual) and math.isfinite(derivative_fd)
                            and absolute <= tolerance)
                comparisons.append(check)
        suite.check(label, {"analytic": analytic, "comparisons": comparisons}, True, True)
    return ledger


def run(store):
    suite = Suite(store)
    reference = ExactReference(store)
    suite.counts["exact_reference"] = reference.counts
    fixture = suite.call("fixed_fixture", lambda: fx.build(reference), {}, "fixture_build")
    _, pair = run_discrete(suite, fixture, reference)
    run_refusals(suite, fixture, pair)
    ledger = run_gaussian(suite, fixture, reference)

    expected_attempts = {"numeric_table": 13, "text_table": 6, "finite_target_inputs": 9}
    expected_returns = {"numeric_table": 10, "text_table": 5, "finite_target_inputs": 5}
    expected_errors = {"numeric_table": 3, "text_table": 1, "finite_target_inputs": 4}
    expected_work = {"baseline_sse_samples": 65792, "counterfactual_scores": 563,
        "model": 0, "media_payload_compositions": 0, "media_serializations": 0,
        "media_decodes": 0, "utf8_admission_decodes": 10, "exp": 0,
        "edit_distance_calls": 20, "edit_distance_cells": 180,
        "weighted_gross_terms": 536, "target_net_subtractions": 536}
    expected_reference = {"numeric_baseline_calls": 10, "numeric_baseline_samples": 65792,
        "numeric_candidate_calls": 548, "numeric_candidate_samples": 1871744,
        "edit_calls": 20, "complete_alignment_paths": 1260}
    expected_math_totals = {"sqrt_density": 1, "sqrt_cdf": 1,
        "moment_exp": 518, "reference_moment_exp": 518,
        "density_exp": 258, "cdf_erfc": 1032, "score_fsum": 259,
        "reference_score_fsum": 259, "boundary_fsum": 8,
        "cdf_mass_fsum": 16, "cdf_value_fsum": 32, "cdf_mixture_fsum": 24}
    expected_math = {name: {"attempted": n, "returned": n, "failed": 0}
                     for name, n in expected_math_totals.items()}
    expected_auxiliary = {"fixture_build": 1, "score_columns": 2,
        "independent_bin_scores": 2, "conditional": 4, "antithetic": 1, "cdf_mixture": 12}
    expected = {"candidate_attempts": expected_attempts, "candidate_returns": expected_returns,
        "candidate_errors": expected_errors, "returned_work": expected_work,
        "exact_reference": expected_reference, "math": expected_math,
        "named_auxiliary_calls": expected_auxiliary, "cases_passed": 21,
        "nominal_boundary_queries": 22, "ascii_winner_queries": 6,
        "gaussian_other_winner_queries": 2, "fd_comparisons": 12}
    suite.check("EXACT_PLANNED_COUNTS",
                {"observed": suite.counts, "expected": expected}, suite.counts == expected)
    return {"schema": "hepta.natural400.rb.qualification.v1", "status": "PASSED",
        "counts": suite.counts, "cases": suite.rows,
        "fixed_gaussian_mu": fx.MU, "fixed_gaussian_sigma": fx.SIGMA, "fixed_h": fx.H,
        "absolute_tolerance": fx.ATOL, "relative_tolerance": fx.RTOL,
        "cdf_mass_tolerance": fx.MASS_TOLERANCE,
        "models": 0, "rng": 0, "media_payload_compositions": 0,
        "media_payload_decodes": 0, "old_head_25_replays": 0, "old_core_39_replays": 0,
        "utf8_admission_scope": {"returned_successful_decodes": 10,
            "one_rejected_first_decode_is_source_derived_from_R04": True},
        "R03_failed_numeric_sse_scope": {
            "source_derived_expected_samples_before_rejection": 3072,
            "not_part_of_successful_returned_work": True,
            "actual_failure_and_CPU_preserved": True},
        "all_python_fraction_operations_counted": False,
        "ideal_gaussian_f64_numerical_approximation": True,
        "literal_ieee_unbiasedness": False, "outward_error_bound": False,
        "whole_root_unbiasedness": False, "statistical_variance_experiment": False,
        "hard_acceptance_performed": False, "training": False}
