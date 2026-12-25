"""Verify saved strict proof/wrappers; five endpoint gates retain their original arithmetic."""
from fractions import Fraction as F
import time
from exact_cost import need,number as fraction,record
from candidate_gate import inner_actual_gates
from margin_certificate import ProofArithmetic,parse_record,verify_saved,identical
from strict_slots import word,verify as verify_slot
from strict_contract import SEEDS,OLD_DIRECTION_PUBLICATION,observed

def admit(saved,original,original_pin,proof_pin,observation):
    need(type(observation) is dict and not observation,"fresh_direction_admission")
    wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    work=ProofArithmetic();observation.update(input_parse={},independent_proof={})
    try:
        need(type(saved) is dict and set(saved)=={"schema","seed","original_reference",
             "source_publication","original_bias_hex","gradients","cost_gradient","LP"}
             and saved["schema"]=="hepta.strict-margin.direction-certificate.v1"
             and type(saved["seed"]) is int and saved["seed"] in SEEDS,
             "closed_strict_direction_certificate")
        reference=saved["original_reference"]
        need(set(reference)=={"path","bytes","sha256","cost_source"}
             and {k:reference[k] for k in ("bytes","sha256")}==original_pin
             and reference["cost_source"]==original["cost_source"]
             and saved["source_publication"]==OLD_DIRECTION_PUBLICATION
             and original["schema"]=="hepta.hard-mac.direction-certificate.v1"
             and type(original["seed"]) is int and original["seed"]==saved["seed"]
             and all(identical(saved[k],original[k]) for k in
                 ("original_bias_hex","gradients","cost_gradient")),
             "same_original_reference_gradients_cost_bias_and_provenance")
        need(type(saved["gradients"]) is list and len(saved["gradients"])==3
             and all(type(row) is list and len(row)==64 for row in saved["gradients"])
             and type(saved["cost_gradient"]) is list and len(saved["cost_gradient"])==64,
             "complete_four_saved_reference_vectors")
        gradients=tuple(tuple(parse_record(v,work) for v in row)
                        for row in saved["gradients"]+[saved["cost_gradient"]])
        original_bias=saved["original_bias_hex"]
        need(type(original_bias) is list and len(original_bias)==64,"complete_original_bias")
        for value in original_bias:word(value,work)
        observation["input_parse"].update(complete=True,status="parsed",fraction_checks=work.report(),
            wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu)
        lp=saved["LP"];proof=lp["certificate"]
        need(lp["schema"]=="hepta.hard-mac.strict-reference-margin.v1"
             and lp["complete"] is True and type(lp["model_calls"]) is int
             and lp["model_calls"]==0 and type(lp["reverse_api_calls"]) is int
             and lp["reverse_api_calls"]==0,"saved_strict_LP_scope")
        status=verify_saved(*gradients,proof,observation["independent_proof"])
        need(lp["status"]==status and status in
             {"positive_reference_margin","no_common_strict_reference_direction"},
             "independent_reference_status")
        observation.update(complete=True,status=status)
        return dict(seed=saved["seed"],original_bias_hex=original_bias,gradients=gradients,
            positive=status=="positive_reference_margin",status=status,proof=proof,
            proof_pin=proof_pin,reference_input=reference)
    except BaseException as error:
        observation.update(complete=False,status="unresolved_incomplete",
            failure=dict(type=type(error).__name__,message=str(error)))
        raise
    finally:
        if "complete" not in observation["input_parse"]:
            observation["input_parse"].update(complete=False,status="unresolved_incomplete",
                fraction_checks=work.report(),wall_ns=time.perf_counter_ns()-wall,
                cpu_ns=time.process_time_ns()-cpu)
        observation.update(wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu)

