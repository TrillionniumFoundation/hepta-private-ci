"""Pure predicates for an external paired summary; no model/data loader or selection."""
from fractions import Fraction
from exact_cost import number, need


FIVE = ("root_net_CE_strict_increase", "mean_quality_nondecrease",
        "mean_pixel_error_nonincrease", "actual_reference_Armijo_quarter",
        "mean_path_MAC_nonincrease")
FOUR = ("robust_root_strict_increase", "robust_quality_nondecrease",
        "robust_pixel_error_nonincrease", "robust_MAC_nonincrease")
SIGNS = ("negative_quality_delta", "pixel_delta", "MAC_delta")
SELECTED = {7103: 4, 8207: 6, 9301: 4}


def conjunction(values):
    if any(v is False for v in values):
        return False
    return True if all(v is True for v in values) else None


def root_grid_integer(text):
    """Parse the producer's canonical decimal without changing global int limits."""
    need(type(text) is str and 0 < len(text) <= 5463, "bounded_root_grid_text")
    negative = text.startswith("-")
    digits = text[1:] if negative else text
    need(0 < len(digits) <= 5462 and all("0" <= c <= "9" for c in digits)
         and (digits == "0" or digits[0] != "0") and not (negative and digits == "0"),
         "canonical_root_grid_decimal")
    value = 0
    for at in range(0, len(digits), 9):
        part = digits[at:at + 9]
        value = value * (10 ** len(part)) + int(part)
        need(value.bit_length() <= 16384, "bounded_root_grid_integers")
    return -value if negative else value


def assess_external(summary, certificate, binding):
    """Caller must bind and independently fold the actual rows and both model identities."""
    need(type(binding) is dict and binding["schema"] == "ndu.external-fixed-pair.v1",
         "explicit_external_pair_binding")
    seed = summary["seed"]
    ids = list(range(4000000, 4000512))
    need(seed in SELECTED and binding["seed"] == seed
         and binding["selected_k"] == SELECTED[seed]
         and binding["epsilon"] == [1, 512] and binding["eta"] == 5
         and binding["input_ids"] == summary["input_ids"] == ids
         and summary["rows"] == 512
         and summary["context_law"] ==
             "uniform over all 512 candidate-external IDs before revelation",
         "fixed_parameters_and_new_context_order")
    need(summary["integer_MAC_identity_verified"] is True
         and number(summary["mean_integer_MAC_delta"]) ==
             number(summary["mean_delta"]["macs"]), "actual_integer_MAC_identity")
    d = summary["mean_delta"]
    cheap = dict(mean_quality_nondecrease=number(d["quality"]) >= 0,
                 mean_pixel_error_nonincrease=number(d["pixel_error"]) <= 0,
                 mean_path_MAC_nonincrease=number(d["macs"]) <= 0)
    need(summary["cheap_actual_checks"] == cheap, "same_three_cheap_predicates")
    gain = summary["root_net_CE_gain"]
    root, armijo = None, None
    if summary["CE_evaluation_status"] == "not_evaluated":
        need(not all(cheap.values()) and gain is None
             and summary["CE_rows_completed"] == 0, "uncomputed_CE_retained_unknown")
    else:
        need(summary["CE_evaluation_status"] == "evaluated"
             and summary["CE_rows_completed"] == 512
             and gain["denominator_power"] == 160, "complete_uniform_root_interval")
        lo = Fraction(root_grid_integer(gain["lo"]), 2 ** 160)
        hi = Fraction(root_grid_integer(gain["hi"]), 2 ** 160)
        need(lo <= hi, "ordered_root_gain_interval")
        root = lo > 0
    need(certificate["epsilon"] == [1, 512] and certificate["eta"] == 5
         and certificate["context_count"] == 512
         and certificate["context_set"] ==
             "(511/512)*uniform_512+(1/512)*simplex_512"
         and certificate["TV_ball_substitution"] is False
         and certificate["new_exp_log_calls"] == 0
         and set(certificate["hard"]) == set(SIGNS), "unchanged_robust_set")
    robust = {}
    for key, name in zip(FOUR[1:], SIGNS):
        item = certificate["hard"][name]
        robust[key] = number(item["support"]) <= 0
        need(item["nonincrease"] is robust[key], "hard_support_sign")
    if certificate["root_status"] == "not_evaluated":
        need(certificate["root"] is None and gain is None, "uncomputed_robust_root")
        robust[FOUR[0]] = None
    else:
        need(certificate["root_status"] in
             ("certified_strict", "certified_not_strict", "unresolved_enclosure"),
             "actual_robust_root_status")
        r = certificate["root"]
        low, high = r["vertex_ratio_lower"], r["vertex_ratio_upper"]
        need(len(low) == len(high) == 512, "all_same_weight_vertices")
        lows, highs = [number(v) for v in low], [number(v) for v in high]
        need(all(0 < a <= b for a, b in zip(lows, highs)), "positive_ratio_intervals")
        lower, upper = max(lows), max(highs)
        need(lower == number(r["maximum_ratio_lower"])
             and upper == number(r["maximum_ratio_upper"]), "exact_worst_ratios")
        strict = True if upper < 1 else False if lower >= 1 else None
        need(r["strict"] is strict, "same_weight_robust_root")
        need(certificate["root_status"] ==
             ("certified_strict" if strict is True else
              "certified_not_strict" if strict is False else "unresolved_enclosure"),
             "same_root_status_and_interval")
        robust[FOUR[0]] = strict
    need(certificate["all_four_conditions"] is conjunction(robust.values()),
         "same_complete_four_gate_conjunction")
    five = {FIVE[0]: root, **cheap, FIVE[3]: armijo}
    nine = {**five, **robust}
    eight = {k: v for k, v in nine.items() if k != FIVE[3]}
    return dict(schema="ndu.external-fixed-pair-decision.v1", seed=seed,
        selected_k=SELECTED[seed], checks=nine, external_eight_checks=eight,
        external_eight_conjunction=conjunction(eight.values()),
        external_eight_evaluated=all(v is not None for v in eight.values()),
        new_domain_Armijo=None, new_domain_Armijo_status="not_evaluated",
        training_step_admission_claimed=False, new_nine_gate_pass_claimed=False,
        new_AD_calls=0, new_direction_calls=0, parameter_search_calls=0,
        new_data_parameter_selection=False, training_source_results_modified=False,
        actual_qplus_gradient_claimed=False, real_holdout_qualified=False,
        evaluation_scope="fixed external candidate cohort; exposure and population unproved",
        production_adopted=False)
