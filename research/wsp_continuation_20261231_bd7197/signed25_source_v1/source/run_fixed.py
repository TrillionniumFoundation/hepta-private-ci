"""One proposed signed25 computation, conditional on a separately qualified gate.

This is a callable scientific kernel, not a process owner. A new reviewed owner,
actual runtime/source/input binding and external terminal remain prerequisites.
"""
import hashlib
import json
import time
from . import saved_inputs as S
from . import signed_problem as B
from . import exact_lp25 as P
from . import independent_check25 as C

def _need(ok, code):
    if not ok:
        raise ValueError(code)

CHEAP_RESULT = {"bytes":11965,"sha256":"4c819cb15f4bc10b401b0a10b4b70f39ded5524ab527bac551b9ba8d494c94b1"}

def cheap_gate(raw, descriptor, emit, guard):
    """Read the completed cheap result; never recompute its bound or call an LP."""
    guard()
    _need(descriptor == CHEAP_RESULT, "EXACT_COMPLETED_SPARSE_RESULT")
    _need(type(descriptor) is dict and set(descriptor) == {"bytes","sha256"},
          "FROZEN_CHEAP_RESULT_DESCRIPTOR")
    _need(type(descriptor["bytes"]) is int and 0 < descriptor["bytes"] <= 131072
          and type(descriptor["sha256"]) is str and len(descriptor["sha256"]) == 64,
          "CHEAP_RESULT_IDENTITY_BOUND")
    _need(type(raw) is bytes and len(raw) == descriptor["bytes"]
          and hashlib.sha256(raw).hexdigest() == descriptor["sha256"],
          "COMPLETE_CHEAP_RESULT_SHA")
    record = json.loads(raw, object_pairs_hook=S._pairs, parse_int=S._meta_int,
                        parse_float=S._no_float, parse_constant=S._no_float)
    _need(type(record) is dict
          and record.get("schema") == "hepta.train30.post-release-sparse-check.result.v1"
          and record.get("weighted_identity_pass") is True
          and record.get("actual_backend_qualified") is False, "COMPLETED_SPARSE_IDENTITY_RESULT")
    signed = record["signed_cone"]
    _need(type(signed) is dict and signed.get("signed_model_solved") is False
          and signed.get("requires_true_absolute_cost_and_signed_guard_formula") is True,
          "TRUE_SIGNED_BOUND_SCOPE")
    value = signed["signed12_absolute_budget_upper"]
    _need(type(value) is dict and set(value) == {"numerator","denominator"}, "BOUND_RATIONAL_WIRE")
    numerator, denominator = value["numerator"],value["denominator"]
    _need(type(numerator) is str and 0 < len(numerator) <= 10000
          and type(denominator) is str and 0 < len(denominator) <= 10000,
          "BOUND_TEXT_LIMIT")
    digits = numerator[1:] if numerator.startswith("-") else numerator
    _need(digits and digits.isascii() and digits.isdecimal()
          and (len(digits) == 1 or digits[0] != "0")
          and numerator != "-0" and denominator.isascii() and denominator.isdecimal()
          and denominator[0] != "0", "CANONICAL_BOUND_INTEGER_TEXT")
    negative = numerator.startswith("-")
    _need(type(signed["strictly_negative"]) is bool and signed["strictly_negative"] == negative,
          "SAVED_BOUND_SIGN_CONSISTENCY")
    interpretation = "SIGNED12_EXCLUDED_BY_THIS_BOUND" if negative else "NOT_EXCLUDED_FEASIBILITY_UNKNOWN"
    _need(signed["interpretation"] == interpretation, "SAVED_BOUND_INTERPRETATION")
    observation = {"schema":"hepta.train30.signed12.cheap-result-gate.v1",
                   "complete_result_identity":dict(descriptor),
                   "saved_signed_bound":value, "saved_signed_bound_negative":negative,
                   "interpretation":interpretation, "cheap_JSON_parses":1,
                   "cheap_bound_recomputations":0, "new_LP_calls":0}
    emit("CHEAP_RESULT_GATE", observation)
    return negative, observation

