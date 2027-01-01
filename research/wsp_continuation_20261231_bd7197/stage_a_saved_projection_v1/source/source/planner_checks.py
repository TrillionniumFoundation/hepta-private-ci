"""Handwritten fixtures and independent active-row verification; no IO at import.

Physical-word proposal calls here use only fixed synthetic cases, never TRAIN.
"""
from fractions import Fraction as Q
import bounded_io as B
from saved_stage_a_audit import row_meaning

MAX_WORD = 0x7f7fffff

def rational(pair):
    B.require(type(pair) is list and len(pair) == 2 and all(type(x) is str for x in pair), "FIXTURE_RATIONAL_PAIR")
    n, d = int(pair[0]), int(pair[1])
    B.require(str(n) == pair[0] and str(d) == pair[1] and 0 < d <= 1000 and abs(n) <= 1000,
              "BOUNDED_HANDWRITTEN_FIXTURE_RATIONAL")
    return Q(n, d)

def base_rows():
    return [{"name": "alpha_ge_zero", "constant": Q(), "alpha": Q(1), "gamma": Q()},
            {"name": "alpha_le_one", "constant": Q(1), "alpha": Q(-1), "gamma": Q()},
            {"name": "gamma_ge_zero", "constant": Q(), "alpha": Q(), "gamma": Q(1)}]

def independent_negative_combination(rows, weights):
    by_name = {r["name"]: r for r in rows}
    B.require(type(weights) is dict and 1 <= len(weights) <= 4
              and all(k in by_name and type(v) is Q and v > 0 for k, v in weights.items()), "INDEPENDENT_POSITIVE_ORIGINAL_SUPPORT")
    totals = {key: Q() for key in ("constant", "alpha", "gamma")}
    for name, weight in weights.items():
        for key in totals:
            totals[key] += weight * by_name[name][key]
    B.require(totals["constant"] < 0 and totals["alpha"] == totals["gamma"] == 0,
              "INDEPENDENT_EXACT_FARKAS_CONTRADICTION")
    B.count("independent_Farkas_support_terms", len(weights))
    return {"support_size": len(weights), "combined": totals}

def independent_lexicographic_check(rows, answer, row_map=None):
    """Feasibility and active-row dual witnesses; no second full FM run."""
    B.require(answer["status"] == "CONTINUOUS_LEXICOGRAPHIC_POINT", "CONTINUOUS_POINT_STATUS")
    alpha, gamma = answer["alpha"], answer["gamma"]
    B.require(type(alpha) is Q and type(gamma) is Q and 0 <= alpha <= 1 and gamma >= 0,
              "EXACT_CONTINUOUS_POINT_DOMAIN")
    slacks, active = [], []
    for row in rows:
        B.check_time()
        slack = row["constant"] + row["alpha"] * alpha + row["gamma"] * gamma
        B.require(slack >= 0, "INDEPENDENT_ALL_ORIGINAL_SLACKS")
        slacks.append((row["name"], slack))
        if slack == 0:
            active.append(row)
        B.count("independent_point_original_slacks")
    B.require(tuple(slacks) == answer["original_excesses"], "PLANNER_SLACK_REPORT_EXACT")
    alpha_witness = None
    for row in active:
        if row["gamma"] == 0 and row["alpha"] > 0:
            alpha_witness = {row["name"]: Q(1)}
            break
    if alpha_witness is None:
        positive, negative = [r for r in active if r["gamma"] > 0], [r for r in active if r["gamma"] < 0]
        for low in positive:
            if alpha_witness is not None:
                break
            for high in negative:
                B.check_time()
                B.count("independent_active_pair_candidates_examined")
                if (-high["gamma"]) * low["alpha"] + low["gamma"] * high["alpha"] > 0:
                    alpha_witness = {low["name"]: -high["gamma"], high["name"]: low["gamma"]}
                    break
    B.require(alpha_witness is not None, "ORIGINAL_ROWS_PROVE_MINIMUM_ALPHA")
    by_name = {r["name"]: r for r in rows}
    combined = {key: sum((w * by_name[n][key] for n, w in alpha_witness.items()), Q())
                for key in ("constant", "alpha", "gamma")}
    B.require(all(w > 0 for w in alpha_witness.values()) and combined["gamma"] == 0
              and combined["alpha"] > 0 and combined["constant"] + combined["alpha"] * alpha == 0,
              "INDEPENDENT_ALPHA_DUAL_LOWER_BOUND")
    gamma_rows = [r for r in active if r["gamma"] > 0]
    B.require(gamma_rows, "ORIGINAL_ACTIVE_LOWER_ROW_PROVES_MINIMUM_GAMMA_AT_ALPHA")
    gamma_row = gamma_rows[0]
    B.require(-(gamma_row["constant"] + gamma_row["alpha"] * alpha) / gamma_row["gamma"] == gamma,
              "INDEPENDENT_GAMMA_LOWER_BOUND")
    def meaning(row):
        return row_meaning(row["name"], row_map) if row_map is not None else {"kind": "FIXED_SYNTHETIC_ROW"}
    active_rows = [{"name": r["name"], **meaning(r)} for r in active]
    return {"all_original_rows_feasible": True, "lexicographic_minimum_proved": True,
            "alpha_dual": {"weights": alpha_witness, "combined": combined,
                            "support": [x for x in active_rows if x["name"] in alpha_witness]},
            "gamma_lower_row": {"name": gamma_row["name"], **meaning(gamma_row)},
            "all_active_constraints": active_rows, "physical_word_realization_claimed": False,
            "quality_or_NDU_optimization_claimed": False}

