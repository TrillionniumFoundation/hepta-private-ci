use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn actual_control_cancel_and_bulk_drain_update_tracked_receipts() {
    let (root, _registry, state) = super::super::isolation_tests::fixture().expect("State fixture");
    let signer = ed25519_dalek::SigningKey::from_bytes(&[41; 32]);
    let runner = Arc::new(
        crate::intelligence_authority_test_support::fixture_runner(
            root.path().join("authority.json"),
            crate::IntelligenceAuthorityVerifierV1 {
                signer_id: "host.authority".to_string(),
                signer_key_epoch: 1,
                verifying_key: signer.verifying_key().to_bytes(),
            },
        )
        .expect("runner"),
    );
    let telemetry = runner.telemetry();
    assert!(state.intelligence_product.set(runner).is_ok());
    let generation = state.runtime.lock().expect("runtime").current_generation;
    for (request_id, run_id) in [(1, "run.control.observed"), (2, "run.drain.observed")] {
        let snapshot = crate::AgentRunSnapshot {
            run_id: run_id.to_string(),
            request_digest: "1".repeat(64),
            objective_digest: "2".repeat(64),
            body_digest: "3".repeat(64),
            artifact_set_digest: "4".repeat(64),
            authority_epoch: 7,
            generation,
            fence_digest: super::super::objective_run_fence(&state.identity, generation),
            deadline_ms: unix_now_ms().expect("clock") + 60_000,
        };
        let response = state
            .response(
                request_id,
                /*spawn_generation*/ 1,
                crate::AgentdMethod::RunStart { snapshot },
            )
            .await
            .expect("actual control start");
        assert!(matches!(
            response.payload,
            crate::AgentdPayload::RunReceipt(_)
        ));
        let runs = state.runs.lock().expect("coordinator");
        let receipt = runs.run(run_id).expect("actual owner receipt");
        state.track_intelligence_receipt(&receipt);
    }
    let receipt = state
        .runs
        .lock()
        .expect("coordinator")
        .run("run.control.observed")
        .expect("receipt");
    let response = state
        .response(
            /*request_id*/ 3,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::RunCancel {
                run_id: receipt.run_id,
                expected_revision: receipt.revision,
                reason: "fixture cancellation".to_string(),
            },
        )
        .await
        .expect("actual control cancellation");
    assert!(matches!(
        response.payload,
        crate::AgentdPayload::RunCancellation(_)
    ));
    let cancelled = telemetry
        .run_phase_dwell_snapshot("run.control.observed", unix_now_ms().expect("clock"))
        .expect("observed cancellation");
    assert!(
        cancelled
            .durations
            .iter()
            .any(|row| row.phase == crate::RunPhase::Cancelled && row.current)
    );
    state.mark_draining().expect("real bulk drain");
    let drained = telemetry
        .run_phase_dwell_snapshot("run.drain.observed", unix_now_ms().expect("clock"))
        .expect("observed drain");
    assert!(
        drained
            .durations
            .iter()
            .any(|row| row.phase == crate::RunPhase::Cancelled && row.current)
    );
    assert_eq!(telemetry.snapshot().tracked_run_dwell, 2);
    assert!(!telemetry.snapshot().provider_configured);
}

