//! Actual signed control -> durable ObjectiveStart -> seven-owner preparation
//! -> attached input -> subsequent run-bound Memory request. External model
//! CURRENT values below are test fixtures, not a production provider.

use std::collections::BTreeMap;
use std::sync::Mutex;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_cognitive_types::lane_c::LaneCGenerationVectorV1;
use codex_hepta_contracts::AgentId;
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
use codex_hepta_memory::RetrievalExecutionContextV1;
use codex_hepta_memory::SourceDraft;
use codex_hepta_memory::sqlite_owner_cue_profile_digest;
use codex_hepta_memory::sqlite_owner_retrieval_policy_v1;
use codex_hepta_memory_retrieval::EngramDynamicsPolicyV1;
use codex_hepta_types::Revision;
use pretty_assertions::assert_eq;

use crate::CurrentMemoryRequestSourceV1;
use crate::CurrentMemoryRetrievalContext;
use crate::MemoryRetrievalRequestV1;
use crate::OwnerEngramRetrievalContext;

use super::*;

struct ExternalFixture {
    owner: AgentId,
    context: RetrievalExecutionContextV1,
    observed: Arc<AgentdObjectiveInputOwnerV1>,
    seen: Mutex<BTreeMap<String, MemoryRetrievalRequestV1>>,
    legacy_calls: AtomicUsize,
    remove_during_provider: Mutex<Option<String>>,
}

impl CurrentMemoryRetrievalContext for ExternalFixture {
    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        if owner != &self.owner || body_generation != 1 {
            return Err("fixture owner mismatch".to_string());
        }
        self.legacy_calls.fetch_add(1, Ordering::SeqCst);
        Ok(self.context.clone())
    }

    fn current_for_request(
        &self,
        owner: &AgentId,
        body_generation: u64,
        request: &MemoryRetrievalRequestV1,
    ) -> Result<RetrievalExecutionContextV1, String> {
        if owner != &self.owner
            || request.owner() != owner
            || request.spawn_generation() != body_generation
        {
            return Err("fixture request owner mismatch".to_string());
        }
        self.seen
            .lock()
            .expect("seen lock")
            .insert(request.run_id().to_string(), request.clone());
        if let Some(run_id) = self
            .remove_during_provider
            .lock()
            .expect("fault lock")
            .take()
        {
            self.observed
                .take(&id(&run_id))
                .expect("real observation withdrawal");
        }
        let mut context = self.context.clone();
        // Test-only authenticated upstream. Production code compares these
        // fields; it never derives a model/encoder CURRENT from this fixture.
        context.objective_digest = request.objective_digest();
        context.approved_context_digest = request.approved_context_digest();
        request.require_context(&context)?;
        Ok(context)
    }
}

struct RunFixture {
    fixture: Fixture,
    _authority: Option<tempfile::TempDir>,
    owner: Arc<AgentdObjectiveInputOwnerV1>,
    external: Arc<ExternalFixture>,
    requests: Vec<AuthBusObjectiveIngress>,
    client: AgentdClient,
    cancellation: CancellationToken,
    server: tokio::task::JoinHandle<Result<(), crate::AgentdError>>,
}