def candidate(admitted,k,saved,observation):
    need(type(k) is int and 0<=k<8 and type(observation) is dict and not observation,
         "fixed_slot_and_fresh_observation")
    common=dict(schema="hepta.strict-margin.stored-slot.v1",seed=admitted["seed"],k=k,
        reference_input=admitted["reference_input"],proof_file=admitted["proof_pin"],
        endpoint_evaluated=False,new_gradient_calls=0)
    need(type(saved) is dict,"stored_wrapper_object")
    if admitted["positive"]:
        need(type(saved.get("slot")) is dict,"explicit_saved_slot_required")
        qualified=verify_slot(admitted["original_bias_hex"],admitted["proof"],admitted["gradients"],
                              k,saved["slot"],observation)
        observed(saved["producer"],"formed",qualified)
        observed(saved["independent"],"verified",qualified)
        need(identical(saved["independent"]["fraction_checks"],observation["fraction_checks"]),
             "same_saved_independent_slot_check_count")
        expected=common|dict(status="formed",producer=saved["producer"],independent=saved["independent"],
                             slot=saved["slot"],qualified=qualified)
    else:
        expected=common|dict(status="not_formed_no_positive_reference_margin",qualified=False,
            reason=admitted["status"],quantized_global_impossibility_claimed=False)
        observation.update(complete=True,status="not_formed_no_positive_reference_margin",
            wall_ns=0,cpu_ns=0,no_slot_verification_called=True)
    need(identical(saved,expected),"entire_saved_strict_wrapper_exact_types")
    return saved

def no_direction(proposed):
    need(proposed["schema"]=="hepta.strict-margin.stored-slot.v1"
         and proposed["status"] in {"formed","not_formed_no_positive_reference_margin"},
         "known_saved_slot_disposition")
    absent=proposed["status"]=="not_formed_no_positive_reference_margin"
    if absent:
        need(proposed["qualified"] is False
             and proposed["reason"]=="no_common_strict_reference_direction"
             and proposed["quantized_global_impossibility_claimed"] is False,
             "separate_reference_only_zero_margin_disposition")
    return absent

def slot(proposed):
    need(proposed["schema"]=="hepta.strict-margin.stored-slot.v1"
         and proposed["status"]=="formed" and type(proposed["seed"]) is int
         and proposed["seed"] in SEEDS and type(proposed["k"]) is int and 0<=proposed["k"]<8
         and type(proposed["qualified"]) is bool and proposed["endpoint_evaluated"] is False
         and type(proposed["new_gradient_calls"]) is int and proposed["new_gradient_calls"]==0,
         "explicit_formed_stored_slot_wrapper")
    value=proposed["slot"]
    need(value["schema"]=="hepta.strict-reference-margin.slot.v1"
         and type(value["k"]) is int and value["k"]==proposed["k"]
         and value["qualified"] is proposed["qualified"] and value["endpoint_evaluated"] is False,
         "matching_explicit_slot")
    return value

def assess(summary,proposed):
    need(proposed["qualified"] is True and summary["seed"]==proposed["seed"],"complete_qualified_seed")
    prediction=fraction(slot(proposed)["actual_directional_products"][0])
    actual=inner_actual_gates(summary,prediction)
    checks=actual["gates"]
    old={k:checks[k] for k in ("root_net_CE_strict_increase","mean_quality_nondecrease",
                              "mean_pixel_error_nonincrease")}
    need(summary["independent_acceptance_checks"]==old
         and summary["accepted_for_retained_training_domain"] is all(old.values())
         and summary["integer_MAC_identity_verified"] is True
         and fraction(summary["mean_integer_MAC_delta"])==fraction(summary["mean_delta"]["macs"]),
         "original_three_gates_and_full_actual_integer_cost_identity")
    checks["actual_reference_Armijo_quarter"]=checks.pop("reference_Armijo")
    return dict(checks=checks,accepted=all(checks.values()),actual_root_gain=dict(summary["root_net_CE_gain"]),
        reference_prediction=record(prediction),armijo_rhs=record(prediction/F(4)),
        finite_search_success_guaranteed=False,actual_qplus_gradient_claimed=False,
        real_holdout_qualified=False,production_adopted=False)