#[tokio::test]
async fn bound_control_transitions_preserve_tracked_receipts_and_exact_admission() {
    let (root, _registry, state) = super::super::isolation_tests::fixture().expect("State fixture");
    let signer = ed25519_dalek::SigningKey::from_bytes(&[41; 32]);
    let runner = Arc::new(
        crate::intelligence_authority_test_support::fixture_runner(
            root.path().join("authority.json"),
            crate::IntelligenceAuthorityVerifierV1 {
                signer_id: "host.authority".to_string(),
                signer_key_epoch: 1,
                verifying_key: signer.verifying_key().to_bytes(),
            },
        )
        .expect("runner"),
    );
    let telemetry = runner.telemetry();
    assert!(state.intelligence_product.set(runner).is_ok());
    let generation = state.runtime.lock().expect("runtime").current_generation;
    let snapshot = crate::AgentRunSnapshot {
        run_id: "run.bound.observed".to_string(),
        request_digest: "1".repeat(64),
        objective_digest: "2".repeat(64),
        body_digest: "3".repeat(64),
        artifact_set_digest: "4".repeat(64),
        authority_epoch: 7,
        generation,
        fence_digest: super::super::objective_run_fence(&state.identity, generation),
        deadline_ms: unix_now_ms().expect("clock") + 60_000,
    };
    let started = state
        .response(
            /*request_id*/ 1,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::RunStart {
                snapshot: snapshot.clone(),
            },
        )
        .await
        .expect("actual control start");
    let crate::AgentdPayload::RunReceipt(started) = started.payload else {
        panic!("RunStart must return its actual receipt");
    };
    {
        let runs = state.runs.lock().expect("coordinator");
        let receipt = runs.run(&snapshot.run_id).expect("actual owner receipt");
        state.track_intelligence_receipt(&receipt);
    }
    let context_digest = "5".repeat(64);
    let compilation_receipt_digest = "6".repeat(64);
    let attached = state
        .response(
            /*request_id*/ 2,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::RunAttachContext {
                expected_revision: started.revision,
                attachment: crate::AgentContextAttachment {
                    run_id: snapshot.run_id.clone(),
                    request_digest: snapshot.request_digest.clone(),
                    objective_digest: snapshot.objective_digest.clone(),
                    body_digest: snapshot.body_digest.clone(),
                    artifact_set_digest: snapshot.artifact_set_digest.clone(),
                    authority_epoch: snapshot.authority_epoch,
                    generation: snapshot.generation,
                    fence_digest: snapshot.fence_digest.clone(),
                    deadline_ms: snapshot.deadline_ms,
                    context_digest: context_digest.clone(),
                    compilation_receipt_digest: compilation_receipt_digest.clone(),
                },
            },
        )
        .await
        .expect("actual context attachment");
    let crate::AgentdPayload::RunReceipt(attached) = attached.payload else {
        panic!("context attachment must return its actual receipt");
    };
    let mut binding = crate::AgentRunBinding {
        snapshot: snapshot.clone(),
        expected_revision: attached.revision,
        context_digest,
        compilation_receipt_digest,
    };
    let dispatched = state
        .response(
            /*request_id*/ 3,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::RunMarkBoundDispatched {
                binding: binding.clone(),
            },
        )
        .await
        .expect("actual bound dispatch");
    let crate::AgentdPayload::RunReceipt(dispatched) = dispatched.payload else {
        panic!("bound dispatch must return its actual receipt");
    };
    assert_eq!(dispatched.phase, crate::AgentRunPhase::Dispatched);
    assert!(
        telemetry
            .run_phase_dwell_snapshot(&snapshot.run_id, unix_now_ms().expect("clock"))
            .expect("tracked dispatch")
            .durations
            .iter()
            .any(|row| row.phase == crate::RunPhase::Dispatched && row.current)
    );
    binding.expected_revision = dispatched.revision;
    let mut foreign = binding.clone();
    foreign.snapshot.request_digest = "9".repeat(64);
    assert!(
        state
            .response(
                /*request_id*/ 4,
                /*spawn_generation*/ 1,
                crate::AgentdMethod::RunCancelBound {
                    binding: foreign,
                    reason: "foreign admission".to_string(),
                },
            )
            .await
            .is_err()
    );
    let after_rejection = state
        .runs
        .lock()
        .expect("coordinator")
        .run(&snapshot.run_id)
        .expect("retained actual owner");
    assert_eq!(after_rejection.revision, dispatched.revision);
    assert_eq!(after_rejection.phase, crate::RunPhase::Dispatched);
    let cancelled = state
        .response(
            /*request_id*/ 5,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::RunCancelBound {
                binding: binding.clone(),
                reason: "original owner cancellation".to_string(),
            },
        )
        .await
        .expect("actual bound cancellation");
    let crate::AgentdPayload::RunCancellation(cancelled) = cancelled.payload else {
        panic!("bound cancellation must return its actual receipt");
    };
    assert_eq!(cancelled.receipt.phase, crate::AgentRunPhase::Cancelling);
    assert!(
        telemetry
            .run_phase_dwell_snapshot(&snapshot.run_id, unix_now_ms().expect("clock"))
            .expect("tracked cancellation")
            .durations
            .iter()
            .any(|row| row.phase == crate::RunPhase::Cancelling && row.current)
    );
    binding.expected_revision = cancelled.receipt.revision;
    let terminal = state
        .response(
            /*request_id*/ 6,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::RunObserveBoundTerminal {
                observation: crate::AgentRunTerminalObservation {
                    binding,
                    phase: crate::AgentRunPhase::Cancelled,
                    terminal_observed: true,
                },
            },
        )
        .await
        .expect("actual terminal owner observation");
    let crate::AgentdPayload::RunReceipt(terminal) = terminal.payload else {
        panic!("bound terminal observation must return its actual receipt");
    };
    assert_eq!(terminal.phase, crate::AgentRunPhase::Cancelled);
    assert!(terminal.terminal_observed);
    assert!(
        telemetry
            .run_phase_dwell_snapshot(&snapshot.run_id, unix_now_ms().expect("clock"))
            .expect("tracked terminal")
            .durations
            .iter()
            .any(|row| row.phase == crate::RunPhase::Cancelled && row.current)
    );
    assert_eq!(telemetry.snapshot().tracked_run_dwell, 1);
}

