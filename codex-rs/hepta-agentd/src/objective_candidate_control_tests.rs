//! Real signed Objective/control/SQLite path before any Prepared context.

#[path = "objective_submission_control_tests.rs"]
mod submission;

#[path = "objective_memory_command_tests.rs"]
mod command;

#[path = "objective_candidate_delivery_tests.rs"]
mod delivery;

#[path = "objective_candidate_execution_tests.rs"]
mod execution;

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
use pretty_assertions::assert_eq;

use super::*;

/// Fault only the not-yet-configured downstream composition. No fabricated
/// ContextPlan or invocation can reach the candidate implementation.
struct NotPrepared;
impl crate::AgentdIntelligenceInvocationProviderV1 for NotPrepared {
    fn build(
        &self,
        _published: &crate::AgentdPublishedRunStartV1<'_>,
    ) -> Result<crate::AgentdIntelligenceInvocationV1, crate::AgentdError> {
        panic!("a candidate read must not invoke the future Context composition")
    }
}

struct CandidateFixture {
    fixture: Fixture,
    owner: Arc<AgentdObjectiveInputOwnerV1>,
    client: AgentdClient,
    cancellation: CancellationToken,
    server: tokio::task::JoinHandle<Result<(), crate::AgentdError>>,
    unprepared: bool,
}

impl CandidateFixture {
    async fn new(unprepared: bool) -> Self {
        let fixture = Fixture::with_profile(ServingProfile::Development).await;
        if unprepared {
            assert!(
                fixture
                    .state
                    .intelligence_invocation
                    .set(Arc::new(NotPrepared))
                    .is_ok()
            );
        }
        let owner = Arc::new(
            AgentdObjectiveInputOwnerV1::new(
                fixture.state.identity().agent_id.clone(),
                1,
                ObjectiveInputCapacityV1 {
                    maximum_records: 8,
                    maximum_objective_bytes: 1_048_576,
                },
            )
            .expect("existing observation owner"),
        );
        let (client, cancellation, server) = attach(&fixture, Arc::clone(&owner)).await;
        Self {
            fixture,
            owner,
            client,
            cancellation,
            server,
            unprepared,
        }
    }

    async fn publish(
        &self,
        request: AuthBusObjectiveIngress,
    ) -> crate::AgentdObservedObjectiveInputV1 {
        let run_id = request.body.run_id.clone();
        let result = self.client.objective_start(request).await;
        if self.unprepared {
            let error = result
                .expect_err("downstream composition is intentionally absent")
                .to_string();
            assert!(error.contains("canonical_composition_required"), "{error}");
            assert!(
                self.client
                    .run_status(run_id.clone())
                    .await
                    .expect("actual run owner")
                    .is_none()
            );
        } else {
            assert!(matches!(
                result.expect("ordinary signed start"),
                ObjectiveStartOutcome::Admitted { .. }
            ));
        }
        self.owner
            .get(&id(&run_id))
            .expect("actual owner read")
            .expect("actual durable signed publication")
    }

    async fn seed(&self, text: &str) {
        self.seed_with_key("forward-candidate-lemon", text).await;
    }