async fn context_for(fixture: &Fixture) -> RetrievalExecutionContextV1 {
    let access = CognitiveAccess::agent_private(fixture.state.identity().agent_id.clone());
    let now = i64::try_from(now_ms().expect("clock") / 1000).expect("seconds");
    let cut = fixture
        .cognitive
        .lane_c_snapshot(&access, &CognitiveScope::AgentPrivate, now)
        .await
        .expect("real owner cut");
    let source = SourceDraft {
        scope: CognitiveScope::AgentPrivate,
        kind: LedgerSourceKind::ExplicitMemoryDirective,
        event_key: "run input lemon".to_string(),
        content: b"lemon orchard evidence".to_vec(),
        observed_at_unix_seconds: now,
    };
    let publication = fixture
        .cognitive
        .publish_engram_source(
            &access,
            &cut,
            CognitiveEngramMutationV1::Remember {
                source: &source,
                draft: &MemoryDraft {
                    stable_key: "lemon".to_string(),
                    revision: MemoryRevisionDraft {
                        scope: CognitiveScope::AgentPrivate,
                        content: "lemon orchard evidence".to_string(),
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
        .expect("real owner publication");
    let cut = publication.source.cut();
    let policy = sqlite_owner_retrieval_policy_v1().expect("product policy");
    let external = digest("explicit test upstream model owner");
    let vector = LaneCGenerationVectorV1 {
        scope_id: cut.scope_id().clone(),
        purpose_id: id("test:run-bound-memory"),
        memory_ledger_frontier: cut.frontiers().memory,
        knowledge_fact_frontier: cut.frontiers().knowledge_facts,
        tombstone_frontier: cut.frontiers().tombstone,
        source_ledger_frontier: cut.frontiers().source,
        knowledge_graph_generation: cut.frontiers().knowledge_graph,
        compact_checkpoint_generation: Generation::new(1).expect("test Compact"),
        prompt_registry_revision: Revision::new(1).expect("test Prompt"),
        retrieval_profile_digest: policy.digest(),
        encoder_preprocessor_digest: external,
        authority_epoch: 11,
        model_digest: external,
        tokenizer_digest: external,
        template_digest: external,
        tool_schema_digest: external,
    };
    let acquired = u64::try_from(now).expect("time") * 1000;
    let graph = publication
        .source
        .bind_context(vector.clone(), acquired, acquired + 5_000)
        .expect("same-owner graph");
    let context = RetrievalExecutionContextV1 {
        generation_vector: vector,
        objective_digest: external,
        approved_context_digest: external,
        cue_profile_digest: sqlite_owner_cue_profile_digest(),
        retrieval_policy: policy,
        engram_snapshot: graph,
        dynamics_policy: EngramDynamicsPolicyV1::product_default().expect("product dynamics"),
    };
    context.validate().expect("full fixture context");
    context
}

impl RunFixture {
    async fn new(canonical: bool) -> Self {
        let fixture = Fixture::with_profile(ServingProfile::Development).await;
        let owner = Arc::new(
            AgentdObjectiveInputOwnerV1::new(
                fixture.state.identity().agent_id.clone(),
                1,
                ObjectiveInputCapacityV1 {
                    maximum_records: 4,
                    maximum_objective_bytes: 1_048_576,
                },
            )
            .expect("existing observation owner"),
        );
        let mut requests = vec![
            request(&fixture, 1, &["read"]),
            request(&fixture, 2, &["read"]),
        ];
        let same_objective = requests[0].body.source_envelope_json.clone();
        for value in &mut requests {
            // Same objective, distinct real run and compiled context identities.
            value.body.source_envelope_json = same_objective.clone();
            value.body.authority_epoch = 11;
            sign_request(&fixture, value);
        }
        let authority = if canonical {
            let (authority, runner, invocation) =
                crate::intelligence_product::memory_request_invocation_fixture(
                    fixture.state.identity(),
                    &profile_json(),
                    &requests,
                );
            assert!(fixture.state.intelligence_product.set(runner).is_ok());
            assert!(
                fixture
                    .state
                    .intelligence_invocation
                    .set(invocation)
                    .is_ok()
            );
            Some(authority)
        } else {
            None
        };
        let external = Arc::new(ExternalFixture {
            owner: fixture.state.identity().agent_id.clone(),
            context: context_for(&fixture).await,
            observed: Arc::clone(&owner),
            seen: Mutex::new(BTreeMap::new()),
            legacy_calls: AtomicUsize::new(0),
            remove_during_provider: Mutex::new(None),
        });
        assert!(
            fixture
                .state
                .cognitive_retrieval_context
                .set(Arc::new(OwnerEngramRetrievalContext::new(external.clone()),))
                .is_ok()
        );
        let (client, cancellation, server) = attach(&fixture, Arc::clone(&owner)).await;
        Self {
            fixture,
            _authority: authority,
            owner,
            external,
            requests,
            client,
            cancellation,
            server,
        }
    }

    async fn admit(&self, index: usize) -> crate::AgentRunReceipt {
        let outcome = self
            .client
            .objective_start(self.requests[index].clone())
            .await
            .expect("signed ObjectiveStart");
        assert!(matches!(outcome, ObjectiveStartOutcome::Admitted { .. }));
        self.client
            .run_status(self.requests[index].body.run_id.clone())
            .await
            .expect("run status")
            .expect("actual run")
    }

    async fn stop(self) {
        self.cancellation.cancel();
        self.server
            .await
            .expect("server task")
            .expect("server completion");
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn approved_memory_runs_are_isolated_through_client_and_exact_ack() {
    let test = RunFixture::new(true).await;
    // This route does not provide the independent approved input required by
    // the very first Objective-to-Memory retrieval.
    assert!(
        test.client
            .cognitive_context_for_run_v1("run.capture.1".to_string(), 1, "lemon".to_string(), 4)
            .await
            .is_err()
    );
    let first = test.admit(0).await;
    let second = test.admit(1).await;
    let (a, b) = tokio::join!(
        test.client.cognitive_context_for_run_v1(
            first.run_id.clone(),
            first.revision,
            "lemon".to_string(),
            4
        ),
        test.client.cognitive_context_for_run_v1(
            second.run_id.clone(),
            second.revision,
            "lemon".to_string(),
            4
        ),
    );
    let a = a.expect("first actual Memory response");
    let b = b.expect("second actual Memory response");
    assert!(!a.items.is_empty());
    assert!(!b.items.is_empty());
    let expected_a = test
        .fixture
        .state
        .read_approved_memory_request(&first.run_id, first.revision)
        .expect("first owners");
    let expected_b = test
        .fixture
        .state
        .read_approved_memory_request(&second.run_id, second.revision)
        .expect("second owners");
    assert_eq!(
        *test.external.seen.lock().expect("seen"),
        BTreeMap::from([
            (first.run_id.clone(), expected_a.clone()),
            (second.run_id.clone(), expected_b.clone()),
        ])
    );
    assert_eq!(expected_a.objective_digest(), expected_b.objective_digest());
    assert_ne!(
        expected_a.approved_context_digest(),
        expected_b.approved_context_digest()
    );
    assert_ne!(
        expected_a.binding_digest().expect("binding"),
        expected_b.binding_digest().expect("binding")
    );
    assert!(
        test.client
            .acknowledge_cognitive_context_for_run_v1(second.run_id.clone(), second.revision, &a)
            .await
            .is_err()
    );
    assert!(
        test.client
            .acknowledge_cognitive_context_v1(&a)
            .await
            .is_err()
    );
    let ack = test
        .client
        .acknowledge_cognitive_context_for_run_v1(first.run_id, first.revision, &a)
        .await
        .expect("exact run ACK");
    assert_eq!(ack.revalidation.read_digest, a.read_digest);
    assert_eq!(
        ack.revalidation.verified_item_count,
        u16::try_from(a.items.len()).expect("bounded items")
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn approved_memory_run_revision_and_owner_withdrawal_reject_final_use() {
    let test = RunFixture::new(true).await;
    let attached = test.admit(0).await;
    let response = test
        .client
        .cognitive_context_for_run_v1(
            attached.run_id.clone(),
            attached.revision,
            "lemon".to_string(),
            4,
        )
        .await
        .expect("initial read");
    let advanced = test
        .client
        .run_mark_dispatched(attached.run_id.clone(), attached.revision)
        .await
        .expect("real revision change");
    assert!(
        test.client
            .cognitive_context_for_run_v1(
                attached.run_id.clone(),
                attached.revision,
                "lemon".to_string(),
                4
            )
            .await
            .is_err()
    );
    assert!(
        test.client
            .acknowledge_cognitive_context_for_run_v1(
                attached.run_id.clone(),
                advanced.revision,
                &response
            )
            .await
            .is_err()
    );
    let current = test
        .client
        .cognitive_context_for_run_v1(
            attached.run_id.clone(),
            advanced.revision,
            "lemon".to_string(),
            4,
        )
        .await
        .expect("new request on the actual revision");
    test.owner
        .take(&id(&attached.run_id))
        .expect("actual observation withdrawal")
        .expect("was retained");
    assert!(
        test.client
            .acknowledge_cognitive_context_for_run_v1(
                attached.run_id.clone(),
                advanced.revision,
                &current
            )
            .await
            .is_err()
    );
    assert_eq!(
        test.client
            .run_status(attached.run_id)
            .await
            .expect("status"),
        Some(advanced)
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn approved_memory_input_cannot_be_minted_by_raw_context_attachment() {
    let test = RunFixture::new(false).await;
    let admitted = test.admit(0).await;
    let observed = test
        .owner
        .get(&id(&admitted.run_id))
        .expect("owner")
        .expect("signed observation");
    let record = observed.record();
    let attached = test
        .client
        .run_attach_context(
            admitted.revision,
            crate::AgentContextAttachment {
                run_id: admitted.run_id.clone(),
                request_digest: record.admission.admitted_source_digest.to_string(),
                objective_digest: record.snapshot.objective_digest.to_string(),
                body_digest: record.runtime_body_digest.to_string(),
                artifact_set_digest: record.snapshot.artifact_set_digest.to_string(),
                authority_epoch: record.snapshot.authority_epoch,
                generation: record.snapshot.generation,
                fence_digest: record.snapshot.fence_digest.to_string(),
                deadline_ms: admitted.deadline_ms,
                context_digest: digest("caller supplied input").to_string(),
                compilation_receipt_digest: digest("caller supplied receipt").to_string(),
            },
        )
        .await
        .expect("legacy raw attachment still works");
    assert!(
        test.fixture
            .state
            .read_approved_memory_request(&admitted.run_id, attached.revision)
            .is_err()
    );
    assert!(
        test.client
            .cognitive_context_for_run_v1(
                admitted.run_id.clone(),
                attached.revision,
                "lemon".to_string(),
                4
            )
            .await
            .is_err()
    );
    assert!(test.external.seen.lock().expect("seen").is_empty());
    let legacy = test
        .client
        .cognitive_context("lemon".to_string(), 4)
        .await
        .expect("original query route remains available");
    assert!(!legacy.items.is_empty());
    assert_eq!(
        test.client
            .run_status(admitted.run_id)
            .await
            .expect("status"),
        Some(attached)
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn approved_memory_input_keeps_query_precedence_and_rechecks_provider_boundary() {
    let test = RunFixture::new(true).await;
    let before = test
        .fixture
        .cognitive
        .recovery_anchor()
        .await
        .expect("store before");
    let old_error = test
        .client
        .cognitive_context("".to_string(), 0)
        .await
        .expect_err("original invalid query")
        .to_string();
    let new_error = test
        .client
        .cognitive_context_for_run_v1("missing".to_string(), 0, "".to_string(), 0)
        .await
        .expect_err("same query guard")
        .to_string();
    assert_eq!(new_error, old_error);
    assert!(test.external.seen.lock().expect("seen").is_empty());
    let run = test.admit(0).await;
    *test.external.remove_during_provider.lock().expect("fault") = Some(run.run_id.clone());
    assert!(
        test.client
            .cognitive_context_for_run_v1(run.run_id.clone(), run.revision, "lemon".to_string(), 4)
            .await
            .is_err()
    );
    assert_eq!(
        test.fixture
            .cognitive
            .recovery_anchor()
            .await
            .expect("store after"),
        before
    );
    assert_eq!(
        test.client
            .run_status(run.run_id.clone())
            .await
            .expect("status"),
        Some(run)
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn approved_memory_request_source_never_rebinds_to_a_replacement_owner() {
    let test = RunFixture::new(true).await;
    let run = test.admit(0).await;
    let original_identity = test.fixture.state.identity().agent_id.clone();
    let source = Arc::new(CurrentMemoryRequestSourceV1::new(
        &test.fixture.state,
        run.run_id,
        run.revision,
    ));
    let frozen = source.read().expect("actual original owner");
    test.stop().await;
    let replacement = RunFixture::new(false).await;
    assert_eq!(
        replacement.fixture.state.identity().agent_id,
        original_identity
    );
    assert_eq!(
        replacement.fixture.state.identity().spawn_generation,
        frozen.spawn_generation()
    );
    assert!(source.read().is_err());
    replacement.stop().await;
}

struct AtomicRequestLifecycleFixture {
    inner: Arc<ExternalFixture>,
    deadline: Mutex<Option<std::time::Instant>>,
    binding: codex_hepta_types::Digest32,
}

impl CurrentMemoryRetrievalContext for AtomicRequestLifecycleFixture {
    fn current(
        &self,
        _owner: &AgentId,
        _body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        Err("request acquisition must use its real request selector".to_string())
    }

    fn acquire_context_for_request(
        &self,
        owner: &AgentId,
        body_generation: u64,
        request: &MemoryRetrievalRequestV1,
    ) -> Result<
        (
            RetrievalExecutionContextV1,
            codex_hepta_types::Digest32,
            Option<u64>,
        ),
        String,
    > {
        let context = self
            .inner
            .current_for_request(owner, body_generation, request)?;
        Ok((context, self.binding, Some(u64::MAX)))
    }

    fn acquire_context_for_request_before(
        &self,
        owner: &AgentId,
        body_generation: u64,
        request: &MemoryRetrievalRequestV1,
        deadline: std::time::Instant,
    ) -> Result<
        (
            RetrievalExecutionContextV1,
            codex_hepta_types::Digest32,
            Option<u64>,
        ),
        String,
    > {
        crate::cognitive_retrieval_context::check_retrieval_deadline(deadline)?;
        *self.deadline.lock().expect("original deadline") = Some(deadline);
        let result = self.acquire_context_for_request(owner, body_generation, request)?;
        crate::cognitive_retrieval_context::check_retrieval_deadline(deadline)?;
        Ok(result)
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn real_run_binding_preserves_legacy_request_selection_without_claiming_a_signed_lease() {
    let test = RunFixture::new(true).await;
    let run = test.admit(0).await;
    let request = test
        .fixture
        .state
        .read_approved_memory_request(&run.run_id, run.revision)
        .expect("original approved Run");
    let source = Arc::new(CurrentMemoryRequestSourceV1::new(
        &test.fixture.state,
        run.run_id,
        run.revision,
    ));
    let bound = crate::cognitive_request_context::RequestBoundRetrievalContext::new(
        Some(test.external.clone()),
        source,
    );
    let wrapper = OwnerEngramRetrievalContext::new(Arc::new(bound));
    let legacy_calls = test.external.legacy_calls.load(Ordering::SeqCst);
    let (context, binding, lease) = wrapper
        .acquire_context_before(
            request.owner(),
            request.spawn_generation(),
            std::time::Instant::now() + std::time::Duration::from_secs(1),
        )
        .expect("request-specific original selector");
    request
        .require_context(&context)
        .expect("exact approved input");
    assert_eq!(binding, context.binding_digest());
    assert_eq!(lease, None);
    assert_eq!(
        test.external.legacy_calls.load(Ordering::SeqCst),
        legacy_calls
    );
    assert_eq!(
        test.external
            .seen
            .lock()
            .expect("selected request")
            .get(request.run_id()),
        Some(&request),
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn real_run_binding_keeps_atomic_lease_original_deadline_and_rejects_another_run() {
    let test = RunFixture::new(true).await;
    let first = test.admit(0).await;
    let second = test.admit(1).await;
    let request = test
        .fixture
        .state
        .read_approved_memory_request(&first.run_id, first.revision)
        .expect("first actual Run");
    let other = test
        .fixture
        .state
        .read_approved_memory_request(&second.run_id, second.revision)
        .expect("second actual Run");
    let source = Arc::new(CurrentMemoryRequestSourceV1::new(
        &test.fixture.state,
        first.run_id,
        first.revision,
    ));
    let atomic = Arc::new(AtomicRequestLifecycleFixture {
        inner: test.external.clone(),
        deadline: Mutex::new(None),
        binding: codex_hepta_types::Digest32::of_bytes(b"atomic-request-publication-lifecycle"),
    });
    let bound = crate::cognitive_request_context::RequestBoundRetrievalContext::new(
        Some(atomic.clone()),
        source,
    );
    let wrapper = OwnerEngramRetrievalContext::new(Arc::new(bound));
    let deadline = std::time::Instant::now() + std::time::Duration::from_secs(1);
    let (context, binding, lease) = wrapper
        .acquire_context_for_request_before(
            request.owner(),
            request.spawn_generation(),
            &request,
            deadline,
        )
        .expect("original atomic request acquisition");
    request
        .require_context(&context)
        .expect("exact approved input");
    assert_eq!(binding, atomic.binding);
    assert_eq!(lease, Some(u64::MAX));
    assert_eq!(
        *atomic.deadline.lock().expect("original deadline"),
        Some(deadline)
    );
    assert!(
        wrapper
            .acquire_context_for_request_before(
                other.owner(),
                other.spawn_generation(),
                &other,
                deadline,
            )
            .is_err()
    );
    assert_eq!(
        *atomic.deadline.lock().expect("original deadline"),
        Some(deadline)
    );
    test.stop().await;
}
