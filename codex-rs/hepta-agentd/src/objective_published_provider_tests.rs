//! Real signed ObjectiveStart publication reaches the qualified typed provider.
//! The provider deliberately stops before admission; observation is not authority.

use std::sync::Mutex;

use codex_hepta_learning_ledger::RunStartAppendDisposition;
use codex_hepta_learning_ledger::RunStartAppendReceipt;
use codex_hepta_learning_ledger::RunStartRecordV1;
use pretty_assertions::assert_eq;

use super::*;
use crate::AgentdContextualQualifiedInvocationV1;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationContextV1;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdPublishedRunStartV1;

type PublicationCall = (AgentdIdentity, RunStartRecordV1, RunStartAppendReceipt);

struct PublicationObserver {
    calls: Mutex<Vec<PublicationCall>>,
}

impl AgentdIntelligenceInvocationProviderV1 for PublicationObserver {
    fn build(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        panic!("authenticated publication must not enter legacy build");
    }

    fn build_product_qualified_in_context(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
        _context: &AgentdIntelligenceInvocationContextV1,
    ) -> Result<AgentdContextualQualifiedInvocationV1, AgentdError> {
        panic!("authenticated publication must not lose its typed receipt");
    }

    fn build_published_product_qualified_in_context(
        &self,
        published: &AgentdPublishedRunStartV1<'_>,
        context: &AgentdIntelligenceInvocationContextV1,
    ) -> Result<AgentdContextualQualifiedInvocationV1, AgentdError> {
        context.require_record(published.record())?;
        self.calls.lock().unwrap().push((
            published.identity().clone(),
            published.record().clone(),
            published.publication().clone(),
        ));
        Err(AgentdError::Invalid(
            "observed authenticated publication".into(),
        ))
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn authenticated_objective_start_preserves_original_receipt_after_later_publication() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let identity = fixture.state.identity().clone();
    let owner = Arc::new(
        AgentdObjectiveInputOwnerV1::new(
            identity.agent_id.clone(),
            identity.spawn_generation,
            ObjectiveInputCapacityV1 {
                maximum_records: 4,
                maximum_objective_bytes: 1_048_576,
            },
        )
        .unwrap(),
    );
    let (runner, _qualified_fixture) = crate::intelligence_product::objective_start_fixture(
        &identity.home_root,
        Generation::new(fixture.state.current_generation().unwrap()).unwrap(),
    );
    assert!(
        fixture
            .state
            .intelligence_product
            .set(Arc::new(runner))
            .is_ok()
    );
    let provider = Arc::new(PublicationObserver {
        calls: Mutex::new(Vec::new()),
    });
    assert!(
        fixture
            .state
            .intelligence_invocation
            .set(provider.clone())
            .is_ok()
    );
    let (client, cancellation, task) = attach(&fixture, Arc::clone(&owner)).await;
    let first = request(&fixture, /*sequence*/ 1, &["read"]);
    let second = request(&fixture, /*sequence*/ 2, &["read"]);
    for request in [first.clone(), second, first] {
        let result = client.objective_start(request).await;
        assert!(matches!(result, Err(error)
            if error.to_string().contains("observed authenticated publication")));
    }
    let original = owner.get(&id("run.capture.1")).unwrap().unwrap();
    let later = owner.get(&id("run.capture.2")).unwrap().unwrap();
    let calls = provider.calls.lock().unwrap().clone();
    assert_eq!(calls.len(), 3);
    for (call, source) in [(&calls[0], &original), (&calls[1], &later)] {
        assert_eq!(&call.0, &identity);
        assert_eq!(&call.1, source.record());
        assert_eq!(
            call.2,
            RunStartAppendReceipt {
                disposition: RunStartAppendDisposition::Appended,
                sequence: source.publication_sequence(),
                record_digest: source.record_digest(),
                chain_digest: source.chain_digest(),
            }
        );
    }
    let mut replay = calls[0].clone();
    replay.2.disposition = RunStartAppendDisposition::IdempotentReplay;
    assert_eq!(calls[2], replay);
    assert_ne!(calls[2].2.chain_digest, calls[1].2.chain_digest);
    assert_eq!(fixture.state.active_run_count().unwrap(), 0);

    fixture.trust(/*revoked*/ true);
    assert!(
        client
            .objective_start(request(&fixture, /*sequence*/ 3, &["read"]))
            .await
            .is_err()
    );
    assert_eq!(provider.calls.lock().unwrap().len(), 3);
    assert!(owner.get(&id("run.capture.3")).unwrap().is_none());
    cancellation.cancel();
    task.await.unwrap().unwrap();
}
