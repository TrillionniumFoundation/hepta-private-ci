//! Actual shared writer and SQLite bridge under both explicit identity domains.
use super::*;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicUsize;
use std::time::Duration;

use crate::cognitive_context::ContextPlanningHostV1;
use crate::cognitive_retrieval_learning::RetrievalCommitQueryV2;

enum ClockBoundary {
    Current,
    ExpireAfterAppend,
}

struct CurrentProvider {
    context: Arc<Context>,
    plans: Arc<ContextPlanningHostV1>,
    calls: AtomicUsize,
    advance_on_call: AtomicUsize,
}

impl CurrentMemoryRetrievalContext for CurrentProvider {
    fn current(
        &self,
        owner: &AgentId,
        generation: u64,
    ) -> Result<codex_hepta_memory::RetrievalExecutionContextV1, String> {
        let result = self.context.current(owner, generation)?;
        if self.calls.fetch_add(1, Ordering::SeqCst) == self.advance_on_call.load(Ordering::SeqCst)
        {
            self.plans
                .advance_manual_clock_for_test(Duration::from_secs(2));
        }
        Ok(result)
    }
}

struct Fixture {
    _root: tempfile::TempDir,
    _config: AgentdConfig,
    identity: crate::config::AgentdIdentity,
    memory: CognitiveStore,
    provider: Arc<dyn CurrentMemoryRetrievalContext>,
    context: Arc<Context>,
    plans: Arc<ContextPlanningHostV1>,
    sink: Arc<crate::CognitiveRetrievalLearningSink>,
    query: RetrievalCommitQueryV2,
}

impl Fixture {
    async fn new(boundary: ClockBoundary) -> Self {
        let Inputs {
            _root,
            config,
            path,
            pin,
            ..
        } = inputs().await;
        let identity = config.identity().clone();
        let memory = CognitiveStore::open(&identity.layout)
            .await
            .expect("original SQLite");
        let context = Context::seed(&memory, &identity).await;
        let plans = Arc::new(ContextPlanningHostV1::with_manual_clock_for_test());
        let provider = Arc::new(CurrentProvider {
            context: Arc::clone(&context),
            plans: Arc::clone(&plans),
            calls: AtomicUsize::new(0),
            advance_on_call: AtomicUsize::new(usize::MAX),
        });
        let current: Arc<dyn CurrentMemoryRetrievalContext> = provider.clone();
        let (bootstrap, _activation) = load(&path, pin, &identity).expect("same original writer");
        let config = config
            .with_cognitive_retrieval_context(Arc::clone(&current))
            .expect("real provider")
            .with_shared_terminal_process_bootstrap(bootstrap)
            .expect("original bootstrap")
            .with_shared_terminal_retrieval_learning()
            .expect("shared writer opt-in");
        if matches!(boundary, ClockBoundary::ExpireAfterAppend) {
            // Preserve actual configuration calls; the fourth runtime provider
            // query occurs after the original assignment append has returned.
            provider
                .advance_on_call
                .store(provider.calls.load(Ordering::SeqCst) + 3, Ordering::SeqCst);
        }
        let sink = config
            .cognitive_retrieval_learning()
            .expect("original sink");
        let query = RetrievalCommitQueryV2::for_request(
            identity.agent_id.clone(),
            identity.spawn_generation,
            codex_hepta_types::StableId::new("publication-bridge:original").expect("operation"),
            digest("native-ledger-binding"),
            "lemon",
            /*limit*/ 4,
        )
        .expect("original input identity");
        Self {
            _root,
            _config: config,
            identity,
            memory,
            provider: current,
            context,
            plans,
            sink,
            query,
        }
    }

    async fn read(&self) -> crate::cognitive_context::CognitiveContextLearningCompletionV2 {
        crate::cognitive_context::read_with_learning_receipt(
            &self.plans,
            &self.memory,
            self.query.clone(),
            /*rpc_request_id*/ 913,
            "lemon",
            /*limit*/ 4,
            /*ranker*/ None,
            &self.provider,
            &self.sink,
        )
        .await
    }
}

#[tokio::test]
async fn typed_assignment_binds_final_authenticated_response_without_issuing_publication_selector()
{
    let fixture = Fixture::new(ClockBoundary::Current).await;
    let (context, progress, failure) = fixture.read().await.into_parts();
    let context = context.expect("actual bounded response");
    assert!(failure.is_none() && progress.acknowledged());
    let intent = progress.intent().expect("original complete append input");
    assert_eq!(
        intent.assignment().published_context_digest,
        Some(Digest32::of_bytes(
            &serde_json::to_vec(&context).expect("actual response bytes")
        ))
    );
    assert!(
        intent
            .assignment()
            .record_id
            .as_str()
            .starts_with("retrieval.v2:")
    );
    let before = fixture.sink.durable_bytes_for_test();
    fixture
        .plans
        .advance_manual_clock_for_test(Duration::from_millis(500));
    let final_use = crate::cognitive_context::prepare_revalidation_with_retrieval_context(
        &fixture.plans,
        &fixture.memory,
        &fixture.identity.agent_id,
        &context.snapshot_digest,
        &context.read_digest,
        context.omitted_records,
        &context.items,
        context.plan.as_ref(),
        /*ranker*/ None,
        fixture.identity.spawn_generation,
        Some(&fixture.provider),
    )
    .await
    .expect("original exact-response currentness")
    .acknowledge_with_selector()
    .await
    .expect("original final-use path");
    assert_eq!(final_use.retrieval_assignment, None);
    assert_eq!(fixture.sink.durable_bytes_for_test(), before);
    assert_eq!(fixture.sink.snapshot_for_test().records().len(), 2);
    assert_eq!(
        fixture
            .sink
            .recover_exact_retrieval_commit(intent)
            .expect("original writer")
            .expect("historical row")
            .assignment,
        *intent.assignment(),
    );
}

#[tokio::test]
async fn typed_append_expiry_keeps_original_ack_without_restarting_lease_or_rereading() {
    let fixture = Fixture::new(ClockBoundary::ExpireAfterAppend).await;
    let (context, progress, failure) = fixture.read().await.into_parts();
    assert!(matches!(context, Err(CognitiveContextError::Store(
        codex_hepta_memory::CognitiveStoreError::Conflict(message)
    )) if message == "typed context plan expired after its append"));
    assert!(failure.is_none() && progress.acknowledged());
    let intent = progress.intent().expect("retained original input");
    let original = fixture
        .sink
        .recover_exact_retrieval_commit(intent)
        .expect("same current owner")
        .expect("actual historical append");
    let before = fixture.sink.durable_bytes_for_test();
    let calls = fixture.context.calls.load(Ordering::SeqCst);
    let (retry, recovered, _) = fixture.read().await.into_parts();
    assert!(retry.is_err() && recovered.acknowledged());
    assert_eq!(
        recovered.state(),
        &crate::cognitive_retrieval_learning::RetrievalCommitStateV2::Historical {
            original,
            prepared_assignment_matched: false,
        },
    );
    assert_eq!(fixture.context.calls.load(Ordering::SeqCst), calls);
    assert_eq!(fixture.sink.durable_bytes_for_test(), before);
}
