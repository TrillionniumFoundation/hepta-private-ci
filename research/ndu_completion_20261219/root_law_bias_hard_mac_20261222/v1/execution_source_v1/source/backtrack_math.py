"""Hard-MAC saved weak-profile certificate and fixed actual steps; no optimizer or model."""
from fractions import Fraction as F
import hashlib
import struct
from exact_cost import need,number as fraction,record,word
from direction_certificate import certificate,zero_optimum
from candidate_gate import candidate as stored_candidate,inner_actual_gates

SEEDS=(7103,8207,9301)


def admit(saved):
    need(saved["schema"]=="hepta.hard-mac.direction-certificate.v1"
         and type(saved["seed"]) is int and saved["seed"] in SEEDS,"hard_MAC_direction_schema")
    lp=saved["LP"]
    gradients=[tuple(fraction(v) for v in row) for row in saved["gradients"]]
    cost=tuple(fraction(v) for v in saved["cost_gradient"])
    primal=tuple(fraction(v) for v in lp["primal"])
    dual=tuple(fraction(v) for v in lp["dual"])
    proof=certificate(*gradients,cost,F(1,16),(F(0),)*3,primal,dual)
    value=fraction(proof["optimal_value"])
    polar=zero_optimum(*gradients,cost,F(1,16),dual) if value==0 else None
    need(len(gradients)==3 and value>=0 and lp["complete"] is True
         and lp["schema"]=="hepta.hard-mac.exact-weak-box-LP.v1"
         and lp["profile"]=="weak_quality_pixel_cost"
         and fraction(lp["radius"])==F(1,16) and list(map(fraction,lp["margins"]))==[F(0)]*3
         and lp["certificate"]==proof and lp["zero_optimum_certificate"]==polar
         and lp["model_calls"]==lp["reverse_api_calls"]==0,"full_exact_weak_profile_certificate")
    original=saved["original_bias_hex"]
    need(type(original) is list and len(original)==64,"complete_original_bias_words")
    for value in original:
        word(value)
    return dict(seed=saved["seed"],original_bias_hex=original,gradients=gradients+[cost],
                direction=primal,positive=fraction(proof["optimal_value"])>0,proof=proof)


def candidate(admitted,k):
    proposed=stored_candidate(admitted["original_bias_hex"],admitted["direction"],admitted["gradients"],k)
    proposed.update(schema="hepta.root-law-bias.hard-mac-candidate.v1",seed=admitted["seed"],
        qualified=proposed["algebraically_eligible"] and admitted["positive"],
        actual_directional_products=proposed["actual_products"],new_gradient_calls=0,
        no_positive_reference_direction=not admitted["positive"])
    raw=struct.pack("<64d",*[float.fromhex(value) for value in proposed["proposed_bias_hex"]])
    proposed["candidate_bias_sha256"]=hashlib.sha256(raw).hexdigest()
    return proposed


def match_saved(proposed,saved):
    need(proposed==saved,"entire_frozen_S2_candidate_single_round_words")


def assess(summary,proposed):
    need(proposed["qualified"] is True and summary["seed"]==proposed["seed"],"complete_qualified_seed")
    prediction=fraction(proposed["actual_directional_products"][0])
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
