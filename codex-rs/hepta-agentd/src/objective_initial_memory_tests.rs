//! The actual signed provider reads its original SQLite/KG owner before any
//! run or Context exists. Only the downstream provider result is faulted.

use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveEngramMutationV1;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::KgEntityFactDraft;
use codex_hepta_memory::KgFactSetDraft;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SourceDraft;
use codex_hepta_types::AuthorityPosture;
use pretty_assertions::assert_eq;

use crate::AgentdInitialMemorySourceV1;
use crate::AgentdOwnedMemoryCandidatesV1;

use super::*;

struct MemoryReaderProvider {
    source: Arc<Mutex<Option<AgentdInitialMemorySourceV1>>>,
    result: Arc<Mutex<Option<AgentdOwnedMemoryCandidatesV1>>>,
}

impl AgentdIntelligenceInvocationProviderV1 for MemoryReaderProvider {
    fn build(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        panic!("the actual caller must provide its signed publication");
    }

    fn build_from_published_objective(
        &self,
        _identity: &AgentdIdentity,
        objective: &AgentdPublishedObjectiveInputV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        let source = objective.initial_memory_source()?;
        // This method runs in the existing bounded blocking provider worker.
        // Re-enter its original runtime to await the actual SQLite/KG reader.
        let found = tokio::runtime::Handle::current()
            .block_on(source.read_candidates("lemon", /*limit*/ 4))?;
        *self.source.lock().expect("source observation") = Some(source);
        *self.result.lock().expect("candidate observation") = Some(found);
        Err(AgentdError::Invalid(
            "read-only initial Memory probe completed".to_string(),
        ))
    }
}

async fn seed_memory(test: &InputFixture) {
    seed_memory_value(test, "initial-context-lemon", "lemon orchard evidence").await;
}

async fn seed_memory_value(test: &InputFixture, key: &str, content: &str) {
    let access = CognitiveAccess::agent_private(test._fixture.state.identity().agent_id.clone());
    let now = i64::try_from(now_ms().expect("clock") / 1_000).expect("seconds");
    let cut = test
        ._fixture
        .cognitive
        .lane_c_snapshot(&access, &CognitiveScope::AgentPrivate, now)
        .await
        .expect("actual Memory cut");
    test._fixture
        .cognitive
        .publish_engram_source(
            &access,
            &cut,
            CognitiveEngramMutationV1::Remember {
                source: &SourceDraft {
                    scope: CognitiveScope::AgentPrivate,
                    kind: LedgerSourceKind::ExplicitMemoryDirective,
                    event_key: key.to_string(),
                    content: content.as_bytes().to_vec(),
                    observed_at_unix_seconds: now,
                },
                draft: &MemoryDraft {
                    stable_key: key.to_string(),
                    revision: MemoryRevisionDraft {
                        scope: CognitiveScope::AgentPrivate,
                        content: content.to_string(),
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: 0,
                        valid_to_unix_seconds: None,
                        citations: Vec::new(),
                    },
                },
                facts: &KgFactSetDraft {
                    entities: vec![KgEntityFactDraft {
                        key: "lemon".to_string(),
                        entity_type: "concept".to_string(),
                        label: "lemon".to_string(),
                    }],
                    relations: Vec::new(),
                },
            },
            now,
        )
        .await
        .expect("original single Memory publisher");
}

async fn cut_digest(test: &InputFixture) -> Digest32 {
    let access = CognitiveAccess::agent_private(test._fixture.state.identity().agent_id.clone());
    let now = i64::try_from(now_ms().expect("clock") / 1_000).expect("seconds");
    test._fixture
        .cognitive
        .lane_c_snapshot(&access, &CognitiveScope::AgentPrivate, now)
        .await
        .expect("actual Memory cut")
        .cut_digest()
}

