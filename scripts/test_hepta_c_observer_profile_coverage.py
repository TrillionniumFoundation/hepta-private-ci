"""Keep independently retained current and Source16d native report obligations."""

import ast
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

import hepta_c_observer_coverage as coverage
import test_hepta_c_observer_coverage as original

EXPECTED_SOURCE = (
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::training_command::bootstrap::tests::candidate_material::ordinary_stages::candidate_stage_reads_actual_candidate_from_same_three_original_owners",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::training_command::bootstrap::tests::candidate_material::ordinary_stages::candidate_stage_rejects_rebound_profile_and_absent_root_gate_without_dispatch",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::training_command::bootstrap::tests::candidate_material::ordinary_stages::candidate_stage_cancelled_operation_cannot_reuse_original_prefix",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::training_command::bootstrap::tests::deferred_training_uses_actual_material_cut_and_original_source_without_precreation",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::training_command::bootstrap::tests::deferred_training_lost_ack_recovers_same_job_and_original_signature",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::training_command::bootstrap::tests::deferred_training_missing_dataset_or_partial_owners_never_bootstrap_replacements",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::training_command::bootstrap::tests::deferred_training_wrong_context_does_not_consume_original_custody",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::training_command::bootstrap::tests::deferred_training_failed_source_or_pending_claim_never_rearms",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::training_command::bootstrap::tests::deferred_training_attenuation_and_prebound_transport_preserve_original_custody",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::training_command::bootstrap::tests::original_readback::original_training_readback_unready_and_wrong_purpose_never_initialize",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::training_command::bootstrap::tests::original_readback::original_training_readback_preserves_cold_signature_and_initial_deadline",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::training_command::bootstrap::tests::original_readback::original_training_readback_changed_evidence_and_withdrawal_consume_channel",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::training_command::bootstrap::tests::command_connection::deferred_training_connection_rejects_experience_and_valid_other_freeze_context",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::training_command::bootstrap::tests::command_connection::deferred_training_connection_preserves_expiry_and_readonly_cold_original_signature",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::material::tests::material_readback_service_returns_original_signatures_and_cold_rereads",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::material::tests::material_readback_service_refuses_request_rebinding_and_replay_without_writes",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::material::tests::material_readback_service_refuses_withdrawn_source_and_busy_ledger",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::material::tests::material_readback_service_never_finishes_missing_dataset",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::material::tests::material_readback_service_rejects_same_uid_peer_and_widened_transport",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::material::tests::material_readback_service_failed_frame_permanently_consumes_channel",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::material::source::tests::material_source_peer_reconstructs_exact_sealed_material_and_cold_rereads",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::material::source::tests::material_source_peer_rejects_raw_batch_provenance_and_frozen_optimizer_rebinding",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::material::source::tests::material_source_peer_pins_complete_material_and_freeze_signatures",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::material::source::tests::material_source_service_refuses_withdrawn_missing_or_busy_originals",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::material::source::tests::material_source_service_refuses_request_payload_rebinding_and_public_custody_bypass",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::material::source::tests::material_source_peer_consumes_wrong_purpose_or_failed_frames",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::material::command::serving::tests::material_command_executes_original_experience_then_dataset_without_uploads",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::material::command::serving::tests::material_command_lost_ack_recovers_original_signatures_and_shared_admission",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::material::command::serving::tests::material_command_missing_predecessor_and_cold_missing_never_execute",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::material::command::serving::tests::material_command_pending_claim_and_withdrawal_never_complete_or_rearm",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::material::command::serving::tests::material_command_wrong_context_role_or_custody_never_claims",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::material::command::serving::tests::material_command_pins_original_signatures_and_consumes_invalid_replies",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::tests::original_receipt_fixture_retains_peer_during_owner_work_between_frames",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::training_command::bootstrap::tests::candidate_material::original_candidate_material_reconstructs_actual_pages_and_cold_original_signature",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::training_command::bootstrap::tests::candidate_material::original_candidate_material_readonly_preserves_no_update_missing_and_pending",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::training_command::bootstrap::tests::candidate_material::original_candidate_material_refuses_pages_renewal_window_withdrawal_and_cancel",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::material::command::serving::tests::ordinary_stage::ordinary_stage_without_resident_gate_never_dispatches_original_material",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::source16d::material::command::serving::tests::ordinary_stage::ordinary_stage_recovery_keeps_original_missing_uncertain_without_claim",
    ),
)
EXPECTED_CURRENT = (
    (
        "codex-hepta-intelligence-eval",
        "product_runner::policy::tests::policy_v2_roundtrip_normalizes_only_order_and_preserves_every_value",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::policy::tests::policy_v2_all_pre_b_fields_change_the_commitment_or_are_rejected",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::policy::tests::policy_v2_strict_decode_refuses_noncanonical_malformed_and_unbounded_metadata",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::policy::tests::policy_v2_remote_metadata_matches_original_local_freeze_without_releasing_data",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::policy::tests::policy_v2_late_bindings_cannot_change_policy_or_reuse_old_plan_bytes",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::policy::tests::policy_v2_keeps_original_role_fold_and_temporal_rejections",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::policy::tests::policy_v2_shared_and_paired_original_commitment_bytes_remain_exact",
    ),
    (
        "codex-hepta-agentd",
        "circuit_on_policy_evaluation::policy::tests::v2_full_comparison_and_pair_policy_roundtrip_is_canonical",
    ),
    (
        "codex-hepta-agentd",
        "circuit_on_policy_evaluation::policy::tests::v2_panel_profile_commits_every_comparison_and_real_pair_identity",
    ),
    (
        "codex-hepta-agentd",
        "circuit_on_policy_evaluation::policy::tests::v2_decoder_rejects_legacy_truncation_tail_and_duplicate_real_identity",
    ),
    (
        "codex-hepta-agentd",
        "circuit_on_policy_evaluation::policy::tests::v2_declaration_rejects_known_impossible_complete_policy_contribution",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::tests::execution_tests::paired_tests::paired_default_provider_refuses_after_one_original_consumption",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::tests::execution_tests::paired_tests::paired_original_estimators_and_qualification_keep_the_frozen_thresholds",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::tests::execution_tests::paired_tests::paired_equal_outcomes_do_not_pass_original_primary_superiority",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::tests::execution_tests::paired_tests::paired_identity_source_state_and_probability_changes_stay_pending",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::tests::execution_tests::paired_tests::paired_contract_and_temporal_protocol_are_fixed_before_consumption",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::tests::execution_tests::paired_tests::paired_one_actual_principal_is_not_split_into_independent_clusters",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::tests::execution_tests::paired_tests::paired_signed_completion_lost_ack_cold_reads_without_release_or_resign",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::tests::execution_tests::paired_tests::paired_changed_execution_body_cannot_replace_original_signature",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::tests::execution_tests::paired_tests::paired_mode_cannot_decode_or_reuse_a_shared_behavior_execution",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::tests::execution_tests::paired_tests::paired_best_case_at_the_producer_pair_upper_bound_keeps_current_metrics_ineligible",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::tests::execution_tests::paired_tests::paired_provider_receives_original_consumption_borrow",
    ),
    (
        "codex-hepta-agentd",
        "artifact_original_head::source::tests::original_artifact_head_signs_once_and_cold_reads_saved_signature",
    ),
    (
        "codex-hepta-agentd",
        "artifact_original_head::source::tests::original_artifact_head_lost_reply_reads_original_without_recreating_writer",
    ),
    (
        "codex-hepta-agentd",
        "artifact_original_head::source::tests::original_artifact_head_restored_source_cannot_revive_consumed_connection",
    ),
    (
        "codex-hepta-learning-artifacts",
        "owner_service::preparation::tests::original_registry_preparation_stops_before_head_and_finishes_same_writer_once",
    ),
    (
        "codex-hepta-learning-artifacts",
        "owner_service::preparation::tests::original_registry_lost_return_and_cold_readback_cannot_recreate_continuation",
    ),
    (
        "codex-hepta-learning-artifacts",
        "owner_service::preparation::tests::original_registry_partial_prepare_is_pending_and_readback_never_completes_it",
    ),
    (
        "codex-hepta-learning-artifacts",
        "owner_service::preparation::tests::original_registry_physical_corruption_fences_even_after_original_bytes_return",
    ),
    (
        "codex-hepta-learning-artifacts",
        "owner_service::preparation::tests::original_registry_wrong_context_is_refused_before_consuming_the_writer",
    ),
    (
        "codex-hepta-learning-artifacts",
        "owner_service::preparation::tests::original_registry_finish_requires_original_signature_withdrawal_and_fresh_time",
    ),
    (
        "codex-hepta-learning-artifacts",
        "owner_service::tests::named_owner_service_publishes_retries_and_reopens_from_current_head",
    ),
    (
        "codex-hepta-learning-artifacts",
        "owner_host::tests::owner_host_checkpoint_recovery_requires_exact_snapshot",
    ),
    (
        "codex-hepta-learning-artifacts",
        "owner_host::tests::owner_host_resumes_legacy_payload_under_renewed_writer_lease",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::original::evaluation_provider::panel_members::evaluation_host::training_operation::original_evaluation_operation_reads_two_trainers_per_call_and_whole_export",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::original::evaluation_provider::panel_members::evaluation_host::training_operation::original_evaluation_operation_rejects_equal_evidence_on_another_connection",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::original::evaluation_provider::panel_members::evaluation_host::training_operation::original_evaluation_operation_changed_tail_preserves_effect_and_fences_retry",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::original::evaluation_provider::panel_members::evaluation_host::training_operation::original_evaluation_staged_material_drop_and_withdrawal_never_restore_channel",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::retained_publication::retained_publication_uses_original_selection_and_real_distinct_task_c",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::retained_publication::retained_publication_refuses_changed_full_training_signature_before_prepare",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::retained_publication::retained_publication_rejects_same_content_even_with_a_new_run_and_task_digest",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::retained_publication::retained_publication_never_converts_candidate_training_into_no_update",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::retained_publication::retained_publication_refuses_another_final_use_purpose_and_only_reads_pending",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::retained_publication::retained_publication_refuses_actual_artifact_withdrawal_before_final_use",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::retained_publication::retained_publication_lost_ack_recovers_original_files_without_another_grant",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::original::evaluation_provider::panel_members::evaluation_host::model_material::original_evaluation_model_material_reads_actual_panel_and_identical_local_digest",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::original::evaluation_provider::panel_members::evaluation_host::model_material::original_evaluation_model_material_rejects_pages_renewal_and_completed_regression",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::original::evaluation_provider::panel_members::evaluation_host::model_material::original_evaluation_model_material_pending_cancel_and_withdrawal_never_execute",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::original::evaluation_provider::panel_members::evaluation_host::original_evaluation_host_reads_actual_panel_and_cold_original_signature",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::original::evaluation_provider::panel_members::evaluation_host::original_evaluation_host_refuses_renewed_or_regressed_completed_evidence",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::original::evaluation_provider::panel_members::evaluation_host::original_evaluation_host_pending_ack_loss_and_cancel_never_repeat_effect",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::original::evaluation_provider::panel_members::original_panel_reads_actual_b_and_retention_with_full_original_signatures",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::original::evaluation_provider::panel_members::original_panel_withdrawal_or_restored_source_bytes_permanently_fences_readback",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::original::evaluation_provider::panel_members::original_panel_refuses_valid_renewed_training_without_replacing_member_signatures",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::original::evaluation_provider::original_evaluation_provider_releases_actual_b_and_retention_only_after_consumption",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::original::evaluation_provider::original_evaluation_provider_current_withdrawal_and_corruption_never_release_cached_rows",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::original::evaluation_provider::original_evaluation_provider_refuses_missing_outcomes_renewal_and_zero_support",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::training_command::bootstrap::tests::candidate_material::ordinary_stages::candidate_stage_reads_actual_candidate_from_same_three_original_owners",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::training_command::bootstrap::tests::candidate_material::ordinary_stages::candidate_stage_rejects_rebound_profile_and_absent_root_gate_without_dispatch",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::training_command::bootstrap::tests::candidate_material::ordinary_stages::candidate_stage_cancelled_operation_cannot_reuse_original_prefix",
    ),
    (
        "codex-hepta-agentd",
        "neuron_cell_evaluation_qualification_owner::panel::tests::original_panel_registration_commits_full_nonempty_membership_before_any_result",
    ),
    (
        "codex-hepta-agentd",
        "neuron_cell_evaluation_qualification_owner::panel::tests::original_panel_registration_refuses_empty_duplicate_and_shared_b_tasks",
    ),
    (
        "codex-hepta-neuron",
        "cell_generation_journal::tests::physical_current::physical_current_preserves_complete_bytes_cursor_state_and_append_owner",
    ),
    (
        "codex-hepta-neuron",
        "cell_generation_journal::tests::physical_current::physical_current_rejects_short_tail_extra_tail_and_truncation_without_repair",
    ),
    (
        "codex-hepta-neuron",
        "cell_generation_journal::tests::physical_current::physical_current_rejects_valid_same_length_rehashed_history_and_cannot_rearm",
    ),
    (
        "codex-hepta-neuron",
        "cell_generation_journal::tests::physical_current::physical_current_rejects_header_change_and_preserves_cursor_after_restore",
    ),
    (
        "codex-hepta-neuron",
        "cell_generation_journal::tests::physical_current::physical_current_fences_witness_change_between_original_descriptor_reads",
    ),
    (
        "codex-hepta-agentd",
        "circuit_next_use_receipt_owner::tests::original_observer_configuration_rejects_substituted_custody_before_journal_creation",
    ),
    (
        "codex-hepta-agentd",
        "circuit_next_use_receipt_owner::tests::original_observer_predecessors_require_bound_signed_roles_and_independent_custody",
    ),
    (
        "codex-hepta-agentd",
        "circuit_next_use_receipt_owner::tests::original_observer_deadline_and_saved_signature_window_never_renew",
    ),
    (
        "codex-hepta-agentd",
        "circuit_next_use_receipt_owner::tests::original_observer_pending_claim_reopens_without_signing_or_rewriting",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::q24_ordinary_original_observer_attests_and_recovers_exact_completed_next_use",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::q24_ordinary_original_observer_refuses_uncommitted_or_withdrawn_next_use",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::original_material_pair_signs_recovers_and_feeds_actual_no_update_training",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::original_material_pair_rejects_changed_custody_prefix_and_valid_freeze_resigning",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::original_material_pair_withdrawal_refuses_cached_material_without_dataset_claim",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::original_material_pair_pending_claim_reopens_without_signing_or_replacing_bytes",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::original_material_pair_expired_work_only_reads_original_completed_windows",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::original_material_pair_partial_creation_never_finishes_missing_dataset_during_recovery",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::q24_original_selector_attests_actual_publication_and_recovers_exact_signature",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::q24_original_selector_refuses_withdrawn_publication_before_claim",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::q24_original_selector_refuses_valid_training_renewal_live_and_cold",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::q24_original_selector_preserves_pending_and_recovers_completed_lost_ack",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::q24_original_selector_rejects_substituted_custody_before_store_creation",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::q24_original_selector_rejects_another_real_completion_with_same_run_and_manifest",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::q24_source_bound_model_selector_attests_and_recovers_exact_adoption",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::q24_source_bound_model_selector_refuses_withdrawn_training_source",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::q24_source_bound_model_selector_refuses_withdrawn_version_publication",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::q24_source_bound_model_selector_refuses_valid_predecessor_resigning",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::q24_source_bound_model_selector_pending_claim_survives_recovery",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::q24_source_bound_model_selector_fences_changed_execution_bytes",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::qualification_owner::original_qualification_publishes_and_recovers_exact_completed_decision",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::qualification_owner::original_qualification_missing_and_pending_never_publish_during_recovery",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::qualification_owner::original_qualification_lost_completion_ack_preserves_uncertainty_and_exact_recovery",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::qualification_owner::original_qualification_rejects_context_and_valid_signature_renewal",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::qualification_owner::original_qualification_current_corruption_stays_fenced_after_restore",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::qualification_owner::original_qualification_requires_physical_execution_and_holdout_before_claim",
    ),
    (
        "codex-hepta-agentd",
        "neuron_cell_evaluation_execution_store::tests::original_execution_owner_preserves_missing_pending_and_completed_after_recovery",
    ),
    (
        "codex-hepta-agentd",
        "neuron_cell_evaluation_execution_store::tests::original_execution_owner_creation_and_recovery_never_repair_partial_anchors",
    ),
    (
        "codex-hepta-agentd",
        "neuron_cell_evaluation_execution_store::tests::original_execution_owner_lost_claim_ack_preserves_pending_or_uncertainty",
    ),
    (
        "codex-hepta-agentd",
        "neuron_cell_evaluation_execution_store::tests::original_execution_owner_lost_completion_ack_preserves_completed_or_uncertainty",
    ),
    (
        "codex-hepta-agentd",
        "neuron_cell_evaluation_execution_store::tests::original_execution_owner_physical_corruption_fences_even_after_restore",
    ),
    (
        "codex-hepta-agentd",
        "neuron_cell_evaluation_execution_store::tests::original_execution_owner_readback_port_rejects_writes_keys_and_unwitnessed_tail",
    ),
    (
        "codex-hepta-agentd",
        "neuron_generation_update_bootstrap::adopted_learning::composed_tests::training::owner::model_proposal::training_lane::original_training_model_lane_retains_custody_and_exact_generator_evidence",
    ),
    (
        "codex-hepta-agentd",
        "neuron_generation_update_bootstrap::adopted_learning::composed_tests::training::owner::model_proposal::training_lane::original_training_model_lane_preserves_pending_and_lost_ack",
    ),
    (
        "codex-hepta-agentd",
        "neuron_generation_update_bootstrap::adopted_learning::composed_tests::training::owner::model_proposal::training_lane::original_training_model_lane_fences_physical_mutation_after_bytes_restore",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::support::training_source::source_bound_training_preserves_frozen_rule_and_recovers_exact_no_update",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::support::training_source::source_bound_training_rejects_identical_legacy_batch_before_admission",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::support::training_source::source_bound_training_withdrawal_before_claim_fences_without_no_update",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::support::training_source::source_bound_training_withdrawal_after_claim_preserves_pending_without_signature",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::support::training_source::source_bound_capture_rejects_valid_freeze_resigning_with_identical_training_bytes",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::support::training_source::source_bound_training_cold_identity_rejects_valid_material_signature_renewal",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::support::training_source::operation::source_operation_candidate_and_model_keep_two_reads_per_lane",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::support::training_source::operation::source_operation_after_read_withdrawal_fences_completed_native_result",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::support::training_source::operation::source_operation_cancelled_waiter_keeps_lane_then_fences",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::support::training_source::operation::source_operation_rejects_equal_capture_from_different_arc",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::support::training_source::operation::source_operation_abandoned_finish_preserves_real_native_effect_and_fences",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::support::training_source::command::original_training_command_executes_and_produces_actual_evidence_readback",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::support::training_source::command::original_training_command_recovers_same_job_and_full_signature_read_only",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::support::training_source::command::original_training_command_lost_ack_reads_existing_completion_without_reexecution",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::support::training_source::command::original_training_command_withdrawal_after_claim_preserves_pending_without_signature",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::support::training_source::command::original_training_command_wrong_context_cannot_claim_or_consume_admission",
    ),
    (
        "codex-hepta-agentd",
        "cell_q24_material_receipt_owner::tests::support::training_source::command::original_training_command_public_bootstrap_refuses_same_process_custody",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::training_command::bootstrap::tests::deferred_training_uses_actual_material_cut_and_original_source_without_precreation",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::training_command::bootstrap::tests::deferred_training_lost_ack_recovers_same_job_and_original_signature",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::training_command::bootstrap::tests::deferred_training_missing_dataset_or_partial_owners_never_bootstrap_replacements",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::training_command::bootstrap::tests::deferred_training_wrong_context_does_not_consume_original_custody",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::training_command::bootstrap::tests::deferred_training_failed_source_or_pending_claim_never_rearms",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::training_command::bootstrap::tests::deferred_training_attenuation_and_prebound_transport_preserve_original_custody",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::training_command::bootstrap::tests::original_readback::original_training_readback_unready_and_wrong_purpose_never_initialize",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::training_command::bootstrap::tests::original_readback::original_training_readback_preserves_cold_signature_and_initial_deadline",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::training_command::bootstrap::tests::original_readback::original_training_readback_changed_evidence_and_withdrawal_consume_channel",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::original::deep_readonly::q24_deep_original_no_update_selection_c_and_cold_readback_preserve_sources",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::model_selection_owner::original::deep_readonly::q24_deep_original_post_commit_training_change_fences_selector_without_resigning",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::training_command::bootstrap::tests::command_connection::deferred_training_connection_rejects_experience_and_valid_other_freeze_context",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::training_command::bootstrap::tests::command_connection::deferred_training_connection_preserves_expiry_and_readonly_cold_original_signature",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::material::tests::material_readback_service_returns_original_signatures_and_cold_rereads",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::material::tests::material_readback_service_refuses_request_rebinding_and_replay_without_writes",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::material::tests::material_readback_service_refuses_withdrawn_source_and_busy_ledger",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::material::tests::material_readback_service_never_finishes_missing_dataset",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::material::tests::material_readback_service_rejects_same_uid_peer_and_widened_transport",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::material::tests::material_readback_service_failed_frame_permanently_consumes_channel",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::material::source::tests::material_source_peer_reconstructs_exact_sealed_material_and_cold_rereads",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::material::source::tests::material_source_peer_rejects_raw_batch_provenance_and_frozen_optimizer_rebinding",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::material::source::tests::material_source_peer_pins_complete_material_and_freeze_signatures",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::material::source::tests::material_source_service_refuses_withdrawn_missing_or_busy_originals",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::material::source::tests::material_source_service_refuses_request_payload_rebinding_and_public_custody_bypass",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::material::source::tests::material_source_peer_consumes_wrong_purpose_or_failed_frames",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::material::command::serving::tests::material_command_executes_original_experience_then_dataset_without_uploads",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::material::command::serving::tests::material_command_lost_ack_recovers_original_signatures_and_shared_admission",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::material::command::serving::tests::material_command_missing_predecessor_and_cold_missing_never_execute",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::material::command::serving::tests::material_command_pending_claim_and_withdrawal_never_complete_or_rearm",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::material::command::serving::tests::material_command_wrong_context_role_or_custody_never_claims",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::material::command::serving::tests::material_command_pins_original_signatures_and_consumes_invalid_replies",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::tests::original_receipt_fixture_retains_peer_during_owner_work_between_frames",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::tests::execution_tests::original_evidence::original_execution_evidence_survives_recovery_without_work_or_renewal",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::tests::execution_tests::original_evidence::original_execution_evidence_rechecks_expiry_after_owner_reads",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::tests::execution_tests::original_evidence::equal_execution_with_validly_renewed_signature_has_different_original_evidence",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::tests::execution_tests::original_evidence::original_execution_evidence_missing_and_pending_never_claim",
    ),
    (
        "codex-hepta-intelligence-eval",
        "fenced_holdout_file::tests::physical_current::holdout_current_same_length_mutation_fences_after_restore",
    ),
    (
        "codex-hepta-intelligence-eval",
        "fenced_holdout_file::tests::physical_current::holdout_current_rehashed_history_cannot_preserve_cached_frontier",
    ),
    (
        "codex-hepta-intelligence-eval",
        "fenced_holdout_file::tests::physical_current::holdout_current_preserves_cursor_lock_and_fences_read_errors",
    ),
    (
        "codex-hepta-intelligence-eval",
        "fenced_holdout_file::tests::physical_current::holdout_current_cold_recovery_and_non_target_calls_preserve_original_bytes",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::tests::execution_tests::holdout_current::holdout_current_lost_cas_ack_preserves_pending_without_provider_replay",
    ),
    (
        "codex-hepta-intelligence-eval",
        "product_runner::tests::execution_tests::holdout_current::holdout_current_completed_execution_readback_requires_physical_original",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::published_read::q24_remote_selection_reads_original_publication_before_c_and_recovers_signature",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::published_read::q24_remote_c_requires_actual_completion_and_original_selector_signature",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::published_read::q24_remote_current_refuses_withdrawal_after_a_successful_read",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::published_read::q24_remote_context_pins_full_signatures_and_refuses_uploaded_observations",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::published_read::q24_remote_read_consumes_late_and_wrong_nonce_responses_without_effects",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::published_read::q24_remote_read_refuses_expired_original_window_and_same_process_bootstrap",
    ),
    (
        "codex-hepta-agentd",
        "circuit_task::source::tests::physical_current::original_source_current_fences_same_length_mutation_after_restore",
    ),
    (
        "codex-hepta-agentd",
        "circuit_task::source::tests::physical_current::original_source_current_fences_truncation_and_extra_tail_without_repair",
    ),
    (
        "codex-hepta-agentd",
        "circuit_task::source::tests::physical_current::original_source_input_read_is_readonly_and_requires_live_original_configuration",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::published_read::command_owner::q24_selector_command_binds_opaque_training_result_and_shared_dispatch",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::published_read::command_owner::q24_selector_command_lost_ack_recovers_original_signature_readonly",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::published_read::command_owner::q24_selector_command_recovered_missing_never_dispatches",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::published_read::command_owner::q24_selector_command_rejects_wrong_context_and_valid_renewal_before_dispatch",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::published_read::command_owner::q24_selector_command_evidence_readback_detects_live_withdrawal",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::published_read::command_owner::q24_selector_command_keeps_original_expiry_and_external_custody",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::published_read::command_owner::next_use_command::q24_next_use_command_attests_actual_different_c_and_shares_dispatch",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::published_read::command_owner::next_use_command::q24_next_use_command_lost_ack_recovers_exact_original_signature_readonly",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::published_read::command_owner::next_use_command::q24_next_use_command_early_dispatch_never_runs_c_or_resets_admission",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::published_read::command_owner::next_use_command::q24_next_use_command_pins_both_original_signatures_before_dispatch",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::published_read::command_owner::next_use_command::q24_next_use_command_readback_refuses_actual_publication_withdrawal",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::published_read::command_owner::next_use_command::q24_next_use_command_preserves_original_expiry_and_external_custody",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::training_command::bootstrap::tests::candidate_material::original_candidate_material_reconstructs_actual_pages_and_cold_original_signature",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::training_command::bootstrap::tests::candidate_material::original_candidate_material_readonly_preserves_no_update_missing_and_pending",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::training_command::bootstrap::tests::candidate_material::original_candidate_material_refuses_pages_renewal_window_withdrawal_and_cancel",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::material::command::serving::tests::ordinary_stage::ordinary_stage_without_resident_gate_never_dispatches_original_material",
    ),
    (
        "codex-hepta-agentd",
        "learning_iteration_evidence_client::material::command::serving::tests::ordinary_stage::ordinary_stage_recovery_keeps_original_missing_uncertain_without_claim",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::published_read::command_owner::next_use_command::readiness::q24_readiness_waits_for_actual_c_without_consuming_observer_dispatch",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::published_read::command_owner::next_use_command::readiness::q24_readiness_withdrawal_is_fatal_and_never_becomes_pending",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::published_read::command_owner::next_use_command::readiness::q24_readiness_completed_identity_cannot_revert_or_change_publication",
    ),
    (
        "codex-hepta-agentd",
        "runtime::tests::circuit_task_ingress::q24_tests::next_use_observer::observer_support::selection_owner::published_read::command_owner::next_use_command::readiness::q24_readiness_requires_original_selection_and_consumes_wrong_purpose",
    ),
    (
        "codex-hepta-learning-artifacts",
        "owner_service::publication_readback_tests::original_publication_readback_bounds_the_actual_transaction_scan",
    ),
    (
        "codex-hepta-learning-artifacts",
        "owner_service::publication_readback_tests::original_publication_readback_observes_lost_reply_without_republishing",
    ),
    (
        "codex-hepta-learning-artifacts",
        "owner_service::publication_readback_tests::original_publication_readback_leaves_pending_and_recovery_block_unchanged",
    ),
    (
        "codex-hepta-learning-artifacts",
        "owner_service::publication_readback_tests::original_publication_readback_cold_reopens_exact_pending_without_completion",
    ),
    (
        "codex-hepta-learning-artifacts",
        "owner_service::publication_readback_tests::original_publication_readback_refuses_missing_or_changed_expected_operation",
    ),
    (
        "codex-hepta-learning-artifacts",
        "owner_service::publication_readback_tests::original_publication_readback_refuses_actual_checkpoint_or_current_damage",
    ),
    (
        "codex-hepta-learning-artifacts",
        "owner_service::publication_readback_tests::original_publication_readback_uses_live_clock_not_an_old_request_timestamp",
    ),
)


