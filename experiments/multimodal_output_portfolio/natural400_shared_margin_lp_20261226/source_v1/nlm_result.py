"""Complete decision summary; full solver and exact row originals remain framed."""
from nhp_result_base import plain
from nhp_owner import inventory
from nhp_contract import word
from nlm_study import PROFILE
from nlm_solver import json_words

def cert_public(c):
    if c is None:return None
    return {key:c[key] for key in ("role","exact_logits","exact_margins",
        "minimum_exact_margin","certified_margin_lower","all_pairs_positive",
        "open_radius","closed_half_radius","gamma17","underflow_absolute_per_logit",
        "radius_domain","floating_model","actual_BLAS_semantics_proven_by_this_consumer",
        "physical_400_reachability_or_F32_claim","counts")}

def summary(outcome,meter,original_C):
    current=outcome["current"];candidate=outcome["candidate"];data=outcome["feature_binding"]
    result=plain({"schema":PROFILE+".result","passed":True,"accepted":outcome["accepted"],
        "branch":outcome["branch"],"original_owner_identity":outcome["original_owner"].identity,
        "candidate_owner_identity":None if candidate is None else outcome["candidate_owner"].identity,
        "selected_owner_identity":outcome["selected_owner"].identity,
        "selected_parameters":inventory(outcome["selected_owner"]),
        "owner_change":outcome["owner_change"],"parameter_words":825327,"allowed_edit_words":1598,
        "current_check":outcome["current_check"],"decision":outcome["decision"],
        "original_actual_certificate_check":outcome["original_actual_certificate_check"],
        "current_certificate":cert_public(outcome["current_certificate"]),
        "candidate_certificate":cert_public(outcome["candidate_certificate"]),
        "dual_upper":outcome["dual_upper"],"solver_counts":outcome["solver_counts"],
        "feature_binding":data,"labels":data["labels"],
        "current_ce_word":word(current["objective"].external_ce),
        "current_ndu_word":word(current["objective"].recursive_ndu),
        "candidate_ce_word":None if candidate is None else word(candidate["objective"].external_ce),
        "candidate_ndu_word":None if candidate is None else word(candidate["objective"].recursive_ndu),
        "fixed_historical_B_word":outcome["historical_B_word"],
        "historical_C_net_rewards":outcome["historical_C_net_rewards"],
        "prior_exact_real_CE_gate":outcome["prior_exact_real_CE_gate"],
        "original_C_provenance":original_C["original_C_provenance"],
        "current_input_gate":outcome["current_input_gate"],
        "counts":outcome["counts"],"actual_counts":meter.record(),
        "target_order":outcome["target_order"],"bank_postcheck":outcome["bank_postcheck"],
        "original_owner_retained_on_nonadoption":not outcome["accepted"],
        "outer_success_required_before_selected_owner_use":True,
        "old_qualification_replays":0,"new_eval_bank_reads":0,"new_dynamic_forwards":0,
        "new_VJP_calls":0,"new_C0_calls":0,"new_QVI_ticks":0,"new_foundation_forwards":0,
        "quality_gain_claim":False,"optimizer_optimality_claim":False,
        "data_scope":"Only original eight exposed training rows8..15 at fixed j1 and fixed eight labels"})
    result["solver_complete_return"]=json_words(outcome["solver_return"])
    result["solver_inspection"]=json_words(outcome["solver_inspection"])
    return result
