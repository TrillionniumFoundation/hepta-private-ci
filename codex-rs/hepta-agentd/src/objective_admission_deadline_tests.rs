//! Actual publication and owner preparation feed the production admission method.

use super::*;
use crate::AgentdIntelligenceProductOutcomeV1;
use crate::AgentdIntuitionServiceErrorV1;
use crate::intelligence_product::prepare_published_fixture;
use crate::state::canonical_admission_test_support;
use codex_hepta_intuition::ProductionDispositionV1;
use codex_hepta_learning_ledger::AppendDisposition;
use std::time::Duration;

#[path = "objective_admission_policy_test_support.rs"]
mod policy;

#[tokio::test(flavor = "current_thread")]
#[allow(
    clippy::await_holding_lock,
    reason = "hold the actual run mutex across the observed deadline; its guard releases on every unwind"
)]
async fn real_ready_admission_waiting_for_runs_lock_rejects_expiry_and_retains_policy_receipt() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let owner = input_owner(&fixture);
    let observer = Arc::new(ObservingProvider::default());
    attach_runner(&fixture);
    assert!(
        fixture
            .state
            .intelligence_invocation
            .set(observer.clone())
            .is_ok()
    );
    let (client, cancellation, server) = attach(&fixture, Arc::clone(&owner)).await;
    let mut submission = request(&fixture, /*sequence*/ 1, &["read"]);
    // The existing signed seven-owner/evaluator fixture uses authority epoch 11.
    // Bind that actual owner epoch into the signed Objective body before admission.
    submission.body.authority_epoch = 11;
    let mut source: serde_json::Value =
        serde_json::from_str(&submission.body.source_envelope_json).unwrap();
    source["structuredIntent"]["softDimensions"] = serde_json::json!([{
        "dimensionId": "quality", "unit": "ratio", "direction": "maximize",
        "minimumWeightQ32": 0, "maximumWeightQ32": 4294967296_i64
    }]);
    let parsed = decode_source_envelope_json_v1(&serde_json::to_vec(&source).unwrap()).unwrap();
    source["intentDigest"] = serde_json::json!(
        canonical_objective_intent_digest_v1(&parsed)
            .unwrap()
            .to_string()
    );
    submission.body.source_envelope_json = serde_json::to_string(&source).unwrap();
    sign_request(&fixture, &mut submission);
    let error = client
        .objective_start(submission.clone())
        .await
        .unwrap_err();
    assert!(error.to_string().contains(NOT_READY), "{error}");
    let captured = observer.captures.lock().unwrap()[0].clone();
    let durable = owner.get(&id(&submission.body.run_id)).unwrap().unwrap();
    assert_eq!(captured.record, *durable.record());
    assert_eq!(
        captured.published.publication.record_digest,
        durable.record_digest()
    );
    assert_eq!(
        captured.published.publication.chain_digest,
        durable.chain_digest()
    );
    assert!(
        client
            .run_status(submission.body.run_id.clone())
            .await
            .unwrap()
            .is_none()
    );
    cancellation.cancel();
    server.await.unwrap().unwrap();

    let prepared = prepare_published_fixture(
        fixture.state.identity(),
        &captured.record,
        (&captured.envelope, &captured.profile, &captured.context),
        &fixture.state.identity().home_root,
    )
    .await;
    let AgentdIntelligenceProductOutcomeV1::Ready(actual_ready) = &prepared.outcome else {
        panic!("actual seven-owner preparation must return Ready");
    };
    actual_ready
        .require_live_budget()
        .expect("initial Ready is live");
    let original_deadline = actual_ready.preparation_deadline_for_test();
    let (product, learning) = policy::product_for_prepared(
        &fixture.state,
        &captured.record,
        &prepared.intuition_request,
        prepared.run_snapshot_digest,
        &fixture
            .state
            .identity()
            .home_root
            .join("lock-test-learning"),
    );

    let waiting = canonical_admission_test_support::install_observer(&fixture.state);
    let held_runs = canonical_admission_test_support::lock_runs(&fixture.state);
    assert!(held_runs.run(&submission.body.run_id).is_none());
    let state = Arc::clone(&fixture.state);
    let record = captured.record.clone();
    let admission = tokio::task::spawn_blocking(move || {
        canonical_admission_test_support::admit(&state, &record, prepared, product)
    });
    let observed = tokio::time::timeout(Duration::from_secs(5), waiting)
        .await
        .expect("reach the production mutex acquisition")
        .expect("actual wait observation");
    assert!(
        observed.blocked,
        "the actual runs mutex must return WouldBlock"
    );
    assert_eq!(observed.deadline, original_deadline);
    assert!(
        tokio::time::Instant::now() < original_deadline,
        "cross the deadline while waiting, not during setup"
    );
    let expected = observed
        .receipt
        .expect("the actual signed policy has committed before waiting");
    assert!(matches!(
        expected.decision.decision.disposition,
        ProductionDispositionV1::Selected(_)
    ));
    let append = expected
        .learning
        .as_ref()
        .expect("durable selected Decision receipt");
    assert_eq!(append.disposition, AppendDisposition::Appended);
    let before = learning
        .with_writer(|writer| writer.snapshot())
        .unwrap()
        .unwrap();
    assert_eq!(before.records().len(), 1);
    assert_eq!(before.records()[0].event_digest, append.event_digest);
    assert!(!admission.is_finished());

    tokio::time::sleep_until(original_deadline + Duration::from_millis(1)).await;
    assert!(tokio::time::Instant::now() >= original_deadline);
    assert!(
        !admission.is_finished(),
        "held real mutex still prevents admission"
    );
    // This real guard also releases on every assertion failure above.
    drop(held_runs);
    let error = match tokio::time::timeout(Duration::from_secs(3), admission)
        .await
        .expect("released admission worker finishes")
        .expect("admission worker did not panic")
    {
        Err(error) => error,
        Ok(_) => panic!("late Ready must not start or attach a run"),
    };
    let AgentdError::IntuitionPolicy(service) = error else {
        panic!("late admission lost its committed policy receipt");
    };
    assert_eq!(service.acknowledged_policy_receipt(), Some(&expected));
    let AgentdIntuitionServiceErrorV1::AdmissionFailedAfterPolicy { receipt, source } = *service
    else {
        panic!("late admission lost its post-commit error classification");
    };
    assert_eq!(*receipt, expected);
    let AgentdError::Protocol(message) = *source else {
        panic!("the monotonic post-lock check must reject before any start");
    };
    assert_eq!(
        message,
        format!(
            "canonical intelligence preparation failed: {}",
            crate::AgentdIntelligenceProductError::TimedOut
        )
    );
    assert!(
        canonical_admission_test_support::lock_runs(&fixture.state)
            .run(&submission.body.run_id)
            .is_none()
    );
    assert_eq!(fixture.state.active_run_count().unwrap(), 0);
    let after = learning
        .with_writer(|writer| writer.snapshot())
        .unwrap()
        .unwrap();
    assert_eq!(after.records(), before.records());
    assert_eq!(
        owner.get(&id(&submission.body.run_id)).unwrap(),
        Some(durable)
    );
}

#[path = "objective_admission_cleanup_tests.rs"]
mod cleanup;
