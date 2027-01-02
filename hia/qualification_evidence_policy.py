#!/usr/bin/env python3
"""Qualify the original Evidence crash child through its real parent protocol."""
import collections
import hashlib
import json
from pathlib import Path
import re

PACKAGE = "codex-hepta-evidence"
SCHEMA = "hepta.evidence.parent-delegated-selection.v2"
CHILD = "authbus_outbox_tests::crash_delivery_child"
PARENT = "authbus_outbox_tests::actual_process_crash_after_send_before_ack_redelivers_same_id"
SOURCE_PATH = "codex-rs/hepta-evidence/src/authbus_outbox_tests.rs"
# The retained original pin records the qualification baseline; it is not an
# alternative admission. The merged source keeps the crash child, parent, and
# helpers unchanged apart from comments, and adds typed AuthBus fixture values
# plus retained-delivery assertions outside that protocol.
ORIGINAL_SOURCE_SHA256 = "9044eb09e30db0cacda32304b6900ea6d224d6d0526cf6e590b2d143540624ca"
SOURCE_SHA256 = "c96edde2b45183006b3b22dd6bebcbdf0519d9fe44e5b91dd51f0a2f4424f3bd"
ORIGINAL_COMPILED_COUNT = 135
ORIGINAL_COMPILED_IDS_SHA256 = "beffa8e10708d6286f034789e15e743db7b98b5be9f549a366534ea2511c1bce"
ORIGINAL_REQUIRED_IDS = (
    ('codex-hepta-evidence', 'authbus_outbox::tests::current_issuer_scan_cannot_be_starved_by_older_epochs_or_other_issuers'),
    ('codex-hepta-evidence', 'authbus_outbox_quarantine_tests::quarantine_rechecks_current_issuer_and_does_not_retire_other_messages'),
    ('codex-hepta-evidence', 'authbus_outbox_quarantine_tests::quarantine_requires_current_fence_and_survives_reopen_without_acknowledgement'),
    ('codex-hepta-evidence', 'authbus_outbox_quarantine_tests::recovered_claim_reports_attempt_and_fences_expired_quarantine_worker'),
    ('codex-hepta-evidence', 'authbus_outbox_tests::actual_process_crash_after_send_before_ack_redelivers_same_id'),
    ('codex-hepta-evidence', 'authbus_outbox_tests::bounded_capacity_prunes_only_terminal_history_and_keeps_replay_consumed'),
    ('codex-hepta-evidence', 'authbus_outbox_tests::crash_delivery_child'),
    ('codex-hepta-evidence', 'authbus_outbox_tests::delivery_attempt_budget_quarantines_without_resending_forever'),
    ('codex-hepta-evidence', 'authbus_outbox_tests::enqueue_commit_response_loss_is_idempotent_across_reopen'),
    ('codex-hepta-evidence', 'authbus_outbox_tests::expired_lease_cannot_renew_retry_or_ack_before_or_after_reclaim'),
    ('codex-hepta-evidence', 'authbus_outbox_tests::expiry_and_current_revocation_are_terminal_and_never_acknowledged'),
    ('codex-hepta-evidence', 'authbus_outbox_tests::failed_insert_rolls_back_replay_and_direct_admission_cannot_be_upgraded'),
    ('codex-hepta-evidence', 'authbus_outbox_tests::missing_outbox_guard_is_rejected_on_reopen'),
    ('codex-hepta-evidence', 'authbus_outbox_tests::one_issuer_cannot_exhaust_the_global_active_outbox_across_epochs'),
    ('codex-hepta-evidence', 'authbus_outbox_tests::payload_route_and_retained_message_identity_cannot_be_substituted'),
    ('codex-hepta-evidence', 'authbus_outbox_tests::two_handles_serialize_claim_and_every_new_fence_rejects_old_worker'),
    ('codex-hepta-evidence', 'authbus_recovery::tests::altered_replay_checkpoint_schema_is_rejected_before_recovery'),
    ('codex-hepta-evidence', 'authbus_recovery::tests::every_replay_mutation_requires_exact_external_checkpoint_ack'),
    ('codex-hepta-evidence', 'authbus_recovery::tests::external_checkpoint_detects_real_old_database_restore'),
    ('codex-hepta-evidence', 'authbus_recovery::tests::issuer_retirement_proof_prunes_replay_rows_but_tombstone_prevents_resurrection'),
    ('codex-hepta-evidence', 'authbus_store::tests::capacity_failure_does_not_burn_a_new_replay_key'),
    ('codex-hepta-evidence', 'authbus_store::tests::independent_database_handles_cannot_both_admit_one_sequence'),
    ('codex-hepta-evidence', 'authbus_store::tests::rejected_authentication_does_not_consume_sequence'),
    ('codex-hepta-evidence', 'authbus_store::tests::replay_fence_survives_reopen_and_preserves_full_unsigned_sequence'),
    ('codex-hepta-evidence', 'authbus_time::tests::clamps_rollback_and_advances_only_forward'),
    ('codex-hepta-evidence', 'canonical::tests::nested_objects_have_stable_bytes_without_reordering_arrays'),
    ('codex-hepta-evidence', 'frontier_v2::tests::ledger_root_binds_migrations_qualification_and_replay_frontiers'),
    ('codex-hepta-evidence', 'frontier_v2::tests::v2_frontier_binds_every_production_identity_into_the_signing_domain'),
    ('codex-hepta-evidence', 'frontier_v2::tests::v2_frontier_deterministic_mutation_corpus_never_silently_preserves_identity'),
    ('codex-hepta-evidence', 'frontier_v2::tests::v2_frontier_rejects_a_ledger_root_or_source_identity_mismatch'),
    ('codex-hepta-evidence', 'frontier_v2::tests::v2_frontier_rejects_noncanonical_or_duplicate_signers'),
    ('codex-hepta-evidence', 'historical::tests::impossible_family_state_pairs_are_rejected'),
    ('codex-hepta-evidence', 'historical::tests::record_digest_has_fixed_family_oracles_and_binds_every_field'),
    ('codex-hepta-evidence', 'historical::tests::selectors_are_strictly_family_typed'),
    ('codex-hepta-evidence', 'historical_tests::historical_read_fails_closed_on_corrupt_authoritative_payload'),
    ('codex-hepta-evidence', 'historical_tests::missing_exact_ids_return_none_without_cross_family_fallback'),
    ('codex-hepta-evidence', 'historical_tests::provider_historical_read_fails_closed_on_corrupt_authoritative_payload'),
    ('codex-hepta-evidence', 'historical_tests::supported_families_project_exact_pending_and_terminal_records'),
    ('codex-hepta-evidence', 'provider_claim_tests::concurrent_enforced_claims_for_one_request_binding_have_one_owner'),
    ('codex-hepta-evidence', 'provider_claim_tests::enforced_claim_blocks_transport_changes_until_not_dispatched_is_proven'),
    ('codex-hepta-evidence', 'provider_effect_tests::accepted_effect_stays_indeterminate_when_reconcile_reports_rejected'),
    ('codex-hepta-evidence', 'provider_effect_tests::duplicate_dispatch_ack_after_quarantine_requires_status_lookup_source'),
    ('codex-hepta-evidence', 'provider_effect_tests::durable_status_accepted_fences_late_dispatch_transition'),
    ('codex-hepta-evidence', 'provider_effect_tests::durable_status_observation_binds_payload_and_persists_lookup_provenance'),
    ('codex-hepta-evidence', 'provider_effect_tests::durable_status_observation_rejects_unknown_intent'),
    ('codex-hepta-evidence', 'provider_effect_tests::effect_journal_quarantines_unknown_and_reconciles_after_restart'),
    ('codex-hepta-evidence', 'provider_effect_tests::effect_tables_are_append_only'),
    ('codex-hepta-evidence', 'provider_effect_tests::imported_pending_is_quarantined_before_dispatch_and_reconcile_only'),
    ('codex-hepta-evidence', 'provider_effect_tests::late_dispatch_ack_after_quarantine_requires_status_lookup_source'),
    ('codex-hepta-evidence', 'provider_effect_tests::qualification_boundary_lock_serializes_lookup_against_dispatch'),
    ('codex-hepta-evidence', 'provider_effect_tests::qualification_crash_after_send_reopen_reconciles_without_redispatch'),
    ('codex-hepta-evidence', 'provider_effect_tests::qualification_dispatch_ack_is_persisted_with_source_and_reopens'),
    ('codex-hepta-evidence', 'provider_effect_tests::qualification_dispatch_claim_has_one_concurrent_winner'),
    ('codex-hepta-evidence', 'provider_effect_tests::qualification_dispatch_claim_survives_reopen_without_redispatch'),
    ('codex-hepta-evidence', 'provider_effect_tests::qualification_dispatch_malformed_ack_quarantines_and_replay_does_not_send'),
    ('codex-hepta-evidence', 'provider_effect_tests::qualification_dispatch_rejects_cross_key_ack_without_mutating_other_effect'),
    ('codex-hepta-evidence', 'provider_effect_tests::qualification_dispatch_unsupported_capability_never_invokes_adapter'),
    ('codex-hepta-evidence', 'provider_effect_tests::qualification_reconcile_malformed_ack_quarantines_and_blocks_dispatch'),
    ('codex-hepta-evidence', 'provider_effect_tests::rejected_terminal_lookup_replay_is_idempotent_without_late_uncertainty'),
    ('codex-hepta-evidence', 'provider_effect_tests::reopen_orders_ack_and_uncertainty_by_per_key_time_not_cross_table_seq'),
    ('codex-hepta-evidence', 'provider_effect_tests::reopen_rejects_ack_uncertainty_timestamp_tie'),
    ('codex-hepta-evidence', 'provider_effect_tests::reopen_rejects_illegal_ack_even_when_late_uncertainty_exists'),
    ('codex-hepta-evidence', 'provider_effect_tests::reopen_rejects_late_uncertainty_after_terminal_ack'),
    ('codex-hepta-evidence', 'provider_effect_tests::reopen_rejects_missing_provider_ack_source_provenance'),
    ('codex-hepta-evidence', 'provider_effect_tests::reopen_rejects_provider_ack_source_check_drift_with_valid_rows'),
    ('codex-hepta-evidence', 'provider_effect_tests::same_key_payload_conflict_and_ack_binding_fail_closed'),
    ('codex-hepta-evidence', 'provider_effect_tests::terminal_effect_cannot_be_quarantined_or_replaced'),
    ('codex-hepta-evidence', 'provider_effect_tests::terminal_lookup_replay_is_idempotent_without_late_uncertainty'),
    ('codex-hepta-evidence', 'provider_effect_tests::unsupported_provider_capability_is_durable_indeterminate'),
    ('codex-hepta-evidence', 'provider_record::tests::unexpected_provider_column_types_are_corrupt'),
    ('codex-hepta-evidence', 'provider_tests::concurrent_provider_intent_replay_inserts_exactly_once'),
    ('codex-hepta-evidence', 'provider_tests::concurrent_provider_terminal_conflict_preserves_one_terminal'),
    ('codex-hepta-evidence', 'provider_tests::ephemeral_projection_round_trips_and_detects_projection_corruption'),
    ('codex-hepta-evidence', 'provider_tests::migration_0006_backfills_ephemeral_projection_without_rewriting_evidence'),
    ('codex-hepta-evidence', 'provider_tests::migration_0006_rejects_invalid_payload_shapes_and_rolls_back'),
    ('codex-hepta-evidence', 'provider_tests::open_rejects_legacy_provider_rows_without_host_binding_digest'),
    ('codex-hepta-evidence', 'provider_tests::open_rejects_missing_provider_schema_object'),
    ('codex-hepta-evidence', 'provider_tests::provider_evidence_never_persists_prompt_token_header_or_output_plaintext'),
    ('codex-hepta-evidence', 'provider_tests::provider_intent_rejects_orphaned_ephemeral_digests_before_insert'),
    ('codex-hepta-evidence', 'provider_tests::provider_projection_and_digest_corruption_fail_closed'),
    ('codex-hepta-evidence', 'provider_tests::provider_records_are_idempotent_pending_and_persistent'),
    ('codex-hepta-evidence', 'provider_tests::provider_tables_are_immutable_and_foreign_key_bound'),
    ('codex-hepta-evidence', 'provider_tests::provider_terminal_conflict_never_overwrites_original'),
    ('codex-hepta-evidence', 'provider_tests::provider_terminal_requires_exact_durable_intent'),
    ('codex-hepta-evidence', 'provider_tests::unary_completion_persists_without_synthetic_provider_fields'),
    ('codex-hepta-evidence', 'qualification_tests::claim_query_rejects_more_than_512_references'),
    ('codex-hepta-evidence', 'qualification_tests::concurrent_store_handles_serialize_conflicting_evidence_identity'),
    ('codex-hepta-evidence', 'qualification_tests::correction_and_revocation_are_append_only_and_non_resurrecting'),
    ('codex-hepta-evidence', 'qualification_tests::current_trust_rotation_or_revocation_invalidates_positive_verification'),
    ('codex-hepta-evidence', 'qualification_tests::evid_01_distinct_authenticated_principals_satisfy_independence'),
    ('codex-hepta-evidence', 'qualification_tests::evid_01_distinct_principals_sharing_one_signing_identity_are_not_independent'),
    ('codex-hepta-evidence', 'qualification_tests::evid_01_one_principal_cannot_satisfy_generator_and_evaluator_independence'),
    ('codex-hepta-evidence', 'qualification_tests::evid_02_wrong_tree_and_expired_candidate_are_unavailable'),
    ('codex-hepta-evidence', 'qualification_tests::evid_03_broken_predecessor_fails_reopen'),
    ('codex-hepta-evidence', 'qualification_tests::evid_03_corrupted_canonical_payload_fails_reopen'),
    ('codex-hepta-evidence', 'qualification_tests::evid_04_fixture_cannot_satisfy_hardware_claim'),
    ('codex-hepta-evidence', 'qualification_tests::exact_authenticated_retry_is_idempotent_but_payload_drift_conflicts'),
    ('codex-hepta-evidence', 'qualification_tests::failed_evidence_insert_rolls_back_authbus_replay_advance'),
    ('codex-hepta-evidence', 'qualification_tests::independent_decision_becomes_conflicting_when_candidate_evidence_set_changes'),
    ('codex-hepta-evidence', 'qualification_tests::independent_decision_binds_candidate_principal_key_role_and_evidence_set'),
    ('codex-hepta-evidence', 'qualification_tests::independent_decision_validity_outlives_short_ingress_auth_ttl'),
    ('codex-hepta-evidence', 'qualification_tests::lineage_mutation_is_principal_scoped_with_security_revocation_exception'),
    ('codex-hepta-evidence', 'qualification_tests::live_append_revalidates_warm_history_without_consuming_replay'),
    ('codex-hepta-evidence', 'qualification_tests::predecessor_traversal_fails_closed_beyond_256_edges'),
    ('codex-hepta-evidence', 'qualification_tests::replay_sequence_is_consumed_atomically_with_insert'),
    ('codex-hepta-evidence', 'summary_tests::empty_summary_is_explicitly_zero_for_supported_families'),
    ('codex-hepta-evidence', 'summary_tests::governance_summary_moves_from_pending_to_terminal'),
    ('codex-hepta-evidence', 'summary_tests::provider_summary_distinguishes_pending_and_indeterminate_attempts'),
    ('codex-hepta-evidence', 'summary_tests::summary_fails_closed_when_supported_schema_is_missing'),
    ('codex-hepta-evidence', 'tests::append_is_idempotent_and_survives_reopen'),
    ('codex-hepta-evidence', 'tests::composite_foreign_key_rejects_cross_action_receipt_projection'),
    ('codex-hepta-evidence', 'tests::concurrent_conflict_preserves_exactly_one_valid_record'),
    ('codex-hepta-evidence', 'tests::concurrent_exact_replay_produces_one_immutable_row'),
    ('codex-hepta-evidence', 'tests::conflicting_identity_never_overwrites_evidence'),
    ('codex-hepta-evidence', 'tests::corrupted_projection_schema_and_phase_are_classified_as_corrupt'),
    ('codex-hepta-evidence', 'tests::corrupted_stored_digest_fails_closed'),
    ('codex-hepta-evidence', 'tests::immutable_triggers_reject_updates_and_deletes_for_both_tables'),
    ('codex-hepta-evidence', 'tests::lineage_two_preserves_reserved_migration_checksums'),
    ('codex-hepta-evidence', 'tests::malformed_receipt_binding_is_rejected_before_insert'),
    ('codex-hepta-evidence', 'tests::noncanonical_stored_json_fails_closed_even_with_matching_digest'),
    ('codex-hepta-evidence', 'tests::open_classifies_migration_checksum_mismatch_as_corrupt'),
    ('codex-hepta-evidence', 'tests::open_classifies_non_database_file_as_corrupt'),
    ('codex-hepta-evidence', 'tests::open_does_not_touch_frozen_lineage_with_channel_0004'),
    ('codex-hepta-evidence', 'tests::open_existing_read_only_does_not_create_a_missing_store'),
    ('codex-hepta-evidence', 'tests::open_existing_read_only_reads_a_complete_store_without_mutating_it'),
    ('codex-hepta-evidence', 'tests::open_existing_read_only_rejects_a_partial_ledger_without_migrating_it'),
    ('codex-hepta-evidence', 'tests::open_rejects_foreign_key_violation_even_when_quick_check_is_ok'),
    ('codex-hepta-evidence', 'tests::open_rejects_missing_immutable_trigger_even_when_quick_check_is_ok'),
    ('codex-hepta-evidence', 'tests::open_requires_reserved_lineage_immutable_triggers'),
    ('codex-hepta-evidence', 'tests::receipt_read_rejects_decision_material_that_drifted_after_commit'),
    ('codex-hepta-evidence', 'tests::receipt_requires_its_exact_decisions'),
    ('codex-hepta-evidence', 'tests::signed_recovery_binding_rechecks_the_live_frontier_before_writing'),
    ('codex-hepta-evidence', 'tests::swapped_phase_and_invalid_schema_are_rejected'),
    ('codex-hepta-evidence', 'tests::unsupported_authbus_migration_slot_leaves_its_ledger_untouched'),
    ('codex-hepta-evidence', 'tests::upgrade_preserves_the_last_retained_authbus_time_observation'),
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def admit_source(source):
    path = Path(source) / SOURCE_PATH
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == SOURCE_SHA256,
            "original Evidence parent/child source changed")
    return {"path": str(path), "bytes": len(raw), "sha256": SOURCE_SHA256,
            "parent": [PACKAGE, PARENT], "child": [PACKAGE, CHILD],
            "expected_native_child_exit_code": 73,
            "parent_asserts_same_delivery_id_after_reopen": True,
            "parent_asserts_second_fence_and_attempt": True}