async fn start_probe() -> (
    InputFixture,
    AgentdInitialMemorySourceV1,
    AgentdOwnedMemoryCandidatesV1,
) {
    let source = Arc::new(Mutex::new(None));
    let result = Arc::new(Mutex::new(None));
    let source_slot = Arc::clone(&source);
    let result_slot = Arc::clone(&result);
    let test = InputFixture::start(move |_other_owners| {
        Arc::new(MemoryReaderProvider {
            source: source_slot,
            result: result_slot,
        })
    })
    .await;
    seed_memory(&test).await;
    let before = cut_digest(&test).await;
    let error = test
        .client
        .objective_start(test.request.clone())
        .await
        .expect_err("probe performs no downstream composition")
        .to_string();
    assert!(
        error.contains("read-only initial Memory probe completed"),
        "{error}"
    );
    assert_eq!(cut_digest(&test).await, before);
    let source = source
        .lock()
        .expect("source observation")
        .take()
        .expect("actual weak source");
    let found = result
        .lock()
        .expect("candidate observation")
        .take()
        .expect("actual owner read");
    (test, source, found)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_objective_reads_owned_memory_before_context_and_keeps_original_bounds() {
    let (test, source, found) = start_probe().await;
    let publication = test
        .owner
        .get(&id(&test.request.body.run_id))
        .expect("actual observation owner")
        .expect("actual signed publication");
    let observation = found.observation();
    assert_eq!(
        observation.input.publication_digest,
        publication.record_digest().to_string()
    );
    assert_eq!(
        observation.input.publication_sequence,
        publication.publication_sequence()
    );
    assert_eq!(
        observation.input.publication_chain_digest,
        publication.chain_digest().to_string()
    );
    assert_eq!(
        observation.input.observation_digest,
        publication.observation_digest().to_string()
    );
    assert_eq!(
        observation.input.objective_digest,
        publication.record().snapshot.objective_digest.to_string()
    );
    assert_eq!(
        observation.input.deadline_unix_ms,
        publication
            .record()
            .admission
            .deadline_unix_micros
            .div_ceil(1_000)
    );
    assert_eq!(found.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(observation.candidates.len(), 1);
    assert_eq!(observation.candidates[0].content, "lemon orchard evidence");
    let direct = test
        .client
        .cognitive_candidates_for_objective_v1(
            "capture.1".to_string(),
            /*revision*/ 1,
            Some(publication.record_digest().to_string()),
            "lemon".to_string(),
            /*limit*/ 4,
        )
        .await
        .expect("unchanged wire candidate route");
    assert_eq!(&observation.candidates, &direct.candidates);
    assert_eq!(
        observation.candidate_receipt_digest,
        observation
            .recompute_candidate_receipt()
            .expect("exact payload receipt")
    );
    assert_eq!(
        observation.memory_cut_digest,
        cut_digest(&test).await.to_string()
    );
    assert!(source.read_candidates("", /*limit*/ 4).await.is_err());
    assert!(
        source
            .read_candidates(&"x".repeat(2049), /*limit*/ 4)
            .await
            .is_err()
    );
    assert!(
        source
            .read_candidates("lemon", /*over_limit*/ 5)
            .await
            .is_err()
    );
    let refreshed = found.refresh().await.expect("same publication fresh read");
    assert_eq!(&observation.candidates, &refreshed.observation().candidates);
    assert_eq!(observation.input, refreshed.observation().input);
    assert!(
        test.client
            .run_status(test.request.body.run_id.clone())
            .await
            .expect("real run owner")
            .is_none()
    );
    assert!(
        test._fixture
            .state
            .cognitive_retrieval_context
            .get()
            .is_none()
    );
    assert!(
        test._fixture
            .state
            .cognitive_retrieval_learning
            .get()
            .is_none()
    );
    test.owner
        .take(&id(&test.request.body.run_id))
        .expect("withdraw actual publication");
    let error = source
        .read_candidates("lemon", /*limit*/ 4)
        .await
        .err()
        .expect("withdrawn owner rejects")
        .to_string();
    assert!(error.contains("not held by this owner"), "{error}");
    test.stop().await;
    let error = source
        .read_candidates("lemon", /*limit*/ 4)
        .await
        .err()
        .expect("weak owner retired")
        .to_string();
    assert!(error.contains("original Agentd owner retired"), "{error}");
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_memory_source_rechecks_actual_publication_across_sqlite_await() {
    let (test, source, _found) = start_probe().await;
    let owner = Arc::clone(&test.owner);
    let run_id = id(&test.request.body.run_id);
    *test
        ._fixture
        .state
        .objective_candidates_after_observation
        .lock()
        .expect("actual boundary hook") = Some(Box::new(move || {
        owner
            .take(&run_id)
            .expect("withdraw across original SQLite boundary");
    }));
    let error = source
        .read_candidates("lemon", /*limit*/ 4)
        .await
        .err()
        .expect("actual callback revalidates")
        .to_string();
    assert!(error.contains("withdrawn or changed"), "{error}");
    assert!(
        test.client
            .run_status(test.request.body.run_id.clone())
            .await
            .expect("real run owner")
            .is_none()
    );
    test.stop().await;
}

#[path = "objective_memory_context_tests.rs"]
mod context_payload;

#[path = "objective_memory_rank_prediction_tests.rs"]
mod rank_predictions;