    async fn seed_with_key(&self, stable_key: &str, text: &str) {
        let access = CognitiveAccess::agent_private(self.fixture.state.identity().agent_id.clone());
        let now = i64::try_from(now_ms().expect("clock") / 1000).expect("seconds");
        let cut = self
            .fixture
            .cognitive
            .lane_c_snapshot(&access, &CognitiveScope::AgentPrivate, now)
            .await
            .expect("real owner cut");
        self.fixture
            .cognitive
            .publish_engram_source(
                &access,
                &cut,
                CognitiveEngramMutationV1::Remember {
                    source: &SourceDraft {
                        scope: CognitiveScope::AgentPrivate,
                        kind: LedgerSourceKind::ExplicitMemoryDirective,
                        event_key: stable_key.to_string(),
                        content: text.as_bytes().to_vec(),
                        observed_at_unix_seconds: now,
                    },
                    draft: &MemoryDraft {
                        stable_key: stable_key.to_string(),
                        revision: MemoryRevisionDraft {
                            scope: CognitiveScope::AgentPrivate,
                            content: text.to_string(),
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
            .expect("real Memory publication");
    }

    async fn cut_digest(&self) -> Digest32 {
        let access = CognitiveAccess::agent_private(self.fixture.state.identity().agent_id.clone());
        let now = i64::try_from(now_ms().expect("clock") / 1000).expect("seconds");
        self.fixture
            .cognitive
            .lane_c_snapshot(&access, &CognitiveScope::AgentPrivate, now)
            .await
            .expect("actual Memory frontier")
            .cut_digest()
    }

    async fn stop(self) {
        self.cancellation.cancel();
        self.server
            .await
            .expect("control task")
            .expect("control shutdown");
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_candidates_reach_real_owner_before_run_or_prepared_context() {
    let test = CandidateFixture::new(true).await;
    test.seed("lemon orchard evidence").await;
    let published = test.publish(request(&test.fixture, 1, &["read"])).await;
    let before = test.cut_digest().await;
    // The actual client has no Prepared/Run receipt or publication digest.
    let found = test
        .client
        .cognitive_candidates_for_objective_v1(
            "capture.1".to_string(),
            1,
            None,
            "lemon".to_string(),
            4,
        )
        .await
        .expect("forward candidate route");
    assert_eq!(
        found.stage,
        crate::ObjectiveMemoryCandidateStageV1::Candidates
    );
    assert_eq!(
        found.input.publication_digest,
        published.record_digest().to_string()
    );
    assert_eq!(
        found.input.objective_digest,
        published.record().snapshot.objective_digest.to_string()
    );
    assert_eq!(found.input.objective_revision, 1);
    assert_eq!(
        found.input.admission_profile_digest,
        published.record().admission.profile_digest.to_string()
    );
    assert_eq!(found.memory_cut_digest, before.to_string());
    assert_eq!(found.candidates.len(), 1);
    assert_eq!(found.candidates[0].content, "lemon orchard evidence");
    assert_eq!(
        found.request_digest,
        found.recompute_request_digest().expect("request binding")
    );
    assert_eq!(
        found.candidate_receipt_digest,
        found.recompute_candidate_receipt().expect("read binding")
    );
    assert_eq!(test.cut_digest().await, before);
    assert!(
        test.client
            .run_status("run.capture.1".to_string())
            .await
            .expect("run owner")
            .is_none()
    );
    assert!(
        test.fixture
            .state
            .cognitive_retrieval_context
            .get()
            .is_none()
    );
    let fabricated_context = crate::CognitiveContextSnapshot {
        snapshot_digest: found.memory_snapshot_digest,
        read_digest: found.memory_read_receipt_digest,
        omitted_records: u64::from(found.omitted_observed_candidates),
        items: found
            .candidates
            .into_iter()
            .map(|item| crate::CognitiveContextItem {
                memory_id: item.memory_id,
                revision: item.revision,
                content: item.content,
                content_sha256: item.content_sha256,
            })
            .collect(),
        plan: None,
    };
    assert!(
        test.client
            .revalidate_cognitive_context(&fabricated_context)
            .await
            .is_err()
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_candidates_isolate_concurrent_revisions_and_refuse_ambiguous_publications() {
    let test = CandidateFixture::new(true).await;
    test.seed("lemon orchard evidence").await;
    let first_request = request(&test.fixture, 1, &["read"]);
    let first = test.publish(first_request.clone()).await;
    let mut second_request = request(&test.fixture, 2, &["read"]);
    second_request.body.source_envelope_json = first_request.body.source_envelope_json.clone();
    second_request.body.objective_revision = 2;
    sign_request(&test.fixture, &mut second_request);
    let second = test.publish(second_request).await;
    let (left, right) = tokio::join!(
        test.client.cognitive_candidates_for_objective_v1(
            "capture.1".to_string(),
            1,
            None,
            "lemon".to_string(),
            1
        ),
        test.client.cognitive_candidates_for_objective_v1(
            "capture.1".to_string(),
            2,
            None,
            "lemon".to_string(),
            1
        ),
    );
    let left = left.expect("first real Objective");
    let right = right.expect("second real Objective");
    assert_ne!(left.request_digest, right.request_digest);
    assert_eq!(
        left.input.publication_digest,
        first.record_digest().to_string()
    );
    assert_eq!(
        right.input.publication_digest,
        second.record_digest().to_string()
    );
    assert_eq!(left.input.objective_revision, 1);
    assert_eq!(right.input.objective_revision, 2);
    assert!(
        test.client
            .cognitive_candidates_for_objective_v1(
                "capture.1".to_string(),
                3,
                None,
                "lemon".to_string(),
                1,
            )
            .await
            .is_err()
    );
    assert!(
        test.client
            .cognitive_candidates_for_objective_v1(
                "capture.1".to_string(),
                1,
                Some(second.record_digest().to_string()),
                "lemon".to_string(),
                1,
            )
            .await
            .is_err()
    );
    let mut same_objective = request(&test.fixture, 3, &["read"]);
    same_objective.body.source_envelope_json = first_request.body.source_envelope_json;
    sign_request(&test.fixture, &mut same_objective);
    test.publish(same_objective).await;
    assert!(
        test.client
            .cognitive_candidates_for_objective_v1(
                "capture.1".to_string(),
                1,
                None,
                "lemon".to_string(),
                1,
            )
            .await
            .is_err()
    );
    let pinned = test
        .client
        .cognitive_candidates_for_objective_v1(
            "capture.1".to_string(),
            1,
            Some(first.record_digest().to_string()),
            "lemon".to_string(),
            1,
        )
        .await
        .expect("exact existing publication disambiguates");
    assert_eq!(
        pinned.input.observation_digest,
        first.observation_digest().to_string()
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_candidates_recheck_input_and_authbus_after_the_sqlite_await() {
    for revoke_trust in [false, true] {
        let test = CandidateFixture::new(true).await;
        test.seed("lemon orchard evidence").await;
        let published = test.publish(request(&test.fixture, 1, &["read"])).await;
        let before = test.cut_digest().await;
        let hook: Box<dyn FnOnce() + Send> = if revoke_trust {
            test.fixture.trust(true);
            let bytes = std::fs::read(&test.fixture.trust_file).expect("revoked trust bytes");
            let path = test.fixture.trust_file.clone();
            test.fixture.trust(false);
            Box::new(move || std::fs::write(path, bytes).expect("real owner trust change"))
        } else {
            let owner = Arc::clone(&test.owner);
            Box::new(move || {
                owner
                    .take(&id("run.capture.1"))
                    .expect("withdraw")
                    .expect("real input");
            })
        };
        *test
            .fixture
            .state
            .objective_candidates_after_observation
            .lock()
            .expect("hook") = Some(hook);
        assert!(
            test.client
                .cognitive_candidates_for_objective_v1(
                    "capture.1".to_string(),
                    1,
                    Some(published.record_digest().to_string()),
                    "lemon".to_string(),
                    4,
                )
                .await
                .is_err()
        );
        assert!(
            test.fixture
                .state
                .objective_candidates_after_observation
                .lock()
                .expect("hook consumed")
                .is_none()
        );
        assert_eq!(test.cut_digest().await, before);
        assert!(
            test.client
                .run_status("run.capture.1".to_string())
                .await
                .expect("run owner")
                .is_none()
        );
        test.stop().await;
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_candidates_keep_query_precedence_and_raw_attach_cannot_mint_input() {
    let test = CandidateFixture::new(false).await;
    test.seed("lemon orchard evidence").await;
    let published = test.publish(request(&test.fixture, 1, &["read"])).await;
    let run = test
        .client
        .run_status("run.capture.1".to_string())
        .await
        .expect("status")
        .expect("legacy run");
    let record = published.record();
    let attached = test
        .client
        .run_attach_context(
            run.revision,
            crate::AgentContextAttachment {
                run_id: run.run_id.clone(),
                request_digest: record.admission.admitted_source_digest.to_string(),
                objective_digest: record.snapshot.objective_digest.to_string(),
                body_digest: record.runtime_body_digest.to_string(),
                artifact_set_digest: record.snapshot.artifact_set_digest.to_string(),
                authority_epoch: record.snapshot.authority_epoch,
                generation: record.snapshot.generation,
                fence_digest: record.snapshot.fence_digest.to_string(),
                deadline_ms: run.deadline_ms,
                context_digest: digest("raw caller context").to_string(),
                compilation_receipt_digest: digest("raw caller receipt").to_string(),
            },
        )
        .await
        .expect("unchanged legacy raw attach");
    test.owner
        .take(&id(&run.run_id))
        .expect("withdraw")
        .expect("real publication");
    let error = test
        .client
        .cognitive_candidates_for_objective_v1(
            "invalid identity\n".to_string(),
            0,
            Some("invalid digest".to_string()),
            String::new(),
            0,
        )
        .await
        .expect_err("original query bound wins over selector errors")
        .to_string();
    assert!(error.contains("1..2048 byte query"), "{error}");
    for (query, limit) in [
        ("lemon".to_string(), 0),
        ("lemon".to_string(), 5),
        ("x".repeat(2049), 1),
    ] {
        assert!(
            test.client
                .cognitive_candidates_for_objective_v1(
                    "capture.1".to_string(),
                    1,
                    None,
                    query,
                    limit,
                )
                .await
                .is_err()
        );
    }
    assert!(
        test.client
            .cognitive_candidates_for_objective_v1(
                "capture.1".to_string(),
                1,
                Some(published.record_digest().to_string()),
                "lemon".to_string(),
                4,
            )
            .await
            .is_err()
    );
    assert_eq!(
        test.client
            .run_status(run.run_id)
            .await
            .expect("actual legacy run"),
        Some(attached)
    );
    assert!(
        !test
            .client
            .cognitive_context("lemon".to_string(), 4)
            .await
            .expect("old read stays available")
            .items
            .is_empty()
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_candidates_bound_the_full_response_and_bind_observed_frontiers() {
    let test = CandidateFixture::new(true).await;
    test.seed(&format!(
        "lemon {}",
        "x".repeat(crate::MAX_COGNITIVE_CONTEXT_BYTES)
    ))
    .await;
    test.publish(request(&test.fixture, 1, &["read"])).await;
    let found = test
        .client
        .cognitive_candidates_for_objective_v1(
            "capture.1".to_string(),
            1,
            None,
            "lemon".to_string(),
            4,
        )
        .await
        .expect("bounded real observation");
    assert_eq!(found.observed_candidates, 1);
    assert_eq!(found.omitted_observed_candidates, 1);
    assert!(found.candidates.is_empty());
    assert_eq!(
        usize::try_from(found.maximum_response_bytes).expect("limit"),
        crate::MAX_COGNITIVE_CONTEXT_BYTES
    );
    assert!(serde_json::to_vec(&found).expect("wire").len() <= crate::MAX_COGNITIVE_CONTEXT_BYTES);
    let original = found.candidate_receipt_digest.clone();
    let mut changed = found.clone();
    changed.frontiers.tombstone += 1;
    assert_ne!(
        changed
            .recompute_candidate_receipt()
            .expect("new read binding"),
        original
    );
    let mut query_changed = found;
    query_changed.query_sha256 = digest("different exact query bytes").to_string();
    assert_ne!(
        query_changed
            .recompute_request_digest()
            .expect("new request binding"),
        query_changed.request_digest
    );
    test.stop().await;
}