def admit_inventory(data):
    suites = data.get("rust-suites")
    require(isinstance(suites, dict) and set(suites) == {PACKAGE},
            "original Evidence compiled binary differs")
    compiled, ignored = [], []
    for binary, suite in suites.items():
        require(suite.get("binary-id") == binary and suite.get("package-name") == PACKAGE
                and suite.get("status") == "listed", "unbound Evidence compiled suite")
        cases = suite.get("testcases")
        require(isinstance(cases, dict), "missing Evidence case map")
        for name, row in cases.items():
            require(isinstance(name, str) and name and isinstance(row, dict)
                    and row.get("kind") == "test"
                    and row.get("filter-match") == {"status": "matches"}
                    and type(row.get("ignored")) is bool,
                    "unreviewed Evidence compiled test")
            identity = [binary, name]
            compiled.append(identity)
            if row["ignored"]:
                ignored.append(identity)
    compiled.sort()
    baseline = [list(row) for row in ORIGINAL_REQUIRED_IDS]
    serialized = (json.dumps(baseline, ensure_ascii=True, separators=(",", ":")) + "\n").encode()
    require(len(baseline) == ORIGINAL_COMPILED_COUNT
            and len(set(ORIGINAL_REQUIRED_IDS)) == ORIGINAL_COMPILED_COUNT
            and hashlib.sha256(serialized).hexdigest() == ORIGINAL_COMPILED_IDS_SHA256,
            "frozen original Evidence identity baseline differs")
    require(type(data.get("test-count")) is int
            and data["test-count"] == len(compiled)
            and len({tuple(row) for row in compiled}) == len(compiled),
            "current Evidence compiled count or unique identities differ")
    require(set(ORIGINAL_REQUIRED_IDS) <= {tuple(row) for row in compiled},
            "one of the original 135 Evidence identities changed or disappeared")
    require(ignored == [[PACKAGE, CHILD]], "only the original crash child may be delegated")
    selected = [row for row in compiled if row != [PACKAGE, CHILD]]
    require([PACKAGE, PARENT] in selected, "original crash/reopen parent missing")
    return {"schema": SCHEMA, "package": PACKAGE,
            "compiled_test_ids": compiled, "compiled_test_count": len(compiled),
            "compiled_binary_ids": [PACKAGE],
            "original_compiled_test_count": ORIGINAL_COMPILED_COUNT,
            "original_compiled_ids_sha256": ORIGINAL_COMPILED_IDS_SHA256,
            "additional_current_test_ids": [row for row in compiled
                if tuple(row) not in set(ORIGINAL_REQUIRED_IDS)],
            "selected_test_ids": selected, "selected_test_count": len(selected),
            "delegated_child_ids": [[PACKAGE, CHILD]],
            "required_parent_ids": [[PACKAGE, PARENT]],
            "reported_test_skip_count": 1, "skipped_binary_ids": [],
            "source_path": SOURCE_PATH, "source_sha256": SOURCE_SHA256,
            "standalone_child_qualified": False, "whole_product_qualified": False}


