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