def call_api(planner, name, *args):
    B.check_time()
    B.count("planner_api_" + name + "_attempted")
    try:
        result = getattr(planner, name)(*args)
    except BaseException:
        B.count("planner_api_" + name + "_raised")
        raise
    B.count("planner_api_" + name + "_returned")
    return result

def fixture_rows(extra):
    out = base_rows()
    for row in extra:
        B.require(type(row) is dict and set(row) == {"name", "constant", "alpha", "gamma"}, "FIXTURE_HALFSPACE")
        out.append({"name": row["name"], **{k: rational(row[k]) for k in ("constant", "alpha", "gamma")}})
    return tuple(out)

def expected_rejection(planner, api, arguments, message):
    try:
        call_api(planner, api, *arguments)
    except ValueError as exc:
        B.require(str(exc) == message, "EXACT_REJECTION_CODE")
        return {"rejected": True, "exception_type": "ValueError", "message": message}
    raise ValueError("EXPECTED_REJECTION_DID_NOT_OCCUR")

def fixtures(planner, cases, persist):
    B.require(cases["schema"] == "hepta.affine-projection.fixed-cases.v1" and cases["planned_cases"] == 42,
              "FROZEN_FIXED_CASES_SCHEMA")
    sequence = 0
    def record(case_id, value):
        nonlocal sequence
        sequence += 1
        persist("FIXTURE_%03d.json" % sequence, {"case_id": case_id, "ordinal": sequence,
                "fixed_synthetic_only": True, "result": value, "counts_prefix": dict(B.COUNTS)})
        B.count("fixed_fixture_records_durable")
    for case in cases["projection"]:
        rows = fixture_rows(case["extra"])
        answer = call_api(planner, "project_lexicographic", rows)
        B.require(answer["status"] == case["expected"]["status"], "HANDWRITTEN_PROJECT_STATUS")
        if answer["status"] == "CONTINUOUS_INFEASIBLE":
            verified = independent_negative_combination(rows, answer["weights"])
        else:
            B.require(answer["alpha"] == rational(case["expected"]["alpha"])
                      and answer["gamma"] == rational(case["expected"]["gamma"]), "HANDWRITTEN_PROJECT_POINT")
            verified = independent_lexicographic_check(rows, answer)
        record(case["id"], {"answer": answer, "independent": verified})
    for case in cases["projection_rejections"]:
        rows = list(fixture_rows([{"name": "gamma_upper", "constant": ["1", "1"],
                                  "alpha": ["0", "1"], "gamma": ["-1", "1"]}]))
        mutation = case["mutation"]
        if mutation == "no_upper": rows = base_rows()
        elif mutation == "duplicate_name": rows.append(dict(rows[0]))
        elif mutation == "missing_domain": rows = [r for r in rows if r["name"] != "gamma_ge_zero"]
        elif mutation == "wrong_domain": rows[1]["constant"] = Q(2)
        elif mutation == "plain_int": rows[0]["constant"] = 0
        elif mutation == "too_many":
            rows.extend({"name": "extra_" + str(i), "constant": Q(1), "alpha": Q(), "gamma": Q()} for i in range(367))
        else: raise ValueError("UNKNOWN_FIXTURE_MUTATION")
        record(case["id"], expected_rejection(planner, "project_lexicographic", (tuple(rows),), case["error"]))
    for case in cases["rounding"]:
        mantissa, exponent = int(case["dyadic"][0]), case["dyadic"][1]
        B.require(type(exponent) is int and -150 <= exponent <= 104 and 0 <= mantissa <= 33554431, "FIXED_DYADIC_RANGE")
        value = Q(mantissa << exponent) if exponent >= 0 else Q(mantissa, 1 << -exponent)
        answer = call_api(planner, "nearest_even_half_word", value)
        word = int(case["word"], 16)
        B.require(answer["word"] == word and answer["nearest_even_tie"] is case["tie"], "HANDWRITTEN_WORD_AND_TIE")
        decoded = B.decode_ieee_word(word, 32)
        B.require(answer["value"] == decoded and answer["half_value_error"] == decoded - value
                  and 1 <= answer["binary_search_comparisons"] <= 31, "WORD_DECODE_ERROR_AND_SEARCH_BOUND")
        own_distance = abs(decoded - value)
        for neighbor in (word - 1, word + 1):
            if 0 <= neighbor <= MAX_WORD:
                other_distance = abs(B.decode_ieee_word(neighbor, 32) - value)
                B.require(own_distance < other_distance or (own_distance == other_distance and word % 2 == 0),
                          "INDEPENDENT_ADJACENT_DISTANCE_AND_EVEN_TIE")
                B.count("fixed_round_adjacent_distance_checks")
        B.count("returned_fixed_binary_search_comparisons", answer["binary_search_comparisons"])
        record(case["id"], answer)
    for case in cases["rounding_rejections"]:
        kind = case["kind"]
        if kind == "negative": value = Q(-1)
        elif kind == "above_max": value = Q(1 << 128)
        elif kind == "bool": value = True
        elif kind == "plain_int": value = 1
        else: raise ValueError("UNKNOWN_ROUND_REJECTION")
        record(case["id"], expected_rejection(planner, "nearest_even_half_word", (value,), case["error"]))
    for case in cases["synthetic_proposals"]:
        u = (Q(),) * 12 if case["u"] == "zero" else (Q(-1, 2), Q(1, 2)) * 6
        alpha, gamma = rational(case["alpha"]), rational(case["gamma"])
        answer = call_api(planner, "propose_primary_words", alpha, gamma, u)
        expected = tuple(int(case["halfwords"][i % len(case["halfwords"])], 16) for i in range(12))
        B.require(answer["half_words"] == expected and answer["nearest_even_calls"] == case["nearest_even_calls"]
                  and all(x == 0 for x in answer["coefficient_errors"])
                  and answer["payload_materialized"] is False and answer["accepted"] is False,
                  "FIXED_SYNTHETIC_WORD_PROPOSAL")
        patch = call_api(planner, "posterior_word_patch", expected)
        wanted = []
        for h, word in enumerate(expected):
            wanted += [(96 + 8 * h, word ^ 0x80000000), (100 + 8 * h, word),
                       (288 + 8 * h, word), (292 + 8 * h, word ^ 0x80000000)]
        B.require(patch == tuple(sorted(wanted)) and len({o for o, _ in patch}) == 48
                  and all(96 <= o < 192 or 288 <= o < 384 for o, _ in patch), "FIXED_48_OFFSETS_AND_SIGNED_ZERO")
        B.count("synthetic_proposal_internal_nearest_calls_inferred_on_return", answer["nearest_even_calls"])
        B.count("returned_fixed_binary_search_comparisons", answer["binary_search_comparisons"])
        B.count("synthetic_patch_offsets_returned", 48)
        record(case["id"], {"proposal": answer, "offsets_and_words": patch,
                            "actual_checkpoint_payload_accesses": 0, "writes": 0})
    for case in cases["proposal_rejections"]:
        alpha, gamma, u = Q(), Q(1), (Q(),) * 12
        if case["kind"] == "negative_alpha": alpha = Q(-1)
        elif case["kind"] == "above_alpha": alpha = Q(2)
        elif case["kind"] == "noncentered": u = (Q(1),) + (Q(),) * 11
        elif case["kind"] == "negative_coefficient": alpha, gamma, u = Q(1), Q(), (Q(-1, 2), Q(1, 2)) * 6
        else: raise ValueError("UNKNOWN_PROPOSAL_REJECTION")
        record(case["id"], expected_rejection(planner, "propose_primary_words", (alpha, gamma, u), case["error"]))
    for case in cases["patch_rejections"]:
        words = (0,) * 11 if case["kind"] == "short" else (MAX_WORD + 1,) + (0,) * 11
        record(case["id"], expected_rejection(planner, "posterior_word_patch", (words,), case["error"]))
    B.require(sequence == 42 and B.COUNTS["fixed_fixture_records_durable"] == 42, "ALL_42_FIXED_CASES_DURABLE")
    return {"fixed_cases_pass": True, "cases": 42, "counts": dict(B.COUNTS),
            "actual_weight_proposals": 0, "actual_weight_writes": 0,
            "fixed_fixture_expectations_computed_by_tested_code": False}

