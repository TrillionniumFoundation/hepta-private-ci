#!/usr/bin/env python3
"""Admit the two original Eval process helpers through their actual parents.

This policy classifies exact compiled identities; it does not change a Rust test,
create child environment inputs, or turn a failed historical run into a pass.
"""
import collections
import hashlib
import json
from pathlib import Path
import re
import stat

PACKAGE = "codex-hepta-intelligence-eval"
SCHEMA = "hepta.intelligence-eval.parent-delegated-selection.v2"
ORIGINAL_COMPILED_COUNT = 187
ORIGINAL_COMPILED_IDS_SHA256 = "d32a603eeed9b317ba0d99e619a3de5b96ac63a9d8310034ab406cce61ca6ff4"
ORIGINAL_COMPILED_INVENTORY_SHA256 = "95f2b2f9a6f8380e6704dc471058191d5204ef4dc7188266f363929383c7eef6"
ORIGINAL_COMPILED_IDS = (
    ("codex-hepta-intelligence-eval", "citation_audit::tests::binary_payloads_match_the_python_interchange_vector"),
    ("codex-hepta-intelligence-eval", "citation_audit::tests::independent_signed_judgement_returns_counts_not_authority"),
    ("codex-hepta-intelligence-eval", "citation_audit::tests::omitted_claim_text_missing_citation_and_utf8_split_fail_closed"),
    ("codex-hepta-intelligence-eval", "citation_audit::tests::revocation_and_undelivered_citations_reject_even_signed_positive_verdicts"),
    ("codex-hepta-intelligence-eval", "citation_audit::tests::same_controller_forgery_and_expiry_are_not_independent_acceptance"),
    ("codex-hepta-intelligence-eval", "citation_audit::tests::source_existence_unreviewed_and_abstention_cannot_become_perfect_precision"),
    ("codex-hepta-intelligence-eval", "closure::tests::eval_03_intersects_superiority_safety_retention_and_unlearning"),
    ("codex-hepta-intelligence-eval", "closure::tests::eval_04_rejects_role_collision_and_missing_future_windows"),
    ("codex-hepta-intelligence-eval", "closure::tests::eval_cross_fold_plan_binds_disjoint_lineage_and_final_holdout"),
    ("codex-hepta-intelligence-eval", "closure::tests::evaluation_fails_candidate_when_interval_or_floor_does_not_pass"),
    ("codex-hepta-intelligence-eval", "closure::tests::final_holdout_registry_allows_exact_retry_but_blocks_adaptive_reuse"),
    ("codex-hepta-intelligence-eval", "closure::tests::final_holdout_replay_receipt_is_stable_after_unrelated_registry_growth"),
    ("codex-hepta-intelligence-eval", "closure::tests::freezing_rejects_vacuous_or_invalid_metric_roles"),
    ("codex-hepta-intelligence-eval", "closure::tests::independent_decision_consumes_bound_holdout_receipt"),
    ("codex-hepta-intelligence-eval", "closure::tests::longitudinal_time_tests::evaluator_and_observer_cannot_share_identity_key_credential_or_controller"),
    ("codex-hepta-intelligence-eval", "closure::tests::longitudinal_time_tests::signed_observed_windows_pass_only_with_full_statistical_bundle"),
    ("codex-hepta-intelligence-eval", "closure::tests::longitudinal_time_tests::time_policy_observer_and_future_collection_cannot_be_substituted"),
    ("codex-hepta-intelligence-eval", "closure::tests::longitudinal_time_tests::valid_signatures_do_not_hide_unobserved_overlapping_or_wrong_source_windows"),
    ("codex-hepta-intelligence-eval", "closure::tests::noninferiority_uses_direction_and_includes_the_registered_margin"),
    ("codex-hepta-intelligence-eval", "closure::tests::preregistered_roles_allow_unchanged_safety_and_cost_within_budget"),
    ("codex-hepta-intelligence-eval", "closure::tests::primary_superiority_has_strict_margins_without_q32_subtraction_overflow"),
    ("codex-hepta-intelligence-eval", "closure::tests::role_contracts_cannot_be_changed_reordered_away_or_reused_on_holdout"),
    ("codex-hepta-intelligence-eval", "closure::tests::signed_evaluation_binds_metrics_roles_and_host_identities"),
    ("codex-hepta-intelligence-eval", "durable_holdout::tests::ambiguous_write_fences_the_handle"),
    ("codex-hepta-intelligence-eval", "durable_holdout::tests::consumption_survives_a_distinct_process"),
    ("codex-hepta-intelligence-eval", "durable_holdout::tests::durable_reopen_prevents_holdout_reuse"),
    ("codex-hepta-intelligence-eval", "durable_holdout::tests::fenced_anchor_cas_rejects_stale_replicas_without_mutation"),
    ("codex-hepta-intelligence-eval", "durable_holdout::tests::fenced_anchor_error_after_commit_poisoned_without_local_append"),
    ("codex-hepta-intelligence-eval", "durable_holdout::tests::fenced_capacity_rejects_before_external_reservation"),
    ("codex-hepta-intelligence-eval", "durable_holdout::tests::fenced_reservation_with_failed_local_write_is_fail_closed"),
    ("codex-hepta-intelligence-eval", "durable_holdout::tests::idempotent_retry_does_not_append_and_byte_corruption_rejects"),
    ("codex-hepta-intelligence-eval", "durable_holdout::tests::independent_anchor_rejects_old_backup_and_partial_tail"),
    ("codex-hepta-intelligence-eval", "durable_holdout::tests::lock_binding_cas_and_invalid_plan_do_not_mutate_storage"),
    ("codex-hepta-intelligence-eval", "durable_holdout::tests::owner_drop_releases_lock_with_an_inherited_description"),
    ("codex-hepta-intelligence-eval", "fenced_holdout::tests::indeterminate_write_poison_requires_recovery_and_preserves_history"),
    ("codex-hepta-intelligence-eval", "fenced_holdout::tests::newer_generation_fences_out_the_old_writer"),
    ("codex-hepta-intelligence-eval", "fenced_holdout::tests::stale_or_same_generation_different_fence_cannot_take_over"),
    ("codex-hepta-intelligence-eval", "fenced_holdout::tests::state_digest_changes_on_fence_takeover_without_rewriting_journal_head"),
    ("codex-hepta-intelligence-eval", "fenced_holdout_file::tests::child_process_observes_lock_then_recovers_after_owner_exit"),
    ("codex-hepta-intelligence-eval", "fenced_holdout_file::tests::corrupt_original_locked_file_is_refused_without_rewrite"),
    ("codex-hepta-intelligence-eval", "fenced_holdout_file::tests::locked_file_store_replays_takeover_and_rejects_backup_rollback"),
    ("codex-hepta-intelligence-eval", "fenced_holdout_file::tests::longer_divergent_history_cannot_skip_the_retained_minimum_prefix"),
    ("codex-hepta-intelligence-eval", "fenced_holdout_file::tests::original_locked_file_recovers_and_appends_without_rewriting_prefix"),
    ("codex-hepta-intelligence-eval", "fenced_holdout_file::tests::owner_drop_releases_lock_with_an_inherited_description"),
    ("codex-hepta-intelligence-eval", "holdout_file_lock::unix::tests::only_the_recorded_process_owns_a_lease"),
    ("codex-hepta-intelligence-eval", "holdout_journal::tests::capacity_failure_does_not_consume_holdout_or_break_full_journal_retry"),
    ("codex-hepta-intelligence-eval", "holdout_journal::tests::eval_05_holdout_journal_rejects_stale_head_and_keeps_retry_idempotent"),
    ("codex-hepta-intelligence-eval", "holdout_journal::tests::eval_05_holdout_journal_reopens_exactly"),
    ("codex-hepta-intelligence-eval", "memory_citation_gate::confidence::tests::exact_zero_failure_boundary_requires_more_than_two_hundred_families"),
    ("codex-hepta-intelligence-eval", "memory_citation_gate::confidence::tests::more_failures_cannot_improve_the_decision"),
    ("codex-hepta-intelligence-eval", "memory_citation_gate::confidence::tests::point_precision_is_not_a_lower_confidence_bound"),
    ("codex-hepta-intelligence-eval", "memory_citation_gate::confidence::tests::reject_vacuous_inconsistent_and_unbounded_samples"),
    ("codex-hepta-intelligence-eval", "memory_citation_gate::tests::abstention_cannot_count_as_citation_precision"),
    ("codex-hepta-intelligence-eval", "memory_citation_gate::tests::an_old_census_cannot_outlive_trust_source_withdrawal_or_clock"),
    ("codex-hepta-intelligence-eval", "memory_citation_gate::tests::changed_interval_start_rejects"),
    ("codex-hepta-intelligence-eval", "memory_citation_gate::tests::changed_observation_count_rejects"),
    ("codex-hepta-intelligence-eval", "memory_citation_gate::tests::complete_signed_census_counts_unique_sources_and_is_not_authority"),
    ("codex-hepta-intelligence-eval", "memory_citation_gate::tests::delivery_count_cannot_shrink_the_denominator"),
    ("codex-hepta-intelligence-eval", "memory_citation_gate::tests::duplicate_source_roots_fail"),
    ("codex-hepta-intelligence-eval", "memory_citation_gate::tests::forged_signature_and_generator_as_census_observer_are_rejected"),
    ("codex-hepta-intelligence-eval", "memory_citation_gate::tests::low_precision_fails"),
    ("codex-hepta-intelligence-eval", "memory_citation_gate::tests::missing_audit_cannot_shrink_the_denominator"),
    ("codex-hepta-intelligence-eval", "memory_citation_gate::tests::renamed_source_cut_cannot_shrink_the_denominator"),
    ("codex-hepta-intelligence-eval", "memory_citation_gate::tests::repeated_request_cannot_shrink_the_denominator"),
    ("codex-hepta-intelligence-eval", "memory_citation_gate::tests::signed_micro_precision_above_99_percent_can_still_fail_confidence"),
    ("codex-hepta-intelligence-eval", "memory_citation_gate::tests::signed_perfect_but_small_census_is_not_99_percent_confidence"),
    ("codex-hepta-intelligence-eval", "memory_citation_gate::tests::unobserved_interval_rejects"),
    ("codex-hepta-intelligence-eval", "memory_citation_gate::tests::wrong_experiment_fails"),
    ("codex-hepta-intelligence-eval", "ndu_convergence::tests::independent_signed_evidence_can_issue_accepted_deny_all_certificate"),
    ("codex-hepta-intelligence-eval", "ndu_convergence::tests::spectral_or_residual_failure_rejects_but_missing_support_is_unavailable"),
    ("codex-hepta-intelligence-eval", "ndu_convergence::tests::tampered_evaluator_payload_cannot_self_certify"),
    ("codex-hepta-intelligence-eval", "ndu_well_posedness::tests::complete_signed_independent_evidence_is_accepted_without_authority"),
    ("codex-hepta-intelligence-eval", "ndu_well_posedness::tests::conditional_mean_threshold_and_expiry_fail_closed"),
    ("codex-hepta-intelligence-eval", "ndu_well_posedness::tests::missing_support_is_unavailable_and_failed_assumption_rejects"),
    ("codex-hepta-intelligence-eval", "ope::confidence::tests::common_shock_labels_are_not_independence_evidence"),
    ("codex-hepta-intelligence-eval", "ope::confidence::tests::confidence_plan_requires_prespecified_assumptions_and_budget"),
    ("codex-hepta-intelligence-eval", "ope::confidence::tests::independent_constant_rows_have_nonzero_uncertainty"),
    ("codex-hepta-intelligence-eval", "ope::confidence::tests::merging_dependent_rows_widens_intervals"),
    ("codex-hepta-intelligence-eval", "ope::confidence::tests::multiplicity_and_stricter_alpha_never_narrow_bounds"),
    ("codex-hepta-intelligence-eval", "ope::confidence::tests::outward_integer_radius_has_an_exact_scalar_oracle"),
    ("codex-hepta-intelligence-eval", "ope::confidence::tests::point_estimate_failures_cannot_be_hidden_by_intervals"),
    ("codex-hepta-intelligence-eval", "ope::confidence::tests::rejects_missing_duplicate_unknown_and_single_cluster_assignments"),
    ("codex-hepta-intelligence-eval", "ope::confidence::tests::repeating_rows_within_clusters_does_not_manufacture_precision"),
    ("codex-hepta-intelligence-eval", "ope::confidence::tests::row_and_assignment_order_are_canonical"),
    ("codex-hepta-intelligence-eval", "ope::confidence::tests::unchosen_actions_also_have_to_respect_the_weight_ceiling"),
    ("codex-hepta-intelligence-eval", "ope::confidence::tests::unresolved_weight_denominator_returns_full_reward_interval"),
    ("codex-hepta-intelligence-eval", "ope::tests::distribution_and_weight_gates_are_enforced"),
    ("codex-hepta-intelligence-eval", "ope::tests::documented_ope_golden_vector_is_exact"),
    ("codex-hepta-intelligence-eval", "ope::tests::duplicate_observations_cannot_inflate_sample_count"),
    ("codex-hepta-intelligence-eval", "ope::tests::effective_sample_size_cannot_be_replaced_by_raw_row_count"),
    ("codex-hepta-intelligence-eval", "ope::tests::exact_ess_floor_cannot_be_weakened_by_q32_rounding"),
    ("codex-hepta-intelligence-eval", "ope::tests::exact_weight_ceiling_cannot_be_weakened_by_q32_rounding"),
    ("codex-hepta-intelligence-eval", "ope::tests::incomplete_candidates_and_unknown_choice_are_rejected"),
    ("codex-hepta-intelligence-eval", "ope::tests::missing_evidence_and_out_of_range_outcomes_are_rejected"),
    ("codex-hepta-intelligence-eval", "ope::tests::nonzero_outcome_model_uses_residual_correction"),
    ("codex-hepta-intelligence-eval", "ope::tests::outcome_after_frozen_watermark_is_rejected"),
    ("codex-hepta-intelligence-eval", "ope::tests::pending_outcome_is_not_zero_reward"),
    ("codex-hepta-intelligence-eval", "ope::tests::row_and_candidate_permutations_preserve_every_receipt_field"),
    ("codex-hepta-intelligence-eval", "ope::tests::scaled_ratio_preserves_exact_floor_and_ties_even_at_wide_bounds"),
    ("codex-hepta-intelligence-eval", "ope::tests::signed_rounding_is_ties_to_even"),
    ("codex-hepta-intelligence-eval", "ope::tests::tiny_supported_weights_retain_exact_ess"),
    ("codex-hepta-intelligence-eval", "ope::tests::unsupported_unchosen_action_is_also_rejected"),
    ("codex-hepta-intelligence-eval", "product_runner::tests::artifact_tests::artifact_binding_changes_the_original_frozen_plan_and_preserves_exact_plan_replay"),
    ("codex-hepta-intelligence-eval", "product_runner::tests::artifact_tests::artifact_comparison_uses_original_signed_qualification_and_committed_sink"),
    ("codex-hepta-intelligence-eval", "product_runner::tests::artifact_tests::artifact_payload_rejects_empty_oversized_and_zero_semantics"),
    ("codex-hepta-intelligence-eval", "product_runner::tests::artifact_tests::artifact_preflight_rejects_changed_bytes_generation_runtime_adapter_and_order_without_consumption"),
    ("codex-hepta-intelligence-eval", "product_runner::tests::artifact_tests::artifact_response_mismatch_keeps_durable_consumption_and_rejects_rebinding_after_recovery"),
    ("codex-hepta-intelligence-eval", "product_runner::tests::product_cohort_respects_the_existing_temporal_row_limit"),
    ("codex-hepta-intelligence-eval", "product_runner::tests::product_freeze_rejects_a_multiwindow_final_fold"),
    ("codex-hepta-intelligence-eval", "product_runner::tests::product_runner_accepts_reordered_frozen_cohort"),
    ("codex-hepta-intelligence-eval", "product_runner::tests::product_runner_binds_estimator_receipts_and_persists_signed_decision"),
    ("codex-hepta-intelligence-eval", "product_runner::tests::product_runner_never_releases_holdout_before_fenced_consumption"),
    ("codex-hepta-intelligence-eval", "product_runner::tests::product_runner_rejects_substitution_of_frozen_final_cohort"),
    ("codex-hepta-intelligence-eval", "product_runner::tests::risk_budget_tests::competing_fence_and_nonappend_transitions_cannot_reset_budget_history"),
    ("codex-hepta-intelligence-eval", "product_runner::tests::risk_budget_tests::failed_provider_consumption_is_not_refunded_or_released_again_after_cold_reopen"),
    ("codex-hepta-intelligence-eval", "product_runner::tests::risk_budget_tests::risk_budget_survives_file_recovery_and_rejects_replay_excess_and_policy_rebinding"),
    ("codex-hepta-intelligence-eval", "product_runner::tests::risk_budget_tests::uncertain_committed_write_remains_spent_and_poisoned_until_reconciled"),
    ("codex-hepta-intelligence-eval", "self_evolution_selection::rollback_tests::distinct_keys_and_principals_do_not_hide_a_shared_source_controller"),
    ("codex-hepta-intelligence-eval", "self_evolution_selection::rollback_tests::generator_observer_and_selector_cannot_switch_roles_to_authorize_rollback"),
    ("codex-hepta-intelligence-eval", "self_evolution_selection::rollback_tests::historical_source_expiry_neither_blocks_independent_rollback_nor_erases_controller"),
    ("codex-hepta-intelligence-eval", "self_evolution_selection::rollback_tests::new_principal_and_controller_do_not_hide_source_keys_or_credentials"),
    ("codex-hepta-intelligence-eval", "self_evolution_selection::rollback_tests::original_or_fresh_independent_evaluator_can_rollback"),
    ("codex-hepta-intelligence-eval", "self_evolution_selection::tests::receipt_rejects_generation_rewind_and_baseline_drift"),
    ("codex-hepta-intelligence-eval", "self_evolution_selection::tests::selector_and_rollback_are_opaque_independent_admissions"),
    ("codex-hepta-intelligence-eval", "self_evolution_selection::tests::signing_payload_binds_predecessor_candidate_and_longitudinal_policy"),
    ("codex-hepta-intelligence-eval", "sequential::tests::deep_ess_and_joint_scope_cannot_inherit_a_weaker_local_floor"),
    ("codex-hepta-intelligence-eval", "sequential::tests::exact_depth_ess_floor_cannot_be_weakened_by_q32_rounding"),
    ("codex-hepta-intelligence-eval", "sequential::tests::full_pilot_horizon_preserves_the_undiscounted_terminal_return"),
    ("codex-hepta-intelligence-eval", "sequential::tests::horizon_and_cumulative_limits_are_enforced"),
    ("codex-hepta-intelligence-eval", "sequential::tests::incomplete_or_unobserved_trajectories_are_insufficient_not_zero_reward"),
    ("codex-hepta-intelligence-eval", "sequential::tests::ordering_is_canonical_but_history_and_cluster_binding_are_not_erased"),
    ("codex-hepta-intelligence-eval", "sequential::tests::support_is_checked_at_each_depth_not_only_episode_entry"),
    ("codex-hepta-intelligence-eval", "sequential::tests::terminal_convention_prevents_counting_terminal_value_twice"),
    ("codex-hepta-intelligence-eval", "sequential::tests::tiny_cumulative_weights_keep_q64_ess_and_underflow_is_explicit"),
    ("codex-hepta-intelligence-eval", "sequential::tests::two_step_backward_dr_matches_nine_tenths_and_reports_depth_support"),
    ("codex-hepta-intelligence-eval", "sequential::tests::zero_support_and_tiny_behavior_probability_reject_before_overflow"),
    ("codex-hepta-intelligence-eval", "signed_qualification_e2e_tests::signed_qualification_e2e_binds_plan_holdout_roles_and_trust"),
    ("codex-hepta-intelligence-eval", "temporal_evaluation::tests::actual_fitted_predictions_feed_the_doubly_robust_estimator"),
    ("codex-hepta-intelligence-eval", "temporal_evaluation::tests::all_input_orderings_preserve_the_complete_receipt"),
    ("codex-hepta-intelligence-eval", "temporal_evaluation::tests::caller_prediction_fields_cannot_override_the_training_model"),
    ("codex-hepta-intelligence-eval", "temporal_evaluation::tests::coincident_outcomes_do_not_count_as_a_future_window"),
    ("codex-hepta-intelligence-eval", "temporal_evaluation::tests::composite_digest_binds_every_plan_scope"),
    ("codex-hepta-intelligence-eval", "temporal_evaluation::tests::composite_digest_matches_canonical_golden_vector"),
    ("codex-hepta-intelligence-eval", "temporal_evaluation::tests::dependent_episodes_cannot_be_split_between_clusters"),
    ("codex-hepta-intelligence-eval", "temporal_evaluation::tests::dependent_principals_cannot_be_split_between_clusters"),
    ("codex-hepta-intelligence-eval", "temporal_evaluation::tests::independently_revised_subplan_can_be_resealed_without_aliasing_other_digests"),
    ("codex-hepta-intelligence-eval", "temporal_evaluation::tests::observed_outcomes_must_follow_the_held_out_decision"),
    ("codex-hepta-intelligence-eval", "temporal_evaluation::tests::rejects_changed_legal_action_sets"),
    ("codex-hepta-intelligence-eval", "temporal_evaluation::tests::rejects_nonbijective_cohort_joins"),
    ("codex-hepta-intelligence-eval", "temporal_evaluation::tests::validation_principals_cannot_enter_training"),
    ("codex-hepta-intelligence-eval", "temporal_fold::tests::fits_training_mean_without_validation_labels"),
    ("codex-hepta-intelligence-eval", "temporal_fold::tests::mean_rounding_uses_ties_to_even"),
    ("codex-hepta-intelligence-eval", "temporal_fold::tests::model_identity_does_not_depend_on_validation_features"),
    ("codex-hepta-intelligence-eval", "temporal_fold::tests::ordering_does_not_change_receipts"),
    ("codex-hepta-intelligence-eval", "temporal_fold::tests::rejects_all_training_validation_lineage_overlaps"),
    ("codex-hepta-intelligence-eval", "temporal_fold::tests::rejects_duplicates_missing_evidence_and_invalid_rewards"),
    ("codex-hepta-intelligence-eval", "temporal_fold::tests::rejects_late_training_outcomes_and_early_validation"),
    ("codex-hepta-intelligence-eval", "temporal_fold::tests::unsupported_actions_and_insufficient_samples_are_not_imputed"),
    ("codex-hepta-intelligence-eval", "tests::eligible_is_not_promotion"),
    ("codex-hepta-intelligence-eval", "tests::every_registered_threshold_is_enforced"),
    ("codex-hepta-intelligence-eval", "tests::hard_regression_is_rejected"),
    ("codex-hepta-intelligence-eval", "tests::missing_support_is_insufficient"),
    ("codex-hepta-intelligence-eval", "tests::receipt_digest_binds_threshold_metadata_in_canonical_order"),
    ("codex-hepta-intelligence-eval", "tests::registered_hard_regression_allowance_is_enforced_exactly"),
    ("codex-hepta-intelligence-eval", "tests::self_evaluation_is_rejected"),
    ("codex-hepta-intelligence-eval", "tests::unrepresentable_metric_deltas_fail_closed"),
    ("codex-hepta-intelligence-eval::memory_cell_controls", "all_controls_use_bounded_compute_and_future_labels_cannot_select_topology"),
    ("codex-hepta-intelligence-eval::memory_cell_controls", "retrieval_excludes_future_and_cross_scope_and_reports_actual_scans"),
    ("codex-hepta-intelligence-eval::memory_cell_controls", "split_and_merge_preserve_budget_lineage_and_reject_wrong_generation"),
    ("codex-hepta-intelligence-eval::memory_cell_faults", "corrupt_snapshot_and_unknown_commands_fail_closed"),
    ("codex-hepta-intelligence-eval::memory_cell_faults", "descendant_union_prevents_distillation_from_severing_revocation"),
    ("codex-hepta-intelligence-eval::memory_cell_faults", "duplicate_delivery_and_conflicting_payload_survive_reopen"),
    ("codex-hepta-intelligence-eval::memory_cell_faults", "migration_fences_offline_writer_and_interrupted_handoff_fails_closed"),
    ("codex-hepta-intelligence-eval::memory_cell_faults", "node_worker"),
    ("codex-hepta-intelligence-eval::memory_cell_faults", "revocation_between_prepare_and_commit_blocks_update_and_stale_restore"),
    ("codex-hepta-intelligence-eval::memory_cell_faults", "split_crashes_leave_old_or_complete_new_graph_and_ack_loss_is_idempotent"),
    ("codex-hepta-intelligence-eval::memory_cell_faults", "two_processes_cannot_commit_one_checkpoint_twice"),
    ("codex-hepta-intelligence-eval::memory_cell_lab", "clean_bundle_has_no_events_and_rejects_wrong_scope_or_encoder"),
    ("codex-hepta-intelligence-eval::memory_cell_lab", "duplicate_observations_do_not_hide_behind_new_root_names"),
    ("codex-hepta-intelligence-eval::memory_cell_lab", "real_gradient_updates_and_loss_falls_without_test_labels"),
    ("codex-hepta-intelligence-eval::memory_cell_lab", "source_groups_and_chronology_cannot_cross_holdout"),
    ("codex-hepta-intelligence-eval::memory_cell_lab", "static_and_shared_capacity_are_exactly_equal"),
    ("codex-hepta-intelligence-eval::memory_cell_transfer", "clean_agent_transfer_uses_only_immutable_parameters_in_a_new_process"),
    ("codex-hepta-intelligence-eval::memory_cell_transfer", "clean_agent_worker"),
    ("codex-hepta-intelligence-eval::memory_cell_transfer", "cluster_intervals_do_not_count_copied_episodes_as_new_evidence"),
    ("codex-hepta-intelligence-eval::memory_cell_transfer", "report_never_promotes_a_fixture_and_contains_all_controls"),
    ("codex-hepta-intelligence-eval::memory_cell_transport", "transfer_contains_no_replay_labels_and_new_revocation_blocks_old_artifact"),
)
REQUIRED_SUCCESSOR_IDS = (
    ("codex-hepta-intelligence-eval", "self_evolution_clock::tests::one_sample_preserves_sub_millisecond_owner_boundaries"),
    ("codex-hepta-intelligence-eval", "self_evolution_clock::tests::large_host_time_is_checked_without_wrapping"),
    ("codex-hepta-intelligence-eval", "self_evolution_clock::tests::pre_epoch_sample_is_rejected"),
    ("codex-hepta-intelligence-eval", "fenced_holdout_file::tests::readonly_inspection_replays_original_writer_bytes_and_preserves_exclusive_recovery"),
    ("codex-hepta-intelligence-eval", "fenced_holdout_file::tests::readonly_inspection_rejects_bad_or_unacknowledged_history_without_rewrite_or_lock_leak"),
)

