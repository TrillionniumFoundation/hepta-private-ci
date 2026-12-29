use super::super::ContextAttachment;
use super::super::RunSnapshot;
use super::super::RuntimeComposition;
use super::*;
use crate::AgentdIntelligenceProductError;
use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

const START_MS: u64 = 100;
const DEADLINE_MS: u64 = 10_000;

fn coordinator() -> AgentRunCoordinator {
    AgentRunCoordinator::compose_runtime(RuntimeComposition {
        agent_id: "agent.cleanup".to_string(),
        supervisor_generation: 2,
        agentd_generation: 3,
        configuration_digest: "1".repeat(64),
        ports_digest: "2".repeat(64),
        max_active_runs: 1,
    })
    .expect("actual coordinator")
}

fn snapshot(deadline_ms: u64) -> RunSnapshot {
    RunSnapshot {
        run_id: "run.cleanup".to_string(),
        request_digest: "3".repeat(64),
        objective_digest: "4".repeat(64),
        body_digest: "5".repeat(64),
        artifact_set_digest: "6".repeat(64),
        authority_epoch: 7,
        generation: 3,
        fence_digest: "9".repeat(64),
        deadline_ms,
    }
}

fn attachment(snapshot: &RunSnapshot) -> ContextAttachment {
    ContextAttachment {
        run_id: snapshot.run_id.clone(),
        request_digest: snapshot.request_digest.clone(),
        objective_digest: snapshot.objective_digest.clone(),
        body_digest: snapshot.body_digest.clone(),
        artifact_set_digest: snapshot.artifact_set_digest.clone(),
        authority_epoch: snapshot.authority_epoch,
        generation: snapshot.generation,
        fence_digest: snapshot.fence_digest.clone(),
        deadline_ms: snapshot.deadline_ms,
        context_digest: "7".repeat(64),
        compilation_receipt_digest: "8".repeat(64),
    }
}

fn assert_new_run_closed(
    coordinator: &mut AgentRunCoordinator,
    original: &RunSnapshot,
    admitted: &RunReceipt,
) {
    let closed = RunReceipt {
        revision: 2,
        phase: RunPhase::Cancelled,
        cancel_reason: Some(CONTEXT_ADMISSION_FAILED.to_string()),
        terminal_observed: true,
        ..admitted.clone()
    };
    assert_eq!(coordinator.run(&admitted.run_id), Some(closed.clone()));
    assert_eq!(coordinator.active_run_count(), 0);
    // Even an explicitly earlier wall-clock sample cannot revive the tombstone.
    assert_eq!(
        coordinator.attach_context(START_MS, closed.revision, attachment(original)),
        Err(AgentRunError::InvalidTransition)
    );
    assert_eq!(
        coordinator.mark_dispatched(START_MS, &closed.run_id, closed.revision),
        Err(AgentRunError::ContextRequired)
    );
    assert_eq!(
        coordinator.start_run(START_MS, original.clone()),
        Ok(RunReceipt {
            idempotent: true,
            ..closed
        })
    );
}

#[test]
fn injected_budget_and_clock_errors_close_new_run_without_changing_the_error() {
    // These two errors are injected propagation cases, not observed clock faults
    // or elapsed-time evidence. Other tests exercise real deadline boundaries.
    for (label, source) in [
        ("TimedOut", AgentdIntelligenceProductError::TimedOut),
        ("Clock", AgentdIntelligenceProductError::Clock),
    ] {
        let mut coordinator = coordinator();
        let original = snapshot(DEADLINE_MS);
        let admitted = coordinator.start_run(START_MS, original.clone()).unwrap();
        let failure = coordinator
            .complete_context_admission(START_MS, &admitted, Err(source))
            .unwrap_err();
        assert_eq!(format!("{:?}", failure.source), label);
        assert_eq!(failure.cleanup, None);
        assert_new_run_closed(&mut coordinator, &original, &admitted);
    }
}

