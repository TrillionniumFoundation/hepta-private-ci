use super::*;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use crate::DurableOperationError;
use crate::DurableOperationRecord;
use crate::DurableOutboxState;
use crate::OutboxStatusV1;
use crate::ReconciliationOutcome;
use crate::ReconciliationReceiptV1;
use crate::StandaloneSqliteOperationIntentV1;

fn receipt() -> ReconciliationReceiptV1 {
    ReconciliationReceiptV1 {
        outcome: ReconciliationOutcome::Applied,
        evidence_digest: Digest32::of_bytes(b"terminal evidence"),
        observer_id: StableId::new("observer:test").expect("observer id"),
        observer_generation: Generation::new(/*value*/ 1).expect("generation"),
    }
}

fn record() -> DurableOperationRecord {
    DurableOperationRecord {
        intent: StandaloneSqliteOperationIntentV1 {
            scope_id: StableId::new("scope:test").expect("scope id"),
            operation_id: StableId::new("operation:test").expect("operation id"),
            expected_predecessor: None,
            destination: StableId::new("destination:test").expect("destination id"),
            payload_digest: Digest32::of_bytes(b"payload"),
            owner_generation: Generation::new(/*value*/ 1).expect("generation"),
        },
        semantic_digest: Digest32::of_bytes(b"semantic digest"),
        revision: 1,
        writer_fence: 1,
        state: DurableOperationState::Dispatching,
        authority_epoch: None,
        authority_digest: None,
        dispatch_digest: None,
        indeterminate_digest: None,
        terminal_outcome: None,
        terminal_evidence_digest: None,
        terminal_observer_id: None,
        terminal_observer_generation: None,
        created_at_unix_ms: 1,
        updated_at_unix_ms: 1,
        terminal_at_unix_ms: None,
    }
}

fn terminal_record(receipt: &ReconciliationReceiptV1) -> DurableOperationRecord {
    DurableOperationRecord {
        state: DurableOperationState::Applied,
        terminal_outcome: Some(receipt.outcome),
        terminal_evidence_digest: Some(receipt.evidence_digest),
        terminal_observer_id: Some(receipt.observer_id.clone()),
        terminal_observer_generation: Some(receipt.observer_generation),
        ..record()
    }
}

#[test]
fn terminal_replay_preserves_tuple_semantics_and_does_not_increment_revision() {
    let mut receipt = receipt();
    for outcome in [
        ReconciliationOutcome::Applied,
        ReconciliationOutcome::NotApplied,
        ReconciliationOutcome::Quarantined,
    ] {
        receipt.outcome = outcome;
        for state in [
            DurableOperationState::Applied,
            DurableOperationState::NotApplied,
            DurableOperationState::Quarantined,
        ] {
            let record = DurableOperationRecord {
                state,
                revision: u64::MAX,
                ..terminal_record(&receipt)
            };
            assert_eq!(
                operation(&record, &receipt, &record.intent.operation_id).expect("exact replay"),
                OperationDecision::Replay
            );
        }
    }
}

#[test]
fn terminal_tuple_conflicts_keep_caller_identity_before_counter_overflow() {
    let receipt = receipt();
    let original = DurableOperationRecord {
        revision: u64::MAX,
        ..terminal_record(&receipt)
    };
    let mut variants = vec![original; 8];
    variants[0].terminal_outcome = None;
    variants[1].terminal_outcome = Some(ReconciliationOutcome::NotApplied);
    variants[2].terminal_evidence_digest = None;
    variants[3].terminal_evidence_digest = Some(Digest32::of_bytes(b"different evidence"));
    variants[4].terminal_observer_id = None;
    variants[5].terminal_observer_id = Some(StableId::new("observer:other").expect("observer"));
    variants[6].terminal_observer_generation = None;
    variants[7].terminal_observer_generation =
        Some(Generation::new(/*value*/ 2).expect("generation"));
    let requested_id = StableId::new("requested:operation").expect("requested id");
    for record in variants {
        match operation(&record, &receipt, &requested_id).expect_err("tuple conflict") {
            DurableOperationError::Conflict(actual) => assert_eq!(actual, requested_id),
            error => panic!("unexpected error: {error}"),
        }
    }
}

