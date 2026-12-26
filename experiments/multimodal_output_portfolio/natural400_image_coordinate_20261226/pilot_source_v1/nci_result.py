"""Plain public summary; full owners and every raw return remain in frames."""
from nhp_result import plain
from nhp_owner import inventory
from nci_contract import PROFILE

def summary(outcome, meter, restored_C, selected_provenance, pure_gate):
    return plain({
        "schema": PROFILE + ".result", "passed": outcome["passed"],
        "accepted_any": outcome["accepted_any"], "accepted_rounds": outcome["accepted_rounds"],
        "original_C_owner_identity": restored_C["owner"].identity,
        "starting_owner_identity": outcome["starting_owner"].identity,
        "selected_owner_identity": outcome["selected_owner"].identity,
        "selected_parameters": inventory(outcome["selected_owner"]),
        "parameter_words": 825327, "allowed_edit_words_per_round": 17,
        "predeclared_coordinates": (792, 795, 888, 891), "fixed_rounds": 2,
        "initial_comparison": outcome["initial_check"],
        "initial_real_certificate": outcome["initial_real_certificate"],
        "steps": outcome["steps"],
        "final_current_real_feasible": outcome["final_current_real_feasible"],
        "historical_B_word": outcome["historical_B_word"],
        "historical_real_net_rewards": outcome["historical_real_net_rewards"],
        "final_actual_net_rewards": outcome["final_actual_net_rewards"],
        "initial_actual_tree_capture": outcome["initial_actual_tree_capture"],
        "final_actual_tree_capture": outcome["final_actual_tree_capture"],
        "final_actual_emission_capture": outcome["final_actual_emission_capture"],
        "final_actual_CE": outcome["final_actual_static_objective"].external_ce,
        "final_actual_NDU": outcome["final_actual_static_objective"].recursive_ndu,
        "baseline_binding_identity": outcome["baseline_binding_identity"],
        "original_C_provenance": restored_C["original_C_provenance"],
        "original_selected_provenance": selected_provenance,
        "prior_pure18_gate": pure_gate,
        "counts": outcome["counts"], "actual_counts": meter.record(),
        "floating_work": outcome["floating_work"],
        "bank_postcheck": outcome["bank_postcheck"],
        "outer_success_required_before_selected_owner_use": True,
        "fatal_fallback_is_pre_run_owner_only": True,
        "ordinary_rejection_retains_current": True,
        "initial_overlap_does_not_stop_fixed_rounds": True,
        "exact_real_discrete_argmin_claimed": False,
        "new_dynamic_or_generalization_claim": False,
        "new_initializers": 0, "new_foundation_forwards": 0,
        "new_qvi_ticks": 0, "new_reverse_calls": 0, "new_c0_calls": 0,
        "old_qualification_replays": 0, "new_eval_bank_reads": 0, "new_QP_solves": 0,
        "same_candidate_owner_static_evaluated": True})