def run_fixed(raw_inputs, cheap_raw, cheap_descriptor, approval, *, deadline, guard, emit):
    """No retry, Phase I, basis warm start, relaxed budget, rounding or scoring."""
    _need(type(approval) is dict
          and approval.get("root_actual_cheap_outer_success_verified") is True
          and approval.get("root_source_runtime_input_binding_verified") is True
          and approval.get("cheap_result_sha256") == cheap_descriptor["sha256"],
          "ROOT_ACTUAL_CHEAP_AND_INPUT_BINDING_REQUIRED")
    negative, gate = cheap_gate(cheap_raw, cheap_descriptor, emit, guard)
    if negative:
        result = {"schema":"hepta.train30.signed12.result.v1",
                  "status":"CANCELLED_SIGNED_LP_BY_PREEXISTING_NEGATIVE_BOUND",
                  "cheap_gate":gate, "new_LP_calls":0, "new_KKT_checks":0,
                  "saved_joint_words_decoded":0, "F32_materialized":False,
                  "actual_backend_qualified":False, "full_trajectory_NDU_evaluated":False}
        emit("SIGNED25_CANCELLED_WITHOUT_INPUT_DECODE", result)
        return result
    _need(approval.get("scientific_execution_admitted") is True
          and approval.get("one_new_LP_only") is True, "NEW_EXECUTION_ADMISSION_REQUIRED")
    state = {"phase":"INPUT_DECODE","new_LP_calls_entered":0,"new_LP_calls_returned":0,
             "new_KKT_checks_returned":0}
    emit("SIGNED25_INTENT", dict(state, dimension=25, rows=399, iteration_cap=128))
    try:
        setup_deadline = min(deadline, time.monotonic()+20.0)
        data = S.decode(raw_inputs,setup_deadline,guard)
        emit("SAVED_INPUTS_CHECKED", {"raw_identities":data["raw_identities"],
             "counts":data["decoder_counts"], "old48_word_descriptors":data["old48_words"],
             "retained_original_indices":data["retained_original_indices"],
             "removed_original_indices":data["removed_original_indices"]})
        state["phase"] = "DOMAIN_CONSTRUCTION"
        build_ar = P.Arithmetic(setup_deadline,guard)
        problem = B.build(data,build_ar)
        emit("SIGNED25_PROBLEM", problem)
        state["phase"] = "INDEPENDENT_DOMAIN_CHECK"
        check = C.Check(setup_deadline,guard)
        verified_problem = C.verify_problem(data,problem,check)
        emit("SIGNED25_DOMAIN_CHECKED", {"counts":dict(check.counts),
             "shared_strict_byte_decoder":True,"independent_algebraic_rows":399,
             "feasible_start_is_not_required_to_be_vertex":True})
        state["phase"] = "ONE_LP"
        lp_deadline = min(deadline-10.0, time.monotonic()+70.0)
        _need(lp_deadline > time.monotonic(), "LP_AND_FINAL_CHECK_WINDOW")
        ar = P.Arithmetic(lp_deadline,guard)
        state["new_LP_calls_entered"] = 1
        proposal = P.maximize_last(problem["rows"],problem["anchor"],ar,emit,iteration_cap=128)
        state["new_LP_calls_returned"] = 1
        emit("SIGNED25_PROPOSAL",proposal)
        ar.due()
        state["phase"] = "INDEPENDENT_RESULT_CHECK"
        check.deadline = min(deadline, time.monotonic()+10.0)
        checked = C.check_result(verified_problem,proposal,check)
        state["new_KKT_checks_returned"] = int(checked["optimality_verified"])
        emit("SIGNED25_INDEPENDENT_RESULT",checked)
        check.due()
        result = {"schema":"hepta.train30.signed12.result.v1",
                  "status":"COMPLETE_EXACT_LP" if checked["optimality_verified"] else checked["status"],
                  "cheap_gate":gate,"interpretation":C.interpret(checked),
                  "primal_lower_bound":checked["primal_lower_bound"],
                  "dual_upper_bound":checked["dual_upper_bound"],
                  "positive_dual_support":checked["positive_dual_support"],
                  "counts":{"control":dict(state),"decode":data["decoder_counts"],
                            "build":dict(build_ar.counts),"LP":dict(ar.counts),
                            "independent_check":dict(check.counts)},
                  "optimizer_attempts":1,"automatic_retry":False,
                  "model_calls":0,"score_calls":0,"gradient_calls":0,"RNG_calls":0,
                  "new_labels":0,"F32_candidates_created":0,
                  "old_original379_domain_unchanged":False,
                  "declared_new_signed_abs_domain":True,
                  "actual_backend_qualified":False,"full_trajectory_NDU_evaluated":False}
        emit("SIGNED25_RESULT",result)
        return result
    except BaseException as exc:
        # The reviewed owner must retain any already committed prefix and external
        # terminal. This callback can itself fail and is not guaranteed by a catch.
        try:
            emit("SIGNED25_FAILURE_PREFIX",dict(state,error_type=type(exc).__name__,
                 automatic_retry=False,completed_KKT_not_inferred=True))
        except BaseException:
            pass
        raise
