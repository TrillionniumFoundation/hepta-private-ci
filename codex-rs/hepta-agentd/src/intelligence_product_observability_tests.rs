use super::*;
use pretty_assertions::assert_eq;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_seven_owner_work_and_admission_feed_observability() {
    let (fixture, trust) = signed::signed_fixture();
    let root = authority_test_directory().expect("private authority directory");
    let authority = root.path().join("authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let candidate_count = fixture.request.legal_candidates.candidates.len() as u64;
    let runner = fixture_runner(authority, authority_verifier())
        .expect("runner")
        .with_evaluation_trust(trust)
        .expect("evaluator trust");
    let telemetry = runner.telemetry();
    let mut coordinator = product_test_coordinator();
    let outcome = runner
        .prepare_and_admit(&mut coordinator, fixture.request, fixture.inputs)
        .await
        .expect("real owner preparation and admission");
    let AgentdIntelligenceAdmittedOutcomeV1::Ready { run_receipt, .. } = outcome else {
        panic!("real owners should select the fixture candidate");
    };
    let snapshot = telemetry.snapshot();
    assert_eq!(snapshot.ready_runs, 1);
    assert_eq!(snapshot.canonical_rejections, 0);
    assert_eq!(snapshot.candidate_count_total, candidate_count);
    assert_eq!(snapshot.stages.len(), 7);
    for stage in &snapshot.stages {
        assert_eq!(stage.latency_observations, 1);
        assert_eq!(
            stage.rejected
                + stage.unavailable
                + stage.timed_out
                + stage.quarantined
                + stage.indeterminate,
            0
        );
    }
    assert!(snapshot.authority_manifest_reads >= 7);
    assert_eq!(
        snapshot.authority_manifest_reads,
        snapshot.manifest_verification_observations
    );
    let dwell = telemetry
        .run_phase_dwell_snapshot(&run_receipt.run_id, wall_clock_ms().expect("clock"))
        .expect("actual admitted run");
    assert!(
        dwell
            .durations
            .iter()
            .any(|row| row.phase == crate::RunPhase::ContextAttached && row.current)
    );
    assert_eq!(runner.worker_telemetry().active_workers, 0);
    assert_eq!(snapshot.permit_hold_observations, 2);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_owner_rejection_keeps_failure_class_and_does_not_invoke_later_stages() {
    let (mut fixture, trust) = signed::signed_fixture();
    fixture.inputs.utility_contributions.objective_digest = digest("wrong utility objective");
    let root = authority_test_directory().expect("private directory");
    let authority = root.path().join("authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let runner = fixture_runner(authority, authority_verifier())
        .expect("runner")
        .with_evaluation_trust(trust)
        .expect("trust");
    let coordinator = product_test_coordinator();
    assert!(matches!(
        runner
            .prepare(&coordinator, fixture.request, fixture.inputs)
            .await,
        Err(AgentdIntelligenceProductError::Canonical(
            CanonicalIntelligenceError::PortFailure {
                stage: CanonicalStageV1::UtilityEvaluated,
                class: CanonicalPortFailureClassV1::Rejected,
                ..
            }
        ))
    ));
    let snapshot = runner.telemetry().snapshot();
    assert_eq!(snapshot.stages[0].latency_observations, 1);
    assert_eq!(snapshot.stages[1].latency_observations, 1);
    assert_eq!(snapshot.stages[1].rejected, 1);
    assert!(
        snapshot.stages[2..]
            .iter()
            .all(|stage| stage.latency_observations == 0)
    );
    assert_eq!(snapshot.canonical_rejections, 1);
    assert_eq!(snapshot.ready_runs, 0);
    assert_eq!(snapshot.tracked_run_dwell, 0);
}