#[test]
fn state_transition_keeps_checked_u64_revision_and_original_error_order() {
    let mut receipt = receipt();
    for (outcome, target) in [
        (
            ReconciliationOutcome::Applied,
            DurableOperationState::Applied,
        ),
        (
            ReconciliationOutcome::NotApplied,
            DurableOperationState::NotApplied,
        ),
        (
            ReconciliationOutcome::Quarantined,
            DurableOperationState::Quarantined,
        ),
    ] {
        receipt.outcome = outcome;
        for state in [
            DurableOperationState::Prepared,
            DurableOperationState::Dispatching,
            DurableOperationState::Dispatched,
            DurableOperationState::Indeterminate,
        ] {
            for revision in [0, 1, i64::MAX as u64, u64::MAX - 1, u64::MAX] {
                let record = DurableOperationRecord {
                    state,
                    revision,
                    ..record()
                };
                let actual = operation(&record, &receipt, &record.intent.operation_id);
                if state == DurableOperationState::Prepared {
                    assert!(matches!(
                        actual,
                        Err(DurableOperationError::InvalidTransition {
                            from: DurableOperationState::Prepared,
                            to: "terminal_observation",
                        })
                    ));
                } else if revision == u64::MAX {
                    assert!(matches!(actual, Err(DurableOperationError::Capacity)));
                } else {
                    assert_eq!(
                        actual.expect("transition"),
                        OperationDecision::Apply {
                            state: target,
                            revision: revision + 1,
                        }
                    );
                }
            }
        }
    }
}

#[test]
fn complete_maximum_length_observer_identity_controls_replay() {
    let mut receipt = receipt();
    let maximum_length = 128;
    receipt.observer_id = StableId::new("a".repeat(maximum_length)).expect("maximum id");
    let mut record = terminal_record(&receipt);
    assert_eq!(
        operation(&record, &receipt, &record.intent.operation_id).expect("matching full id"),
        OperationDecision::Replay
    );
    let prefix_length = maximum_length - 1;
    record.terminal_observer_id = Some(
        StableId::new(format!("{}z", "a".repeat(prefix_length))).expect("different final byte"),
    );
    assert!(matches!(
        operation(&record, &receipt, &record.intent.operation_id),
        Err(DurableOperationError::Conflict(_))
    ));
}

#[test]
fn outbox_acknowledgement_preserves_noop_and_checked_fence() {
    for state in [
        DurableOutboxState::Queued,
        DurableOutboxState::Leased,
        DurableOutboxState::Acknowledged,
        DurableOutboxState::Indeterminate,
        DurableOutboxState::Quarantined,
    ] {
        for fence in [0, 1, i64::MAX as u64, u64::MAX - 1, u64::MAX] {
            let status = OutboxStatusV1 {
                intent: record().intent,
                state,
                fence,
                attempts: 3,
                worker_id: None,
                lease_until_unix_ms: None,
                next_eligible_unix_ms: 4,
                acknowledgement_digest: None,
                created_at_unix_ms: 1,
                updated_at_unix_ms: 2,
                terminal_at_unix_ms: None,
            };
            let actual = outbox_fence(&status);
            #[cfg(feature = "hia-native")]
            assert_eq!(
                actual.as_ref().map_err(ToString::to_string),
                oracle::outbox_fence(&status)
                    .as_ref()
                    .map_err(ToString::to_string)
            );
            if state == DurableOutboxState::Acknowledged {
                assert_eq!(actual.expect("acknowledged noop"), None);
            } else if fence == u64::MAX {
                assert!(matches!(actual, Err(DurableOperationError::Capacity)));
            } else {
                assert_eq!(actual.expect("checked fence"), Some(fence + 1));
            }
        }
    }
}

#[cfg(feature = "hia-native")]
#[test]
fn native_terminal_decisions_match_original_expressions_across_optional_fields() {
    let receipt = receipt();
    for state in [
        DurableOperationState::Prepared,
        DurableOperationState::Dispatching,
        DurableOperationState::Dispatched,
        DurableOperationState::Indeterminate,
        DurableOperationState::Applied,
        DurableOperationState::NotApplied,
        DurableOperationState::Quarantined,
    ] {
        for revision in [0, i64::MAX as u64, u64::MAX] {
            for presence in 0_u8..16 {
                let mut record = terminal_record(&receipt);
                record.state = state;
                record.revision = revision;
                if presence & 1 == 0 {
                    record.terminal_outcome = None;
                }
                if presence & 2 == 0 {
                    record.terminal_evidence_digest = None;
                }
                if presence & 4 == 0 {
                    record.terminal_observer_id = None;
                }
                if presence & 8 == 0 {
                    record.terminal_observer_generation = None;
                }
                assert_eq!(
                    operation(&record, &receipt, &record.intent.operation_id)
                        .map_err(|error| error.to_string()),
                    oracle::operation(&record, &receipt, &record.intent.operation_id)
                        .map_err(|error| error.to_string())
                );
            }
        }
    }
}