def command_arguments(selection):
    require(selection.get("schema") == SCHEMA and selection.get("package") == PACKAGE
            and selection.get("delegated_child_ids") == [[PACKAGE, CHILD]]
            and selection.get("required_parent_ids") == [[PACKAGE, PARENT]]
            and selection.get("reported_test_skip_count") == 1,
            "Evidence delegation contract differs")
    return ["--run-ignored", "all", "-E",
            "not (binary_id(=" + PACKAGE + ") & test(=" + CHILD + "))",
            "--success-output", "immediate"]


def admit_execution(data, selection, cases, log, source):
    require(selection == admit_inventory(data), "Evidence inventory changed after selection")
    binding = admit_source(source)
    actual = [[case.get("classname"), case.get("name")] for case in cases]
    require(actual and len(actual) == len({tuple(row) for row in actual})
            and collections.Counter(map(tuple, actual))
            == collections.Counter(map(tuple, selection["selected_test_ids"])),
            "JUnit does not equal all current independent Evidence tests")
    for case in cases:
        for element in case.iter():
            tag = element.tag.split("}")[-1].lower()
            require(tag not in ("failure", "error", "skipped")
                    and "rerun" not in tag and "retry" not in tag and "flaky" not in tag,
                    "Evidence case failed, skipped, or retried")
    plain = re.sub(r"\x1b\[[0-9;:]*m", "", log)
    summaries = re.findall(
        r"Summary\s+\[[^\]\n]+\]\s+(\d+) tests run:\s*"
        r"(\d+) passed(?: \(\d+ slow\))?,\s*(\d+) skipped", plain)
    direct_count = str(len(selection["selected_test_ids"]))
    require(len(summaries) == 1 and summaries[0] == (direct_count, direct_count, "1"),
            "Evidence nextest summary differs from all current independent tests + one delegated child")
    skipped_binaries = re.findall(r"(\d+)\s+(?:binary|binaries)\s+skipped\b", plain)
    require(all(int(value) == 0 for value in skipped_binaries), "Evidence binary skipped")
    require(not re.search(r"\b(?:RETRY|FLAKY|TIMEOUT|LEAK|FAIL|ABORT)\b", plain),
            "Evidence output contains a failure or retry")
    parent = next(case for case in cases if [case.get("classname"), case.get("name")]
                  == [PACKAGE, PARENT])
    return {"selection_schema": SCHEMA, "compiled_test_count": selection["compiled_test_count"],
            "original_compiled_test_count": ORIGINAL_COMPILED_COUNT,
            "additional_current_test_count": len(selection["additional_current_test_ids"]),
            "independent_executed_test_count": len(actual),
            "independent_executed_test_ids": sorted(actual),
            "delegated_child_count": 1, "delegated_child_ids": [[PACKAGE, CHILD]],
            "reported_test_skip_count": 1, "skipped_binary_ids": [],
            "original_parent_protocol": {**binding,
                "parent_junit_attributes": dict(parent.attrib),
                "original_parent_success_observed": True,
                "native_child_exit_73_asserted_by_original_parent": True,
                "reopen_same_id_fence_two_and_attempt_two_asserted_by_original_parent": True},
            "all_original_135_identities_accounted_for": True,
            "standalone_child_success_not_claimed": True,
            "whole_product_qualified": False}
