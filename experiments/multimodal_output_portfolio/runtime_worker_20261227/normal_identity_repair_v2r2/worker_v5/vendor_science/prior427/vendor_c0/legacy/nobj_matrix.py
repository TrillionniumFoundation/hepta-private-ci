"""Fixed objective/terminal/original-bank qualification; no adaptive cases."""
A_CASES=(
 "gross_direction_both_objectives","moment_direction_both_objectives",
 "actor_weight_direction_both_objectives","kernel_weight_direction_both_objectives",
 "body_direction_both_objectives","isolated_preference_state_direction",
 "forced_emit_and_zero_independent_head_bars","local_preference_full400_layout",
 "fees_and_physical_reach","two_complete_physical_vjps",
 "reject_nonfinite_gross","reject_nonpositive_moment","reject_missing_terminal_path",
 "reject_other_tree_objective","reject_changed_objective","reject_unknown_objective",
 "reject_equal_state_unequal_continuation","retain_request_callback_failure",
 "retain_returned_callback_failure")
B_CASES=(
 "static_actual_fee_and_ce","pair_row0_algebra","pair_row1_algebra",
 "conditional_score_bar_algebra","proposal_consumer_bars","static_proposal_physical_vjp",
 "exact_fraction_snapshot","reject_epsilon_shape","reject_zero_sigma",
 "reject_changed_pair","reject_invalid_sign","reject_target_probability_mass",
 "reject_target_order","reject_pair_fee","reject_other_head_mean",
 "reject_mixed_pair_count","reject_mixed_scales","reject_proposal_as_actual",
 "reject_actual_tree_binding","reject_actual_fee")
C_CASES=(
 "original_manifest","complete_train_observations","complete_exposed_eval_observations",
 "reject_targets_before_emissions","reject_other_split_tree",
 "reject_incomplete_modality_return","complete_generations_then_targets_and_scores",
 "complete_original_postcheck")
H=2.**-13
ATOL,RTOL=1e-8,2e-5
EXPECTED={
 "fixture_build":(1,1,0),"c0_adapter_construct":(1,1,0),
 "input_owner":(1,1,0),"head_owner":(1,1,0),"core_owner":(6,6,0),
 "kernel_owner":(2,2,0),"synthetic_target_build":(1,1,0),
 "fixed_epsilon_fixture":(1,1,0),"bank_construct":(1,1,0),
 "tree_forward":(11,11,0),"q_rollout":(160,160,0),"q_step":(2560,2560,0),
 "q_initial":(11,11,0),"input_forward":(11,11,0),
 "composed_forward":(171,171,0),"readout_forward":(171,171,0),
 "actor":(171,171,0),"kernel_forward":(80,80,0),
 "tree_pullback":(3,3,0),"q_pullback":(40,40,0),
 "q_initial_pullback":(3,3,0),"input_pullback":(3,3,0),
 "head_pullback":(43,43,0),"readout_pullback":(43,43,0),
 "kernel_pullback":(20,20,0),
 "c0_forward":(113,113,0),"c0_reverse":(10,10,0),
 "compose":(22,22,0),"serialize":(88,88,0),"decode":(320,320,0),
 "score_leaf":(26,26,0),"score_tree":(3,3,0),
 "memory_admit":(64,64,0),"bank_observations":(2,2,0),
 "bank_targets":(5,2,3),"bank_postcheck":(1,1,0),
 "conditional_actual":(23,22,1),"emit_all":(3,3,0),
 "objective_independent":(17,11,6),"objective_actual":(6,3,3),
 "objective_proposal":(4,1,3),"objective_cotangents":(9,6,3),
 "proposal_pair":(6,4,2),"proposal_compose":(6,4,2),
 "proposal_output_bars":(5,2,3)}
def total_calls(record):
 result={}
 for name,row in record["calls"].items():
  label=name.split(":",1)[1]
  out=result.setdefault(label,{key:0 for key in row})
  for key,value in row.items():out[key]+=value
 return result