BINARIES = (
    PACKAGE,
    PACKAGE + "::memory_cell_controls",
    PACKAGE + "::memory_cell_faults",
    PACKAGE + "::memory_cell_lab",
    PACKAGE + "::memory_cell_transfer",
    PACKAGE + "::memory_cell_transport",
)
CHILDREN = (
    (PACKAGE + "::memory_cell_faults", "node_worker"),
    (PACKAGE + "::memory_cell_transfer", "clean_agent_worker"),
)
PARENTS = {
    CHILDREN[0]: (
        "descendant_union_prevents_distillation_from_severing_revocation",
        "duplicate_delivery_and_conflicting_payload_survive_reopen",
        "migration_fences_offline_writer_and_interrupted_handoff_fails_closed",
        "revocation_between_prepare_and_commit_blocks_update_and_stale_restore",
        "split_crashes_leave_old_or_complete_new_graph_and_ack_loss_is_idempotent",
        "two_processes_cannot_commit_one_checkpoint_twice",
    ),
    CHILDREN[1]: (
        "clean_agent_transfer_uses_only_immutable_parameters_in_a_new_process",
    ),
}
# Historical provenance is retained separately from the sole admitted source.
# The merged versions add only argument comments and ordinary call formatting;
# every parent/child token, attribute, environment key, and assertion is retained.
ORIGINAL_SOURCES = (
    ("codex-rs/hepta-intelligence-eval/tests/memory_cell_faults.rs", 9223,
     "8e0351914de51ed0831aff2e897eaf0948a65f4c32a766cdb2c057ff2cdb2bd2"),
    ("codex-rs/hepta-intelligence-eval/tests/memory_cell_transfer.rs", 3655,
     "0d5f25ccf074ce2ba83852a4f7daf647c21e34646fdbc3d1f661d6e629d4d6e3"),
)
SOURCES = (
    ("codex-rs/hepta-intelligence-eval/tests/memory_cell_faults.rs", 9299,
     "08b868e350d70c6469209cab5c6db7d1765b0aada978398d57f18e4e2c4f84a3"),
    ("codex-rs/hepta-intelligence-eval/tests/memory_cell_transfer.rs", 3749,
     "f016b1d54b026c49f1d9f80d029b709d569686724b1dc1fff5abe736f7b5d729"),
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def _compiled_digest(ids):
    raw = (json.dumps(ids, ensure_ascii=True, separators=(",", ":")) + "\n").encode()
    return hashlib.sha256(raw).hexdigest()


def _selection(compiled):
    require(isinstance(compiled, list)
            and all(isinstance(row, list) and len(row) == 2
                    and all(isinstance(value, str) and value for value in row)
                    for row in compiled), "invalid Eval identity list")
    original = [list(row) for row in ORIGINAL_COMPILED_IDS]
    require(original == sorted(original)
            and len(original) == ORIGINAL_COMPILED_COUNT
            and len(set(ORIGINAL_COMPILED_IDS)) == ORIGINAL_COMPILED_COUNT
            and _compiled_digest(original) == ORIGINAL_COMPILED_IDS_SHA256,
            "the retained original 187 Eval identity manifest changed")
    current = {tuple(row) for row in compiled}
    require(compiled == sorted(compiled)
            and len(current) == len(compiled)
            and set(ORIGINAL_COMPILED_IDS) <= current
            and all(row[0] in BINARIES for row in compiled),
            "one of the original 187 Eval identities changed or disappeared")
    require(len(REQUIRED_SUCCESSOR_IDS) == 5
            and len(set(REQUIRED_SUCCESSOR_IDS)) == 5
            and not set(REQUIRED_SUCCESSOR_IDS).intersection(ORIGINAL_COMPILED_IDS)
            and set(REQUIRED_SUCCESSOR_IDS) <= current,
            "required clock or readonly holdout Eval identity missing")
    children = [list(row) for row in CHILDREN]
    required = sorted([binary, name] for (binary, _), names in PARENTS.items() for name in names)
    selected = [row[:] for row in compiled if row not in children]
    require(len(selected) == len(compiled) - len(CHILDREN)
            and all(row in selected for row in required)
            and all(row in compiled for row in children),
            "original Eval parent coverage is incomplete")
    return {
        "schema": SCHEMA, "package": PACKAGE,
        "compiled_test_ids": [row[:] for row in compiled],
        "compiled_test_count": len(compiled),
        "compiled_binary_ids": list(BINARIES),
        "compiled_identity_digest": _compiled_digest(compiled),
        "original_compiled_test_count": ORIGINAL_COMPILED_COUNT,
        "original_compiled_identity_digest": ORIGINAL_COMPILED_IDS_SHA256,
        "required_successor_ids": [list(row) for row in REQUIRED_SUCCESSOR_IDS],
        "selected_test_ids": selected, "selected_test_count": len(selected),
        "delegated_child_ids": children, "required_parent_ids": required,
        "reported_test_skip_count": 2, "skipped_binary_ids": [],
        "source_bindings": [{"path": path, "bytes": size, "sha256": digest}
                            for path, size, digest in SOURCES],
        "standalone_child_qualified": False, "whole_product_qualified": False,
    }


def admit_source(source):
    result = []
    for (relative, size, digest), child in zip(SOURCES, CHILDREN, strict=True):
        path = Path(source) / relative
        require(stat.S_ISREG(path.lstat().st_mode), "Eval protocol source is not a regular file")
        raw = path.read_bytes()
        require(len(raw) == size and hashlib.sha256(raw).hexdigest() == digest,
                "original Eval parent/child source changed: " + relative)
        result.append({
            "path": str(path), "bytes": size, "sha256": digest,
            "child": list(child),
            "required_parent_ids": [[child[0], name] for name in PARENTS[child]],
            "original_child_argv": ["--exact", child[1], "--ignored", "--nocapture"],
            "original_child_environment": (
                ["MCELL_NODE", "MCELL_OPERATION", "MCELL_FAULT"] if child == CHILDREN[0]
                else ["MCELL_BUNDLE", "MCELL_RESULT", "MCELL_SCOPE", "MCELL_DOMAIN", "MCELL_QUERY"]),
            "protocol": (
                "Original six parents use Linux flock -w 10; assert durable state, conflicts, "
                "crash exits 86/87, migration, revocation, replay and successful child exits."
                if child == CHILDREN[0] else
                "Original parent writes an immutable model bundle, starts a fresh child, "
                "asserts successful exit, exact prediction and exactly two fixture files."),
            "per_child_execution_trace_claimed": False,
        })
    return result


def admit_inventory(data):
    require(isinstance(data, dict), "missing Eval compiled inventory")
    suites = data.get("rust-suites")
    require(isinstance(suites, dict) and set(suites) == set(BINARIES),
            "one of the original six Eval compiled binaries differs")
    compiled, ignored = [], []
    for binary, suite in suites.items():
        require(isinstance(suite, dict)
                and suite.get("binary-id") == binary
                and suite.get("package-name") == PACKAGE
                and suite.get("status") == "listed"
                and suite.get("kind") == ("lib" if binary == PACKAGE else "test")
                and suite.get("build-platform") == "target",
                "unbound Eval compiled suite")
        cases = suite.get("testcases")
        require(isinstance(cases, dict), "missing Eval case map")
        for name, row in cases.items():
            require(isinstance(name, str) and name and isinstance(row, dict)
                    and row.get("kind") == "test"
                    and row.get("filter-match") == {"status": "matches"}
                    and type(row.get("ignored")) is bool,
                    "unreviewed or prefiltered Eval compiled test")
            identity = [binary, name]
            compiled.append(identity)
            if row["ignored"]:
                ignored.append(identity)
    compiled.sort()
    require(type(data.get("test-count")) is int
            and data["test-count"] == len(compiled),
            "Eval compiled count differs")
    require(sorted(ignored) == [list(row) for row in CHILDREN],
            "only the two original Eval helpers may be delegated")
    return _selection(compiled)


def command_arguments(selection):
    require(isinstance(selection, dict)
            and selection == _selection(selection.get("compiled_test_ids")),
            "Eval delegation selection changed")
    children = " | ".join("(binary_id(=" + binary + ") & test(=" + name + "))"
                          for binary, name in CHILDREN)
    return ["--run-ignored", "all", "-E", "not (" + children + ")",
            "--success-output", "immediate"]


def admit_execution(data, selection, cases, log, source):
    require(selection == admit_inventory(data), "Eval inventory changed after selection")
    bindings = admit_source(source)
    actual = [[case.get("classname"), case.get("name")] for case in cases]
    require(actual and len(actual) == len({tuple(row) for row in actual})
            and collections.Counter(map(tuple, actual))
            == collections.Counter(map(tuple, selection["selected_test_ids"])),
            "JUnit does not equal every current independent Eval test")
    for case in cases:
        for element in case.iter():
            tag = element.tag.split("}")[-1].lower()
            require(tag not in ("failure", "error", "skipped")
                    and "rerun" not in tag and "retry" not in tag and "flaky" not in tag,
                    "Eval case failed, skipped, or retried")
    plain = re.sub(r"\x1b\[[0-9;:]*m", "", log)
    summaries = re.findall(
        r"^\s*Summary\s+\[[^\]\n]+\]\s+(\d+) tests run:\s*"
        r"(\d+) passed(?: \(\d+ slow\))?,\s*(\d+) skipped\s*$", plain, re.MULTILINE)
    headers = re.findall(r"^\s*Summary\b[^\n]*$", plain, re.MULTILINE)
    expected_count = str(len(selection["selected_test_ids"]))
    require(len(headers) == 1 and len(summaries) == 1
            and summaries[0] == (expected_count, expected_count, "2"),
            "Eval nextest summary differs from all current independent tests + two delegated children")
    skipped_binaries = re.findall(r"(\d+)\s+(?:binary|binaries)\s+skipped\b", plain)
    require(all(int(value) == 0 for value in skipped_binaries), "Eval binary skipped")
    require(not re.search(r"\b(?:RETRY|FLAKY|TIMEOUT|LEAK|FAIL|ABORT)\b", plain),
            "Eval output contains a failure or retry")
    indexed = {tuple((case.get("classname"), case.get("name"))): case for case in cases}
    protocols = []
    for binding in bindings:
        parents = [indexed[tuple(identity)] for identity in binding["required_parent_ids"]]
        protocols.append({
            **binding,
            "parent_junit_attributes": [dict(case.attrib) for case in parents],
            "all_original_parent_successes_observed": True,
            "child_assertions_retained_in_exact_original_parent_source": True,
        })
    return {
        "selection_schema": SCHEMA,
        "compiled_test_count": selection["compiled_test_count"],
        "compiled_identity_digest": selection["compiled_identity_digest"],
        "original_compiled_test_count": ORIGINAL_COMPILED_COUNT,
        "original_compiled_identity_digest": ORIGINAL_COMPILED_IDS_SHA256,
        "required_successor_ids": [list(row) for row in REQUIRED_SUCCESSOR_IDS],
        "independent_executed_test_count": len(actual),
        "independent_executed_test_ids": sorted(actual),
        "delegated_child_count": 2, "delegated_child_ids": [list(row) for row in CHILDREN],
        "required_parent_ids": selection["required_parent_ids"],
        "reported_test_skip_count": 2, "skipped_binary_ids": [],
        "original_parent_protocols": protocols,
        "all_original_187_identities_accounted_for": True,
        "all_current_independent_identities_executed": True,
        "all_required_successor_identities_executed": True,
        "standalone_child_success_not_claimed": True,
        "historical_pass_transferred": False,
        "whole_product_qualified": False,
    }
