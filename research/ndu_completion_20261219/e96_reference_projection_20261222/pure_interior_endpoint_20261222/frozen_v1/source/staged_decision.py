"""Original five-gate conjunction with explicit intentional non-evaluation."""
from fractions import Fraction as F
from backtrack_math import assess as original_assess, fraction, record, slot, need

CHEAP = ("mean_quality_nondecrease", "mean_pixel_error_nonincrease", "mean_path_MAC_nonincrease")
EXPENSIVE = ("root_net_CE_strict_increase", "actual_reference_Armijo_quarter")
CHECKS = set(CHEAP + EXPENSIVE)


def validate_decision(value):
    need(type(value) is dict and type(value.get("accepted")) is bool
         and type(value.get("checks")) is dict and set(value["checks"]) == CHECKS
         and type(value.get("check_evaluation")) is dict
         and set(value["check_evaluation"]) == CHECKS, "complete_five_gate_inventory")
    checks, status = value["checks"], value["check_evaluation"]
    need(all(type(checks[k]) is bool and status[k] == "evaluated" for k in CHEAP),
         "all_three_actual_mean_gates_evaluated")
    if value.get("disposition") == "cheap_rejected":
        need(any(checks[k] is False for k in CHEAP) and value["accepted"] is False
             and all(checks[k] is None and status[k] == "not_evaluated" for k in EXPENSIVE)
             and value.get("actual_root_gain") is None, "cheap_false_only_short_circuit")
    else:
        need(value.get("disposition") in ("accepted", "evaluated_rejected")
             and all(type(checks[k]) is bool and status[k] == "evaluated" for k in CHECKS)
             and value["accepted"] is all(checks.values())
             and (value["disposition"] == "accepted") is value["accepted"]
             and all(checks[k] for k in CHEAP), "complete_original_five_gate_decision")
    need(value.get("rejected_by") == sorted(k for k in CHECKS if checks[k] is False)
         and value.get("real_holdout_qualified") is False
         and value.get("production_adopted") is False, "complete_rejection_scope")
    return value["accepted"]


def assess(summary, proposed):
    need(proposed["qualified"] is True and summary["seed"] == proposed["seed"]
         and summary["schema"] == "hepta.root-law-bias.staged-actual-acceptance.v1"
         and summary["rows"] == 512 and type(summary["input_ids"]) is list
         and len(summary["input_ids"]) == len(set(summary["input_ids"])) == 512
         and summary["integer_MAC_identity_verified"] is True
         and fraction(summary["mean_integer_MAC_delta"]) == fraction(summary["mean_delta"]["macs"]),
         "complete_actual_training_rows_before_stage_decision")
    cheap = dict(mean_quality_nondecrease=fraction(summary["mean_delta"]["quality"]) >= 0,
                 mean_pixel_error_nonincrease=fraction(summary["mean_delta"]["pixel_error"]) <= 0,
                 mean_path_MAC_nonincrease=fraction(summary["mean_delta"]["macs"]) <= 0)
    need(summary["cheap_actual_checks"] == cheap
         and all(type(v) is bool for v in summary["cheap_actual_checks"].values()),
         "actual_cheap_gates_match_exact_means")
    prediction = fraction(slot(proposed)["actual_directional_products"][0])
    need(prediction > 0, "positive_actual_word_reference_prediction")
    if all(cheap.values()):
        need(summary["CE_evaluation_status"] == "evaluated"
             and summary["CE_rows_completed"] == 512, "all_original_CE_rows_before_acceptance")
        value = original_assess(summary, proposed)
        value.update(disposition="accepted" if value["accepted"] else "evaluated_rejected",
                     check_evaluation={k: "evaluated" for k in CHECKS})
    else:
        need(summary["CE_evaluation_status"] == "not_evaluated" and summary["CE_rows_completed"] == 0
             and all(summary[k] is None for k in ("root_moment", "root_net_CE", "root_net_CE_gain",
                 "mean_conditional_net_CE_gain", "independent_acceptance_checks",
                 "accepted_for_retained_training_domain"))
             and all(summary[table][key] is None for table in ("negative_rows", "negative_counts")
                     for key in ("CE_upper_negative", "CE_lower_nonpositive")),
             "no_fabricated_CE_values_or_negative_rows")
        value = dict(checks={**cheap, **{k: None for k in EXPENSIVE}},
            check_evaluation={**{k: "evaluated" for k in CHEAP},
                              **{k: "not_evaluated" for k in EXPENSIVE}},
            disposition="cheap_rejected", accepted=False, actual_root_gain=None,
            reference_prediction=record(prediction), armijo_rhs=record(prediction / F(4)),
            finite_search_success_guaranteed=False, actual_qplus_gradient_claimed=False,
            real_holdout_qualified=False, production_adopted=False)
    value["rejected_by"] = sorted(k for k, flag in value["checks"].items() if flag is False)
    validate_decision(value)
    return value