def actual_projection(planner, representation, accepted, persist):
    rows = accepted["rows"]
    lower = sum(r["gamma"] > 0 for r in rows)
    upper = sum(r["gamma"] < 0 for r in rows)
    direct = len(rows) - lower - upper
    B.require(len(rows) == 370 and lower * upper <= 34225 and lower * upper + direct <= 34595,
              "FIXED_FM_ROW_WORK_BOUND")
    B.require(all(max(abs(r[k].numerator).bit_length(), r[k].denominator.bit_length()) <= B.MAX_RATIONAL_BITS
                  for r in rows for k in ("constant", "alpha", "gamma")), "ACTUAL_INPUT_RATIONAL_BIT_CAP")
    persist("PROJECTION_INTENT_" + representation.upper() + ".private.json",
            {"representation": representation, "rows": 370, "pair_rows_upper_bound": 34225,
             "actual_pair_rows_planned_from_sign_partition": lower * upper,
             "direct_rows": direct, "actual_weight_word_proposal_calls_authorized": 0,
             "automatic_retry": False, "counts_before": dict(B.COUNTS)})
    B.count("actual_projection_calls_attempted")
    answer = call_api(planner, "project_lexicographic", rows)
    B.count("actual_projection_calls_returned")
    B.require(answer["status"] == "CONTINUOUS_LEXICOGRAPHIC_POINT", "PROJECTION_CANNOT_CONTRADICT_ORIGINAL_FEASIBLE_ANCHOR")
    B.require(answer["counts"] == {"original_rows": 370, "direct_rows": direct, "lower_gamma_rows": lower,
              "upper_gamma_rows": upper, "projected_rows_constructed": lower * upper + direct,
              "pair_rows_constructed": lower * upper}, "RETURNED_FM_COUNTS_SOURCE_CONTROL_FLOW")
    checked = independent_lexicographic_check(rows, answer, accepted["row_map"])
    B.count("actual_FM_pair_rows_inferred_on_success", lower * upper)
    B.count("actual_FM_direct_rows_inferred_on_success", direct)
    report = {"schema": "hepta.two-parameter-stage-a.continuous-projection.v1", "representation": representation,
              "answer": answer, "independent": checked, "original_anchor_feasible": True,
              "original_alpha_zero_infeasible_not_full_family": True,
              "point_is_an_analytic_domain_diagnostic_not_an_accepted_edit": True,
              "actual_F32_rounding_calls": 0, "actual_weight_materializations": 0,
              "actual_consumer_calls": 0, "actual_model_calls": 0, "quality_or_NDU_improvement_claimed": False,
              "counts_prefix": dict(B.COUNTS)}
    persist("PROJECTION_" + representation.upper() + ".private.json", report)
    return report