class SeparateProfileCoverageTests(unittest.TestCase):
    def reports(self):
        return original.OriginalObserverCoverageTests().reports()

    def assess(self, root, log):
        return coverage.assess_original_observer_coverage(log, ET.tostring(root))[
            "exact_pass_coverage"
        ]

    def remove(self, root, log, names, *, xml=True, native=True):
        if xml:
            for suite in root.findall("testsuite"):
                for case in list(suite):
                    if case.get("name") in names:
                        suite.remove(case)
        if native:
            log = "\n".join(
                line
                for line in log.splitlines()
                if not any(line.endswith(" " + name) for name in names)
            )
        return log

    def test_all_original_current_and_source_groups_are_independently_required(self):
        source = tuple(
            (package, name)
            for _, package, names in coverage.SOURCE16D_EVIDENCE_GROUPS
            for name in names
        )
        self.assertEqual(source, EXPECTED_SOURCE)
        self.assertFalse(set(EXPECTED_CURRENT) & set(EXPECTED_SOURCE))
        self.assertEqual(coverage.EXPECTED_CASES, EXPECTED_CURRENT + EXPECTED_SOURCE)
        root, log = self.reports()
        self.assertTrue(self.assess(root, log))

    def test_current_only_report_cannot_supply_source_profile(self):
        for xml, native in [(True, False), (False, True), (True, True)]:
            with self.subTest(xml=xml, native=native):
                root, log = self.reports()
                log = self.remove(
                    root,
                    log,
                    {name for _, name in EXPECTED_SOURCE},
                    xml=xml,
                    native=native,
                )
                self.assertFalse(self.assess(root, log))

    def test_source_only_report_cannot_supply_current_profile(self):
        names = {
            name.replace(
                "learning_iteration_evidence_client::source16d::",
                "learning_iteration_evidence_client::",
                1,
            )
            for _, name in EXPECTED_SOURCE
        }
        for xml, native in [(True, False), (False, True), (True, True)]:
            with self.subTest(xml=xml, native=native):
                root, log = self.reports()
                log = self.remove(root, log, names, xml=xml, native=native)
                self.assertFalse(self.assess(root, log))

    def test_source_case_wrong_package_or_suite_cannot_supply_coverage(self):
        selected = EXPECTED_SOURCE[0][1]
        for attribute in ["classname", "suite"]:
            with self.subTest(attribute=attribute):
                root, log = self.reports()
                suite, case = next(
                    (suite, case)
                    for suite in root.findall("testsuite")
                    for case in suite.findall("testcase")
                    if case.get("name") == selected
                )
                if attribute == "suite":
                    suite.set("name", "foreign-package")
                else:
                    case.set("classname", "foreign-package")
                self.assertFalse(self.assess(root, log))

    def test_source_duplicate_skip_failure_or_rerun_is_rejected(self):
        selected = EXPECTED_SOURCE[0][1]
        for status in [
            "duplicate",
            "skipped",
            "failure",
            "error",
            "flakyFailure",
            "rerunFailure",
        ]:
            with self.subTest(status=status):
                root, log = self.reports()
                suite, case = next(
                    (suite, case)
                    for suite in root.findall("testsuite")
                    for case in suite.findall("testcase")
                    if case.get("name") == selected
                )
                if status == "duplicate":
                    ET.SubElement(suite, "testcase", **case.attrib)
                else:
                    ET.SubElement(case, status)
                self.assertFalse(self.assess(root, log))

    def test_source_terminal_status_is_required_before_the_original_summary(self):
        package, selected = EXPECTED_SOURCE[0]
        root, log = self.reports()
        missing = self.remove(root, log, {selected}, xml=False)
        self.assertFalse(
            self.assess(root, missing + f"\nPASS [0.1s] {package} {selected}")
        )
        lines = log.splitlines()
        for status in ["FAIL", "TIMEOUT", "EXECFAIL", "SKIP"]:
            changed = "\n".join(
                line.replace("PASS", status, 1)
                if line.endswith(" " + selected)
                else line
                for line in lines
            )
            self.assertFalse(self.assess(root, changed))

    def test_retained_execution_cannot_reuse_current_receipt_for_source_names(self):
        fixture = original.OriginalObserverCoverageTests()
        with tempfile.TemporaryDirectory() as temporary:
            record_path, xml_path, _ = fixture.retained(Path(temporary))
            result = coverage.assess_retained_original_observer_coverage(
                record_path, xml_path
            )
            self.assertTrue(result["exact_pass_coverage"])
            tree = ET.fromstring(xml_path.read_bytes())
            self.remove(tree, "", {name for _, name in EXPECTED_SOURCE})
            xml_path.write_bytes(ET.tostring(tree))
            self.assertFalse(
                coverage.assess_retained_original_observer_coverage(
                    record_path, xml_path
                )["exact_pass_coverage"]
            )

    def test_root_workflow_preserves_original_and_adds_exact_source_selector(self):
        workflow = (
            Path(__file__).resolve().parents[1]
            / ".github/workflows/hepta-daemon-learning-native.yml"
        )
        text = workflow.read_text()
        start = text.index("          import base64\n")
        end = text.index("          PY\n", start)
        driver = "\n".join(line[10:] for line in text[start:end].splitlines())
        tree = ast.parse(driver)
        parents = next(
            ast.literal_eval(node.value)
            for node in tree.body
            if isinstance(node, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "parents" for t in node.targets)
        )
        self.assertEqual(
            parents.count(
                "learning_iteration_evidence_client::tests::root::original_external_uid_returns_a_verified_receipt_through_held_pidfd"
            ),
            1,
        )
        self.assertEqual(
            parents.count(
                "learning_iteration_evidence_client::source16d::tests::root::original_external_uid_returns_a_verified_receipt_through_held_pidfd"
            ),
            1,
        )
        self.assertEqual(len(parents), len(set(parents)))
        root_calls = [
            n
            for n in ast.walk(tree)
            if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name)
            and n.func.id == "test"
            and n.args
            and isinstance(n.args[0], ast.Constant)
            and n.args[0].value == "root"
        ]
        self.assertEqual(len(root_calls), 1)
        source = ast.get_source_segment(driver, root_calls[0])
        self.assertIn('"--run-ignored", "only"', source)
        self.assertIn('"--test-threads", "1"', source)


if __name__ == "__main__":
    unittest.main()
