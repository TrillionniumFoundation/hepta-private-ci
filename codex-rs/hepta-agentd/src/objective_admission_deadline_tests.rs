//! Actual signed publication, seven owners and independent evaluation feed the
//! production final admission method. All clocks are real; the lock controls order.

use super::*;
use std::time::Duration;

use crate::AgentdIntelligenceProductOutcomeV1;
use crate::AgentdIntuitionServiceErrorV1;
use crate::intelligence_product::AgentdInvocationStartV1;
use crate::intelligence_product::prepare_published_fixture;
use crate::state::canonical_admission_test_support;
use codex_hepta_intuition::ProductionDispositionV1;
use codex_hepta_learning_ledger::AppendDisposition;

#[path = "objective_admission_policy_test_support.rs"]
mod policy;

#[derive(Default)]
struct PublishedClockObserver {
    inner: ObservingProvider,
    started: Mutex<Option<AgentdInvocationStartV1>>,
}

impl AgentdIntelligenceInvocationProviderV1 for PublishedClockObserver {
    fn build_published(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        objective: &AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        *self.started.lock().unwrap() = Some(objective.started());
        self.inner.build_published(identity, record, objective)
    }
}

#[tokio::test(flavor = "current_thread")]
#[allow(clippy::await_holding_lock, reason = "the real run mutex controls whether the original deadline expires before admission")]
async fn real_prepared_admission_keeps_policy_receipt_and_rejects_expiry_after_writer_wait() {
    for expire_while_locked in [false, true] {
        let fixture = Fixture::with_profile(ServingProfile::Development).await;
        let owner = input_owner(&fixture);
        let observer = Arc::new(PublishedClockObserver::default());
        attach_runner(&fixture);
        assert!(fixture.state.intelligence_invocation.set(observer.clone()).is_ok());
        let (client, cancellation, server) = attach(&fixture, Arc::clone(&owner)).await;
        let mut submission = request(&fixture, 1, &["read"]);
        submission.body.authority_epoch = 11;
        let mut source: serde_json::Value =
            serde_json::from_str(&submission.body.source_envelope_json).unwrap();
        source["structuredIntent"]["softDimensions"] = serde_json::json!([{
            "dimensionId": "quality", "unit": "ratio", "direction": "maximize",
            "minimumWeightQ32": 0, "maximumWeightQ32": 4294967296_i64
        }]);
        let parsed = decode_source_envelope_json_v1(&serde_json::to_vec(&source).unwrap()).unwrap();
        source["intentDigest"] =
            serde_json::json!(canonical_objective_intent_digest_v1(&parsed).unwrap().to_string());
        submission.body.source_envelope_json = serde_json::to_string(&source).unwrap();
        sign_request(&fixture, &mut submission);
        let error = client.objective_start(submission.clone()).await.unwrap_err();
        assert!(error.to_string().contains(NOT_READY), "{error}");
        let captured = observer.inner.captures.lock().unwrap()[0].clone();
        let started = observer.started.lock().unwrap().take().unwrap();
        let durable = owner.get(&id(&submission.body.run_id)).unwrap().unwrap();
        assert_eq!(captured.record, *durable.record());
        assert_eq!(captured.published.publication.record_digest, durable.record_digest());
        assert_eq!(captured.published.publication.chain_digest, durable.chain_digest());
        assert!(client.run_status(submission.body.run_id.clone()).await.unwrap().is_none());
        cancellation.cancel();
        server.await.unwrap().unwrap();

        // This boundary fixture uses the actual captured origin and exact
        // published inputs with the existing real seven-owner/evaluator fixture.
        // The earlier observational provider itself never reported readiness.
        let prepared = prepare_published_fixture(
            fixture.state.identity(), &captured.record,
            (&captured.envelope, &captured.profile, &captured.context),
            &fixture.state.identity().home_root, started,
        ).await;
        let AgentdIntelligenceProductOutcomeV1::Ready(actual_ready) = &prepared.outcome else {
            panic!("actual owner preparation did not return Ready");
        };
        actual_ready.require_live_budget().unwrap();
        let original_deadline = actual_ready.preparation_deadline_for_test();
        let retained_prepared = actual_ready.clone();
        let slots = Arc::clone(&prepared.slots);
        assert_eq!(slots.available_permits(), 3);
        let (product, learning) = policy::product_for_prepared(
            &fixture.state, &captured.record, &prepared.intuition_request,
            prepared.run_snapshot_digest,
            &fixture.state.identity().home_root.join("lock-test-learning"),
        );
        let waiting = canonical_admission_test_support::install_observer(&fixture.state);
        let held_runs = expire_while_locked
            .then(|| canonical_admission_test_support::lock_runs(&fixture.state));
        let state = Arc::clone(&fixture.state);
        let record = captured.record.clone();
        let admission = tokio::task::spawn_blocking(move || {
            canonical_admission_test_support::admit(&state, &record, prepared, product)
        });
        let observed = tokio::time::timeout(Duration::from_secs(5), waiting)
            .await.unwrap().unwrap();
        assert_eq!(observed.blocked, expire_while_locked);
        assert_eq!(observed.deadline, original_deadline);
        assert!(tokio::time::Instant::now() < original_deadline);
        let expected = observed.receipt.expect("actual policy commit precedes the run mutex");
        assert!(matches!(expected.decision.decision.disposition, ProductionDispositionV1::Selected(_)));
        let append = expected.learning.as_ref().unwrap();
        assert_eq!(append.disposition, AppendDisposition::Appended);
        let before = learning.with_writer(|writer| writer.snapshot()).unwrap().unwrap();
        assert_eq!(before.records().len(), 1);
        assert_eq!(before.records()[0].event_digest, append.event_digest);
        if expire_while_locked {
            assert!(!admission.is_finished());
            assert_eq!(slots.available_permits(), 3);
            // The fixture's total is three seconds from the original real
            // ObjectiveStart origin, not three seconds from this wait.
            tokio::time::sleep_until(original_deadline + Duration::from_millis(1)).await;
            assert!(!admission.is_finished());
        }
        drop(held_runs);
        let result = tokio::time::timeout(Duration::from_secs(3), admission)
            .await.unwrap().unwrap();
        if expire_while_locked {
            let error = match result {
                Err(error) => error,
                Ok(_) => panic!("expired Ready must not start or attach a run"),
            };
            let AgentdError::IntuitionPolicy(service) = error else {
                panic!("the acknowledged policy receipt was lost");
            };
            assert_eq!(service.acknowledged_policy_receipt(), Some(&expected));
            let AgentdIntuitionServiceErrorV1::AdmissionFailedAfterPolicy { receipt, source } = *service else {
                panic!("post-policy failure classification was lost");
            };
            assert_eq!(receipt, expected);
            assert!(matches!(*source, AgentdError::Protocol(ref message)
                if message == "canonical intelligence preparation failed: TimedOut"));
            assert!(canonical_admission_test_support::lock_runs(&fixture.state)
                .run(&submission.body.run_id).is_none());
            assert_eq!(fixture.state.active_run_count().unwrap(), 0);
        } else {
            let admitted = result.unwrap().unwrap();
            assert_eq!(admitted.disposition(), "canonical_ready");
            assert_eq!(admitted.policy_receipt(), Some(&expected));
            let runs = canonical_admission_test_support::lock_runs(&fixture.state);
            let run = runs.run(&submission.body.run_id).unwrap();
            assert_eq!(run.phase, crate::RunPhase::ContextAttached);
            assert_eq!(run.deadline_ms, retained_prepared.run_snapshot().deadline_ms);
            assert!(run.deadline_ms <= captured.record.admission.deadline_unix_micros / 1_000);
        }
        // Prepared clones are still alive but own no worker slot.
        assert_eq!(slots.available_permits(), 4);
        let after = learning.with_writer(|writer| writer.snapshot()).unwrap().unwrap();
        assert_eq!(after.records(), before.records());
        assert_eq!(owner.get(&id(&submission.body.run_id)).unwrap(), Some(durable));
    }
}