#[tokio::test]
async fn shared_status_and_bound_reconciliation_observe_actual_owner_receipts() {
    let (root, _registry, state) = super::super::isolation_tests::fixture().expect("State fixture");
    let signer = ed25519_dalek::SigningKey::from_bytes(&[41; 32]);
    let runner = Arc::new(
        crate::intelligence_authority_test_support::fixture_runner(
            root.path().join("authority.json"),
            crate::IntelligenceAuthorityVerifierV1 {
                signer_id: "host.authority".to_string(),
                signer_key_epoch: 1,
                verifying_key: signer.verifying_key().to_bytes(),
            },
        )
        .expect("runner"),
    );
    let telemetry = runner.telemetry();
    assert!(state.intelligence_product.set(runner).is_ok());
    let generation = state.runtime.lock().expect("runtime").current_generation;
    for (request_id, run_id, bound) in [
        (1, "run.shared.status.observed", false),
        (2, "run.bound.read.observed", true),
    ] {
        let snapshot = crate::AgentRunSnapshot {
            run_id: run_id.to_string(),
            request_digest: "1".repeat(64),
            objective_digest: "2".repeat(64),
            body_digest: "3".repeat(64),
            artifact_set_digest: "4".repeat(64),
            authority_epoch: 7,
            generation,
            fence_digest: super::super::objective_run_fence(&state.identity, generation),
            deadline_ms: unix_now_ms().expect("clock") + 60_000,
        };
        state
            .response(
                request_id,
                /*spawn_generation*/ 1,
                crate::AgentdMethod::RunStart {
                    snapshot: snapshot.clone(),
                },
            )
            .await
            .expect("actual control start");
        let terminal = {
            let mut runs = state.runs.lock().expect("coordinator");
            let started = runs.run(run_id).expect("actual owner receipt");
            state.track_intelligence_receipt(&started);
            runs.cancel_run(
                unix_now_ms().expect("clock"),
                run_id,
                started.revision,
                "actual owner cancelled before dispatch",
            )
            .expect("real coordinator cancellation")
            .1
        };
        assert!(
            telemetry
                .run_phase_dwell_snapshot(run_id, unix_now_ms().expect("clock"))
                .expect("original tracked admission")
                .durations
                .iter()
                .any(|row| row.phase == crate::RunPhase::Admitted && row.current)
        );
        let method = if bound {
            crate::AgentdMethod::RunReconciliationState {
                run_id: run_id.to_string(),
            }
        } else {
            crate::AgentdMethod::RunStatus {
                run_id: run_id.to_string(),
            }
        };
        let observed = state
            .response(request_id + 2, /*spawn_generation*/ 1, method)
            .await
            .expect("actual owner status read");
        let receipt = match observed.payload {
            crate::AgentdPayload::RunStatus { run: Some(receipt) } if !bound => receipt,
            crate::AgentdPayload::RunReconciliationState { run: Some(run) } if bound => {
                assert_eq!(run.snapshot, snapshot);
                run.receipt
            }
            _ => panic!("the original status route must return its real owner"),
        };
        assert_eq!(receipt.revision, terminal.revision);
        assert_eq!(receipt.phase, crate::AgentRunPhase::Cancelled);
        assert!(receipt.terminal_observed);
        assert!(
            telemetry
                .run_phase_dwell_snapshot(run_id, unix_now_ms().expect("clock"))
                .expect("fresh actual owner observation")
                .durations
                .iter()
                .any(|row| row.phase == crate::RunPhase::Cancelled && row.current)
        );
    }
    let missing = state
        .response(
            /*request_id*/ 5,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::RunReconciliationState {
                run_id: "missing.owner".to_string(),
            },
        )
        .await
        .expect("unknown run remains an empty read");
    assert_eq!(
        missing.payload,
        crate::AgentdPayload::RunReconciliationState { run: None }
    );
    assert_eq!(telemetry.snapshot().tracked_run_dwell, 2);
}
