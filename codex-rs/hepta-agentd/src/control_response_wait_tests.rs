//! Real control ingress and owner pool with a deliberately delayed rejection.
//! No model or successful action is simulated by the delay.

use super::*;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

struct DelayedRejection {
    calls: AtomicUsize,
    completed: AtomicBool,
    completion: tokio::sync::Notify,
}

impl crate::AgentdIntelligenceInvocationProviderV1 for DelayedRejection {
    fn build(
        &self,
        _identity: &crate::AgentdIdentity,
        _record: &codex_hepta_learning_ledger::RunStartRecordV1,
    ) -> Result<crate::AgentdIntelligenceInvocationV1, crate::AgentdError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        std::thread::sleep(Duration::from_millis(2400));
        self.completed.store(true, Ordering::SeqCst);
        self.completion.notify_one();
        Err(crate::AgentdError::Invalid(
            "delayed original owner rejection".into(),
        ))
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn host_wait_extends_only_transport_and_keeps_authentication_and_unknown_request() {
    for (wait, expected) in [
        (Duration::from_secs(2), "outcome unknown"),
        (Duration::from_secs(4), "delayed original owner rejection"),
    ] {
        let fixture = Fixture::with_profile(ServingProfile::Development).await;
        let identity = fixture.state.identity();
        let owner = Arc::new(
            AgentdObjectiveInputOwnerV1::new(
                identity.agent_id.clone(),
                identity.spawn_generation,
                ObjectiveInputCapacityV1 {
                    maximum_records: 2,
                    maximum_objective_bytes: 1_048_576,
                },
            )
            .unwrap(),
        );
        let delayed = Arc::new(DelayedRejection {
            calls: AtomicUsize::new(0),
            completed: AtomicBool::new(false),
            completion: tokio::sync::Notify::new(),
        });
        let runner = crate::AgentdIntelligenceProductRunnerV1::new(
            identity.home_root.join("unused-policy.json"),
            crate::IntelligenceAuthorityVerifierV1 {
                signer_id: "issuer:test".into(),
                verifying_key: fixture.key.verifying_key().to_bytes(),
            },
        )
        .unwrap();
        assert!(
            fixture
                .state
                .intelligence_product
                .set(Arc::new(runner))
                .is_ok()
        );
        assert!(
            fixture
                .state
                .intelligence_invocation
                .set(delayed.clone())
                .is_ok()
        );
        let (client, cancel, server) =
            attach_with_wait(&fixture, owner.clone(), profile_json(), wait).await;
        let client = client
            .with_response_timeout(Duration::from_secs(5))
            .unwrap();
        let mut forged = request(&fixture, 1, &["read"]);
        forged.signature_hex = "00".repeat(64);
        assert!(client.objective_start(forged).await.is_err());
        assert_eq!(delayed.calls.load(Ordering::SeqCst), 0);
        let signed = request(&fixture, 2, &["read"]);
        let run = id(&signed.body.run_id);
        let error = client
            .objective_start(signed)
            .await
            .unwrap_err()
            .to_string();
        assert!(error.contains(expected), "{error}");
        assert!(owner.get(&run).unwrap().is_some());
        // The original worker outlives a transport timeout, retaining its
        // existing owner permit. Wait for that same work; never redispatch it.
        tokio::time::timeout(Duration::from_secs(5), delayed.completion.notified())
            .await
            .expect("the original owner worker must complete without redispatch");
        assert_eq!(delayed.calls.load(Ordering::SeqCst), 1);
        assert!(delayed.completed.load(Ordering::SeqCst));
        cancel.cancel();
        server.await.unwrap().unwrap();
    }
}
