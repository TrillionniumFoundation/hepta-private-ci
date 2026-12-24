"""Use the original actual five gates with the full 96-word root prediction."""
from fractions import Fraction as F
import time
from backtrack_math import need, fraction, record
from candidate_gate import inner_actual_gates
from staged_decision import CHEAP, EXPENSIVE, CHECKS, validate_decision
from e96_pair_slot import Work, read_record


def assess(summary,proposed,observation):
    need(type(observation) is dict and not observation,"fresh_E96_decision_observation")
    work=Work("read_robust_actual_word_Armijo_reference");wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    try:
        need(proposed["schema"]=="hepta.e96.robust-vertex.word-slot.v1"
             and proposed["qualified"] is True and summary["seed"]==proposed["seed"]
             and summary["schema"]=="hepta.root-law-bias.staged-actual-acceptance.v1"
             and proposed["all_original_rows_rechecked_on_actual_stored_step"] is True
             and proposed["reference_rows_checked"]==2048
             and summary["input_ids"]==proposed["input_ids"]
             and summary["rows"]==512 and type(summary["input_ids"]) is list
             and len(summary["input_ids"])==len(set(summary["input_ids"]))==512
             and summary["integer_MAC_identity_verified"] is True
             and fraction(summary["mean_integer_MAC_delta"])==fraction(summary["mean_delta"]["macs"]),
             "complete_same_actual_E96_training_rows")
        prediction=read_record(proposed["root_reference_prediction"],work,32768)
        work.need(prediction>0,"full_96_positive_root_prediction")
        threshold=work.div(prediction,work.checked(F(4)))
        work.need(threshold==read_record(proposed["armijo_reference_threshold"],work,32768),
                  "same_full_96_quarter_Armijo")
        cheap=dict(mean_quality_nondecrease=fraction(summary["mean_delta"]["quality"])>=0,
                   mean_pixel_error_nonincrease=fraction(summary["mean_delta"]["pixel_error"])<=0,
                   mean_path_MAC_nonincrease=fraction(summary["mean_delta"]["macs"])<=0)
        need(summary["cheap_actual_checks"]==cheap
             and all(type(v) is bool for v in summary["cheap_actual_checks"].values()),
             "same_exact_actual_cheap_gates")
        if all(cheap.values()):
            need(summary["CE_evaluation_status"]=="evaluated" and summary["CE_rows_completed"]==512,
                 "all_fresh_original_CE_rows")
            actual=inner_actual_gates(summary,prediction)
            checks=actual["gates"]
            old={k:checks[k] for k in ("root_net_CE_strict_increase","mean_quality_nondecrease",
                                     "mean_pixel_error_nonincrease")}
            need(summary["independent_acceptance_checks"]==old
                 and summary["accepted_for_retained_training_domain"] is all(old.values()),
                 "original_three_summary_gates_unchanged")
            checks["actual_reference_Armijo_quarter"]=checks.pop("reference_Armijo")
            accepted=all(checks.values())
            value=dict(checks=checks,check_evaluation={k:"evaluated" for k in CHECKS},
                       accepted=accepted,disposition="accepted" if accepted else "evaluated_rejected",
                       actual_root_gain=dict(summary["root_net_CE_gain"]))
        else:
            need(summary["CE_evaluation_status"]=="not_evaluated" and summary["CE_rows_completed"]==0
                 and all(summary[k] is None for k in ("root_moment","root_net_CE","root_net_CE_gain",
                     "mean_conditional_net_CE_gain","independent_acceptance_checks",
                     "accepted_for_retained_training_domain"))
                 and all(summary[table][key] is None for table in ("negative_rows","negative_counts")
                         for key in ("CE_upper_negative","CE_lower_nonpositive")),
                 "cheap_rejection_retains_unknown_CE")
            value=dict(checks={**cheap,**{k:None for k in EXPENSIVE}},
                       check_evaluation={**{k:"evaluated" for k in CHEAP},
                                         **{k:"not_evaluated" for k in EXPENSIVE}},
                       accepted=False,disposition="cheap_rejected",actual_root_gain=None)
        value.update(reference_prediction=record(prediction),armijo_rhs=record(threshold),
            reference_parameter_dimension=96,finite_search_success_guaranteed=False,
            actual_qplus_gradient_claimed=False,real_holdout_qualified=False,production_adopted=False)
        value["rejected_by"]=sorted(k for k,v in value["checks"].items() if v is False)
        validate_decision(value)
        work.time_check()
        observation.update(complete=True,status="assessed")
        return value
    except BaseException as error:
        observation.update(complete=False,status="unresolved_incomplete",
                           failure=dict(type=type(error).__name__,message=str(error)))
        raise
    finally:
        observation.update(reference_reads=work.report(),wall_ns=time.perf_counter_ns()-wall,
                           cpu_ns=time.process_time_ns()-cpu,
                           original_actual_metric_arithmetic_changed=False)