#[test]
fn real_mixed_attachment_failure_closes_new_run_and_keeps_the_tombstone() {
    let mut coordinator = coordinator();
    let original = snapshot(DEADLINE_MS);
    let admitted = coordinator.start_run(START_MS, original.clone()).unwrap();
    let mut mixed = attachment(&original);
    mixed.body_digest = "a".repeat(64);
    let attached = coordinator.attach_context(START_MS, admitted.revision, mixed);
    assert_eq!(attached, Err(AgentRunError::MixedSnapshot));
    let failure = coordinator
        .complete_context_admission(START_MS, &admitted, attached)
        .unwrap_err();
    assert_eq!(failure.source, AgentRunError::MixedSnapshot);
    assert_eq!(failure.cleanup, None);
    assert_new_run_closed(&mut coordinator, &original, &admitted);
}

#[test]
fn real_wall_clock_expiry_after_start_closes_new_run_before_returning_failure() {
    let wall_clock_ms = || {
        u64::try_from(
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_millis(),
        )
        .unwrap()
    };
    let start = wall_clock_ms();
    let deadline = start.checked_add(50).unwrap();
    let original = snapshot(deadline);
    let mut coordinator = coordinator();
    let admitted = coordinator.start_run(start, original.clone()).unwrap();
    assert!(wall_clock_ms() < deadline, "start before the real deadline");
    let observation_limit = Instant::now() + Duration::from_secs(2);
    let expired_at = loop {
        let now = wall_clock_ms();
        if now >= deadline {
            break now;
        }
        assert!(
            Instant::now() < observation_limit,
            "real clock did not reach deadline"
        );
        std::thread::sleep(Duration::from_millis((deadline - now).min(10)));
    };
    let attached = coordinator.attach_context(expired_at, admitted.revision, attachment(&original));
    assert_eq!(attached, Err(AgentRunError::DeadlineElapsed));
    let failure = coordinator
        .complete_context_admission(start, &admitted, attached)
        .unwrap_err();
    assert_eq!(failure.source, AgentRunError::DeadlineElapsed);
    assert_eq!(failure.cleanup, None);
    assert_new_run_closed(&mut coordinator, &original, &admitted);
}

#[test]
fn failed_idempotent_attempt_preserves_every_existing_run_phase_and_revision() {
    for target in [
        RunPhase::Admitted,
        RunPhase::ContextAttached,
        RunPhase::Dispatched,
        RunPhase::Cancelling,
        RunPhase::Cancelled,
        RunPhase::Succeeded,
        RunPhase::Failed,
        RunPhase::Indeterminate,
    ] {
        let mut coordinator = coordinator();
        let original = snapshot(DEADLINE_MS);
        let mut current = coordinator.start_run(START_MS, original.clone()).unwrap();
        if !matches!(target, RunPhase::Admitted | RunPhase::Cancelled) {
            current = coordinator
                .attach_context(START_MS, current.revision, attachment(&original))
                .unwrap();
        }
        if matches!(
            target,
            RunPhase::Dispatched
                | RunPhase::Cancelling
                | RunPhase::Succeeded
                | RunPhase::Failed
                | RunPhase::Indeterminate
        ) {
            current = coordinator
                .mark_dispatched(START_MS, &original.run_id, current.revision)
                .unwrap();
        }
        match target {
            RunPhase::Cancelled | RunPhase::Cancelling => {
                coordinator
                    .cancel_run(
                        START_MS,
                        &original.run_id,
                        current.revision,
                        "existing_owner_cancel",
                    )
                    .unwrap();
            }
            RunPhase::Succeeded | RunPhase::Failed => {
                coordinator
                    .observe_terminal(
                        &original.run_id,
                        current.revision,
                        target,
                        /*terminal_observed*/ true,
                    )
                    .unwrap();
            }
            RunPhase::Indeterminate => {
                coordinator
                    .observe_terminal(
                        &original.run_id,
                        current.revision,
                        target,
                        /*terminal_observed*/ false,
                    )
                    .unwrap();
            }
            RunPhase::Admitted | RunPhase::ContextAttached | RunPhase::Dispatched => {}
        }
        let before = coordinator.run(&original.run_id).unwrap();
        assert_eq!(before.phase, target);
        let active_before = coordinator.active_run_count();
        let repeated = coordinator.start_run(START_MS, original).unwrap();
        assert_eq!(
            repeated,
            RunReceipt {
                idempotent: true,
                ..before.clone()
            }
        );
        let failure = coordinator
            .complete_context_admission(
                START_MS,
                &repeated,
                Err(AgentdIntelligenceProductError::Clock),
            )
            .unwrap_err();
        assert!(matches!(
            failure.source,
            AgentdIntelligenceProductError::Clock
        ));
        assert_eq!(failure.cleanup, None);
        assert_eq!(coordinator.run(&repeated.run_id), Some(before));
        assert_eq!(coordinator.active_run_count(), active_before);
    }
}

