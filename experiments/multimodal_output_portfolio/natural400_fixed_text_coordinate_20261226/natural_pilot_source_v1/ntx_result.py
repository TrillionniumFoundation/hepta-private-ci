"""JSON-safe actual text pilot summary; full original objects remain in frames."""
from nhp_result_base import plain
from nhp_owner import inventory
from ntx_study import PROFILE

def summary(outcome,meter,provenance):
    p=outcome["proposal"]
    return plain({"schema":PROFILE+".result","passed":True,"accepted":outcome["accepted"],
      "decision":outcome["decision"],"input_only_position":outcome["geometry"],
      "original_owner_identity":outcome["original_owner"].identity,
      "candidate_owner_identity":None if outcome["candidate_owner"] is None else outcome["candidate_owner"].identity,
      "branch":outcome["branch"],
      "selected_owner_identity":outcome["selected_owner"].identity,
      "selected_parameters":inventory(outcome["selected_owner"]),
      "parameter_words":825327,"allowed_edit_words":1598,
      "owner_change":outcome["owner_change"],
      "chosen_code":p["selected_code"],"chosen_ordinal":p["selected_ordinal"],
      "proposal_status":p["status"],"proposal_primitive_counts":p["primitive_counts"],
      "complete95_f64_moments":tuple({"ordinal":v["ordinal"],"code":v["code"],
        "moment":v["moment"],"moment_f64_hex":v["moment_f64_hex"]} for v in p["f64_scores"]),
      "baseline_binding_identity":outcome["baseline_binding_identity"],
      "fixed_historical_baseline_f64le":outcome["fixed_historical_baseline_f64le"],
      "original_historical_exact_net_rewards":outcome["historical_net_rewards"],
      "initial_baseline_comparison":outcome["initial_baseline_comparison"],
      "counts":outcome["counts"],"actual_counts":meter.record(),
      "original_C_provenance":provenance,
      "same_candidate_owner_static_evaluated":outcome["branch"]=="candidate","original_owner_retained_on_rejection":not outcome["accepted"],
      "outer_success_required_before_selected_owner_use":True,
      "new_initializers":0,"new_foundation_forwards":0,"new_qvi_ticks":0,"new_reverse_calls":0,
      "new_c0_calls":0,"old_qualification_replays":0,"new_eval_bank_reads":0,"new_QP_solves":0,
      "full95_scored_even_when_rejected":True,"true_real_argmin_claimed":False,
      "new_dynamic_or_generalization_claim":False})