#[test]
fn cleanup_conflict_preserves_original_error_and_the_changed_record() {
    let mut coordinator = coordinator();
    let original = snapshot(DEADLINE_MS);
    let admitted = coordinator.start_run(START_MS, original.clone()).unwrap();
    // Deliberately violate the helper's same-attempt precondition using a real
    // successful transition. The cleanup must report that failure, not undo it.
    let changed = coordinator
        .attach_context(START_MS, admitted.revision, attachment(&original))
        .unwrap();
    let failure = coordinator
        .complete_context_admission(
            START_MS,
            &admitted,
            Err(AgentdIntelligenceProductError::Clock),
        )
        .unwrap_err();
    assert!(matches!(
        failure.source,
        AgentdIntelligenceProductError::Clock
    ));
    assert_eq!(failure.cleanup, Some(AgentRunError::Conflict));
    assert_eq!(coordinator.run(&admitted.run_id), Some(changed));
}

#[test]
fn cleanup_missing_run_preserves_original_error_and_does_not_create_a_record() {
    let mut coordinator = coordinator();
    let original = snapshot(DEADLINE_MS);
    let admitted = coordinator.start_run(START_MS, original).unwrap();
    let (_, closed) = coordinator
        .cancel_run(
            START_MS,
            &admitted.run_id,
            admitted.revision,
            "existing_owner_cancel",
        )
        .unwrap();
    coordinator
        .remove_closed_run(&closed.run_id, closed.revision)
        .unwrap();
    let failure = coordinator
        .complete_context_admission(
            START_MS,
            &admitted,
            Err(AgentdIntelligenceProductError::TimedOut),
        )
        .unwrap_err();
    assert!(matches!(
        failure.source,
        AgentdIntelligenceProductError::TimedOut
    ));
    assert_eq!(failure.cleanup, Some(AgentRunError::RunNotFound));
    assert_eq!(coordinator.run(&admitted.run_id), None);
}

#[test]
fn successful_new_and_idempotent_attachment_keep_original_receipts() {
    let mut coordinator = coordinator();
    let original = snapshot(DEADLINE_MS);
    let admitted = coordinator.start_run(START_MS, original.clone()).unwrap();
    let attached = coordinator.attach_context(START_MS, admitted.revision, attachment(&original));
    let expected = attached.clone().unwrap();
    assert_eq!(
        coordinator
            .complete_context_admission(START_MS, &admitted, attached)
            .unwrap(),
        expected
    );
    let repeated = coordinator.start_run(START_MS, original.clone()).unwrap();
    let attached = coordinator.attach_context(START_MS, repeated.revision, attachment(&original));
    let expected_repeat = RunReceipt {
        idempotent: true,
        ..expected.clone()
    };
    assert_eq!(
        coordinator
            .complete_context_admission(START_MS, &repeated, attached)
            .unwrap(),
        expected_repeat
    );
    assert_eq!(coordinator.run(&admitted.run_id), Some(expected));
    assert_eq!(coordinator.active_run_count(), 1);
}

#[test]
fn run_start_projection_never_rounds_a_fractional_objective_deadline_up() {
    let mut record = crate::objective_runtime::test_run_start_record(
        "run.fractional-deadline",
        /*sequence*/ 1,
        codex_hepta_learning_ledger::RunStartObjectiveDispositionV1::Compiled,
    );
    record.admission.deadline_unix_micros = 10_500;
    let mut owner = coordinator();
    let admitted = owner
        .start_revalidated_run_start(/*now_ms*/ 9, &record)
        .expect("the original objective is still live");
    assert_eq!(admitted.deadline_ms, 10);
    assert!(admitted.deadline_ms * 1_000 <= record.admission.deadline_unix_micros);
    assert_eq!(
        coordinator().start_revalidated_run_start(/*now_ms*/ 10, &record),
        Err(AgentRunError::InvalidDeadline)
    );
}
