//! Exercise the real SQLite read, serving lease and durable Ledger writer.
//! Receiving an exact-response ACK proves consumer exposure; it does not prove
//! that a provider/model started. No test appends a synthetic exposure callback.

use std::fs::File;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_cognitive_store::DurableCognitiveStoreError as CognitiveStoreError;
use codex_hepta_contracts::AgentId;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::RetrievalAssignmentFact;
use codex_hepta_learning_ledger::inspect_ledger;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::RetrievalExecutionContextV1;
use codex_hepta_memory_retrieval::EngramNodeV1;
use codex_hepta_memory_retrieval::EngramSnapshotV1;
use codex_hepta_memory_retrieval::EngramSupportV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use crate::CognitiveContextRevalidation;
use crate::CognitiveContextSnapshot;
use crate::CognitiveRetrievalLearningSink;
use crate::CurrentMemoryRetrievalContext;
use crate::cognitive_context::CognitiveContextError;
use crate::cognitive_context::ContextPlanningHostV1;
use crate::cognitive_context::PreparedCognitiveContextAcknowledgment;
use crate::cognitive_context::PreparedCognitiveContextPublication;
use crate::cognitive_context::prepare_revalidation_with_retrieval_context;
use crate::cognitive_context::prepare_with_retrieval_context_and_learning;
use crate::cognitive_retrieval_learning::RetrievalAppendPauseControl;
use crate::cognitive_retrieval_learning::tests::observation;
use crate::cognitive_retrieval_learning::tests::sink_with_capacity;

#[path = "cognitive_context_ack_state_tests.rs"]
mod serving_state;

#[path = "cognitive_context_ack_identity_tests.rs"]
mod publication_identity;

struct AcknowledgmentFixture {
    store: CognitiveStore,
    owner: AgentId,
    context: RetrievalExecutionContextV1,
    first_record_id: String,
    current: Arc<dyn CurrentMemoryRetrievalContext>,
    plans: Arc<ContextPlanningHostV1>,
    sink: Arc<CognitiveRetrievalLearningSink>,
    _memory: tempfile::TempDir,
    ledger: tempfile::TempDir,
}

impl AcknowledgmentFixture {
    async fn new(suffix: u16, capacity: usize) -> Self {
        let (memory, store, owner, context, first_record_id) = super::fixture(suffix).await;
        let current: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(super::SwitchingContext {
            owner: owner.clone(),
            generation: 1,
            first: context.clone(),
            later: context.clone(),
            switch_after_first: false,
            calls: Arc::new(AtomicUsize::new(0)),
        });
        let (ledger, sink) = sink_with_capacity(capacity);
        Self {
            store,
            owner,
            context,
            first_record_id,
            current,
            plans: Arc::default(),
            sink: Arc::new(sink),
            _memory: memory,
            ledger,
        }
    }

    fn replace_engram_nodes(&mut self, nodes: Vec<EngramNodeV1>) {
        self.context.engram_snapshot = EngramSnapshotV1::new(
            self.context.generation_vector.digest(),
            Digest32::of_bytes(b"acknowledgment-fixture-engram-generation"),
            nodes,
            Vec::new(),
        )
        .unwrap();
        self.context.validate().unwrap();
        self.current = Arc::new(super::SwitchingContext {
            owner: self.owner.clone(),
            generation: 1,
            first: self.context.clone(),
            later: self.context.clone(),
            switch_after_first: false,
            calls: Arc::new(AtomicUsize::new(0)),
        });
    }

    async fn prepare(
        &self,
        query: &str,
        request_id: u64,
    ) -> Result<PreparedCognitiveContextPublication<'_>, CognitiveContextError> {
        self.prepare_with_limit(query, request_id, 4).await
    }

    async fn prepare_with_limit(
        &self,
        query: &str,
        request_id: u64,
        limit: u16,
    ) -> Result<PreparedCognitiveContextPublication<'_>, CognitiveContextError> {
        prepare_with_retrieval_context_and_learning(
            &self.plans,
            &self.store,
            &self.owner,
            /*body_generation*/ 1,
            query,
            limit,
            /*ranker*/ None,
            Some(&self.current),
            Some(&self.sink),
            Some(request_id),
        )
        .await
    }

    async fn read(&self, query: &str, request_id: u64) -> CognitiveContextSnapshot {
        self.prepare(query, request_id)
            .await
            .expect("prepare real owner read")
            .publish()
    }

    async fn prepare_ack(
        &self,
        response: &CognitiveContextSnapshot,
    ) -> Result<PreparedCognitiveContextAcknowledgment<'_>, CognitiveContextError> {
        prepare_revalidation_with_retrieval_context(
            &self.plans,
            &self.store,
            &self.owner,
            &response.snapshot_digest,
            &response.read_digest,
            response.omitted_records,
            &response.items,
            response.plan.as_ref(),
            /*ranker*/ None,
            /*body_generation*/ 1,
            Some(&self.current),
        )
        .await
    }

    async fn acknowledge(
        &self,
        response: &CognitiveContextSnapshot,
    ) -> Result<CognitiveContextRevalidation, CognitiveContextError> {
        self.prepare_ack(response).await?.acknowledge().await
    }

    fn facts(&self) -> Vec<RetrievalAssignmentFact> {
        self.sink
            .snapshot_for_test()
            .records()
            .iter()
            .filter_map(|record| match &record.event {
                LedgerEvent::RetrievalAssignment(fact) => Some(fact.clone()),
                LedgerEvent::RetrievalPrepared(_) => {
                    assert_unexposed_preparation(&record.event);
                    None
                }
                _ => panic!("unexpected event in retrieval-only durable fixture"),
            })
            .collect()
    }

    fn assert_no_append(&self) {
        // This counter is the actual tag9 consumer-ACK owner attempt. Every
        // source tag12 preparation is separately checked as unexposed by facts().
        assert_eq!(self.sink.append_attempt_count(), 0);
        assert_eq!(self.facts(), Vec::new());
    }

    fn expected_episode(&self, request_id: u64, response: &CognitiveContextSnapshot) -> String {
        let plans = self.plans.leases.lock().unwrap();
        let issued = plans
            .values()
            .filter(|entry| {
                entry.lease.wire_receipt_digest
                    == response.plan.as_ref().unwrap().plan_receipt_digest
            })
            .collect::<Vec<_>>();
        assert_eq!(issued.len(), 1);
        assert_eq!(
            issued[0].lease.authenticated_receipt_digest.to_string(),
            response.plan.as_ref().unwrap().plan_receipt_digest
        );
        format!(
            "retrieval-episode-v2:{request_id}:{}",
            issued[0].lease.publication_id
        )
    }
}

fn assert_unexposed_preparation(event: &LedgerEvent) {
    let LedgerEvent::RetrievalPrepared(prepared) = event else {
        panic!("expected the actual source preparation record");
    };
    assert!(!prepared.assignment.context_exposed);
    assert!(prepared.assignment.delivered_candidate_indices.is_empty());
    assert!(prepared.assignment.published_context_digest.is_none());
}

fn assert_only_preparations(sink: &CognitiveRetrievalLearningSink, expected: usize) {
    let snapshot = sink.snapshot_for_test();
    assert_eq!(snapshot.records().len(), expected);
    for record in snapshot.records() {
        assert_unexposed_preparation(&record.event);
    }
}

async fn poll_pending_once<F: std::future::Future>(mut future: std::pin::Pin<&mut F>) {
    std::future::poll_fn(|context| {
        assert!(future.as_mut().poll(context).is_pending());
        std::task::Poll::Ready(())
    })
    .await;
}

#[tokio::test]
async fn owner_rejection_after_core_preparation_never_appends_exposure() {
    // The wrapper call (2) is after the old eager append. A real owner write at
    // that boundary reproduces the defect without a timing-dependent race.
    for (suffix, mutate_on_call) in [(151, 1), (152, 2)] {
        let mut fixture = AcknowledgmentFixture::new(suffix, 128).await;
        fixture.current = Arc::new(super::MutatingOwnerContext {
            owner: fixture.owner.clone(),
            store: fixture.store.clone(),
            context: fixture.context.clone(),
            mutate_on_call,
            calls: AtomicUsize::new(0),
        });
        assert!(fixture.prepare("lemon", 41).await.is_err());
        fixture.assert_no_append();
        assert!(fixture.plans.leases.lock().unwrap().is_empty());
    }
}

struct WrapperDrift {
    owner: AgentId,
    before: RetrievalExecutionContextV1,
    after: RetrievalExecutionContextV1,
    calls: AtomicUsize,
}

impl CurrentMemoryRetrievalContext for WrapperDrift {
    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        if owner != &self.owner || body_generation != 1 {
            return Err("wrong owner generation".to_string());
        }
        if self.calls.fetch_add(1, Ordering::SeqCst) >= 2 {
            Ok(self.after.clone())
        } else {
            Ok(self.before.clone())
        }
    }
}

#[tokio::test]
async fn wrapper_retrieval_drift_is_rejected_without_learning_effect() {
    let mut fixture = AcknowledgmentFixture::new(153, 128).await;
    let mut changed = fixture.context.clone();
    changed.objective_digest = Digest32::of_bytes(b"wrapper-only objective drift");
    fixture.current = Arc::new(WrapperDrift {
        owner: fixture.owner.clone(),
        before: fixture.context.clone(),
        after: changed,
        calls: AtomicUsize::new(0),
    });
    assert!(matches!(
        fixture.prepare("lemon", 41).await,
        Err(CognitiveContextError::RetrievalContextUnavailable)
    ));
    fixture.assert_no_append();
    assert!(fixture.plans.leases.lock().unwrap().is_empty());
}

#[tokio::test]
async fn dropped_read_and_dropped_ack_preparations_have_no_learning_effect() {
    let fixture = AcknowledgmentFixture::new(154, 128).await;
    let prepared = fixture.prepare("lemon", 41).await.unwrap();
    assert_eq!(fixture.plans.leases.lock().unwrap().len(), 1);
    fixture.assert_no_append();
    drop(prepared);
    assert!(fixture.plans.leases.lock().unwrap().is_empty());
    let response = fixture.read("lemon", 42).await;
    fixture.assert_no_append();
    let prepared = fixture.prepare_ack(&response).await.unwrap();
    fixture.assert_no_append();
    drop(prepared);
    fixture.assert_no_append();
    fixture.acknowledge(&response).await.unwrap();
    assert_eq!(fixture.sink.append_attempt_count(), 1);
}

#[tokio::test]
async fn exact_consumer_ack_records_original_read_once_and_survives_disk_replay() {
    let fixture = AcknowledgmentFixture::new(155, 128).await;
    let response = fixture.read("lemon", 41).await;
    fixture.assert_no_append();
    assert_only_preparations(&fixture.sink, 1);
    let expected_digest = Digest32::of_bytes(&serde_json::to_vec(&response).unwrap());
    let expected_episode = fixture.expected_episode(41, &response);
    let (first, concurrent_repeat) = tokio::join!(
        fixture.acknowledge(&response),
        fixture.acknowledge(&response)
    );
    let first = first.unwrap();
    assert_eq!(first, concurrent_repeat.unwrap());
    assert_eq!(first, fixture.acknowledge(&response).await.unwrap());
    assert_eq!(fixture.sink.append_attempt_count(), 1);
    let facts = fixture.facts();
    assert_eq!(facts.len(), 1);
    assert_eq!(facts[0].episode_id.as_str(), expected_episode);
    assert!(facts[0].context_exposed);
    assert_eq!(facts[0].published_context_digest, Some(expected_digest));
    assert_eq!(
        facts[0].delivered_candidate_indices,
        facts[0].selected_candidate_indices
    );
    assert_eq!(
        facts[0].delivered_candidate_indices.len(),
        response.items.len()
    );
    let before = fixture.sink.snapshot_for_test();
    assert_eq!(before.records().len(), 2);
    assert_unexposed_preparation(&before.records()[0].event);
    let anchor = fixture.sink.witness_for_test().anchor;
    let AcknowledgmentFixture {
        plans,
        sink,
        ledger,
        ..
    } = fixture;
    drop(plans);
    drop(sink);
    let restored = inspect_ledger(
        File::open(ledger.path().join("learning.ledger")).unwrap(),
        Digest32::of_bytes(b"agentd-retrieval-learning"),
        /*max_records*/ 128,
        anchor,
    )
    .unwrap();
    assert_eq!(restored, before);
}

#[tokio::test]
async fn distinct_reads_of_same_context_keep_distinct_receipts_and_ack_in_reverse_order() {
    let fixture = AcknowledgmentFixture::new(156, 128).await;
    let first = fixture.read("lemon", 41).await;
    let second = fixture.read("lemon", 42).await;
    assert_eq!(first.items, second.items);
    assert_ne!(
        first.plan.as_ref().unwrap().plan_receipt_digest,
        second.plan.as_ref().unwrap().plan_receipt_digest
    );
    assert_eq!(fixture.plans.leases.lock().unwrap().len(), 2);
    let expected_first = fixture.expected_episode(41, &first);
    let expected_second = fixture.expected_episode(42, &second);
    fixture.assert_no_append();
    fixture.acknowledge(&second).await.unwrap();
    fixture.acknowledge(&first).await.unwrap();
    fixture.acknowledge(&second).await.unwrap();
    let facts = fixture.facts();
    assert_eq!(
        facts
            .iter()
            .map(|fact| fact.episode_id.as_str())
            .collect::<Vec<_>>(),
        vec![expected_second.as_str(), expected_first.as_str(),]
    );
    assert_ne!(facts[0].record_id, facts[1].record_id);
    assert_eq!(fixture.sink.append_attempt_count(), 2);
}

#[tokio::test]
async fn issued_publication_cannot_be_rebound_to_another_read_with_same_wire_id() {
    let mut fixture = AcknowledgmentFixture::new(157, 128).await;
    fixture.plans = Arc::new(ContextPlanningHostV1::with_manual_clock_for_test());
    let mut nodes = fixture.context.engram_snapshot.nodes.clone();
    nodes[0].support.push(EngramSupportV1 {
        record_id: StableId::new(&fixture.first_record_id).unwrap(),
        record_revision: Revision::new(1).unwrap(),
    });
    nodes[0].support.sort();
    fixture.replace_engram_nodes(nodes);
    // Both real reads use one fixed owner/retrieval cut and the same wire ID.
    // Different limits must actually yield different payloads: merely changing
    // query words is insufficient because HNMF can admit the same support.
    let original = fixture
        .prepare_with_limit("lemon", 41, 1)
        .await
        .unwrap()
        .publish();
    let separate = fixture
        .prepare_with_limit("lemon", 41, 2)
        .await
        .unwrap()
        .publish();
    assert_eq!(original.items.len(), 1);
    assert_eq!(separate.items.len(), 2);
    assert_ne!(original.items, separate.items);
    assert_ne!(original.read_digest, separate.read_digest);
    assert_ne!(original.plan, separate.plan);
    let mut forged = separate.clone();
    forged.plan = original.plan.clone();
    assert_ne!(
        serde_json::to_value(&forged).unwrap(),
        serde_json::to_value(&original).unwrap()
    );
    assert!(fixture.acknowledge(&forged).await.is_err());
    fixture.assert_no_append();
    assert_eq!(fixture.plans.leases.lock().unwrap().len(), 2);
    fixture.acknowledge(&original).await.unwrap();
    assert_eq!(fixture.sink.append_attempt_count(), 1);
    fixture.acknowledge(&separate).await.unwrap();
    assert_eq!(fixture.sink.append_attempt_count(), 2);
    assert_ne!(fixture.facts()[0].record_id, fixture.facts()[1].record_id);
}

#[tokio::test]
async fn manual_monotonic_clock_preserves_the_original_one_second_ack_boundary() {
    for (suffix, elapsed, expected_appends) in [
        (170, Duration::from_micros(999_999), 1),
        (171, Duration::from_secs(1), 0),
    ] {
        let mut fixture = AcknowledgmentFixture::new(suffix, /*capacity*/ 128).await;
        fixture.plans = Arc::new(ContextPlanningHostV1::with_manual_clock_for_test());
        let response = fixture.read("lemon", 41).await;
        fixture.assert_no_append();
        fixture.plans.clock.advance(elapsed);
        let result = fixture.acknowledge(&response).await;
        if expected_appends == 0 {
            assert!(matches!(
                result,
                Err(CognitiveContextError::Store(CognitiveStoreError::Conflict(message)))
                    if message == "context plan monotonic lease expired"
            ));
            fixture.assert_no_append();
        } else {
            result.unwrap();
            assert_eq!(fixture.facts().len(), 1);
        }
        assert_eq!(fixture.sink.append_attempt_count(), expected_appends);
    }
}

#[tokio::test]
async fn altered_payload_or_plan_and_restart_without_lease_reject_before_append() {
    let fixture = AcknowledgmentFixture::new(158, 128).await;
    let response = fixture.read("lemon", 41).await;
    let mut variants = vec![response.clone(); 4];
    variants[0].items[0].content.push_str(" changed");
    variants[1].omitted_records += 1;
    variants[2].plan.as_mut().unwrap().plan_receipt_digest =
        Digest32::of_bytes(b"forged receipt").to_string();
    variants[3].plan.as_mut().unwrap().read_allowed = false;
    for changed in variants {
        assert!(fixture.acknowledge(&changed).await.is_err());
    }
    let fresh_process = ContextPlanningHostV1::default();
    assert!(
        prepare_revalidation_with_retrieval_context(
            &fresh_process,
            &fixture.store,
            &fixture.owner,
            &response.snapshot_digest,
            &response.read_digest,
            response.omitted_records,
            &response.items,
            response.plan.as_ref(),
            /*ranker*/ None,
            /*body_generation*/ 1,
            Some(&fixture.current),
        )
        .await
        .is_err()
    );
    fixture.assert_no_append();
}

#[tokio::test]
async fn durable_append_failure_releases_only_the_failed_response_lease() {
    // One existing assignment and two actual unexposed preparations fill the
    // same owner ledger before the consumer attempts its original failing ACK.
    let fixture = AcknowledgmentFixture::new(159, 3).await;
    fixture
        .sink
        .append(
            &fixture.owner,
            /*body_generation*/ 1,
            /*request_id*/ 1,
            &observation("full ledger"),
        )
        .unwrap();
    let failed = fixture.read("lemon", 41).await;
    let retained = fixture.read("lemon", 42).await;
    let previous = fixture.sink.snapshot_for_test();
    assert_eq!(previous.records().len(), 3);
    assert_unexposed_preparation(&previous.records()[1].event);
    assert_unexposed_preparation(&previous.records()[2].event);
    assert_eq!(fixture.plans.leases.lock().unwrap().len(), 2);
    assert!(matches!(
        fixture.acknowledge(&failed).await,
        Err(CognitiveContextError::RetrievalLearningUnavailable)
    ));
    assert_eq!(fixture.sink.snapshot_for_test(), previous);
    assert_eq!(fixture.plans.leases.lock().unwrap().len(), 1);
    assert!(fixture.prepare_ack(&failed).await.is_err());
    assert!(fixture.prepare_ack(&retained).await.is_ok());
    assert_eq!(fixture.sink.append_attempt_count(), 2);
}

#[tokio::test]
async fn cancellation_after_exact_ack_does_not_retract_truthful_durable_exposure() {
    let fixture = Arc::new(AcknowledgmentFixture::new(160, 128).await);
    let response = fixture.read("lemon", 41).await;
    let RetrievalAppendPauseControl {
        entered,
        release,
        completed,
    } = fixture.sink.pause_next_append();
    let owned_fixture = Arc::clone(&fixture);
    let owned_response = response.clone();
    let ack = tokio::spawn(async move { owned_fixture.acknowledge(&owned_response).await });
    tokio::task::spawn_blocking(move || entered.recv_timeout(Duration::from_secs(5)))
        .await
        .unwrap()
        .unwrap();
    assert!(fixture.facts().is_empty());
    ack.abort();
    assert!(ack.await.unwrap_err().is_cancelled());
    // The named consumer already echoed the exact owner-issued response.
    // Cancelling its transport future is not a revocation of that fact.
    release.send(()).unwrap();
    tokio::task::spawn_blocking(move || completed.recv_timeout(Duration::from_secs(5)))
        .await
        .unwrap()
        .unwrap();
    fixture.acknowledge(&response).await.unwrap();
    assert_eq!(fixture.sink.append_attempt_count(), 1);
    let facts = fixture.facts();
    assert_eq!(facts.len(), 1);
    assert!(facts[0].context_exposed);
    assert_eq!(
        facts[0].published_context_digest,
        Some(Digest32::of_bytes(&serde_json::to_vec(&response).unwrap()))
    );
    assert_eq!(fixture.plans.leases.lock().unwrap().len(), 1);
}

#[tokio::test]
async fn expiry_during_durable_append_retains_exposure_but_refuses_final_use() {
    let fixture = Arc::new(AcknowledgmentFixture::new(163, 128).await);
    let response = fixture.read("lemon", 41).await;
    let RetrievalAppendPauseControl {
        entered,
        release,
        completed,
    } = fixture.sink.pause_next_append();
    let owned = Arc::clone(&fixture);
    let ack = tokio::spawn(async move { owned.acknowledge(&response).await });
    tokio::task::spawn_blocking(move || entered.recv_timeout(Duration::from_secs(5)))
        .await
        .unwrap()
        .unwrap();
    for registered in fixture.plans.leases.lock().unwrap().values_mut() {
        registered.lease.expires_at = Instant::now();
    }
    release.send(()).unwrap();
    tokio::task::spawn_blocking(move || completed.recv_timeout(Duration::from_secs(5)))
        .await
        .unwrap()
        .unwrap();
    assert!(ack.await.unwrap().is_err());
    assert_eq!(fixture.sink.append_attempt_count(), 1);
    assert_eq!(fixture.facts().len(), 1);
    assert!(fixture.facts()[0].context_exposed);
}

#[tokio::test]
async fn owner_drift_during_durable_append_retains_exposure_but_refuses_final_use() {
    let fixture = Arc::new(AcknowledgmentFixture::new(164, 128).await);
    let response = fixture.read("lemon", 41).await;
    let RetrievalAppendPauseControl {
        entered,
        release,
        completed,
    } = fixture.sink.pause_next_append();
    let owned = Arc::clone(&fixture);
    let ack = tokio::spawn(async move { owned.acknowledge(&response).await });
    tokio::task::spawn_blocking(move || entered.recv_timeout(Duration::from_secs(5)))
        .await
        .unwrap()
        .unwrap();
    fixture
        .store
        .append_source(
            &codex_hepta_memory::CognitiveAccess::agent_private(fixture.owner.clone()),
            &codex_hepta_memory::SourceDraft {
                scope: codex_hepta_memory::CognitiveScope::AgentPrivate,
                kind: codex_hepta_memory::LedgerSourceKind::ExplicitMemoryDirective,
                event_key: "source-after-consumer-ack".to_string(),
                content: b"owner advanced while durable exposure was pending".to_vec(),
                observed_at_unix_seconds: 100,
            },
        )
        .await
        .unwrap();
    release.send(()).unwrap();
    tokio::task::spawn_blocking(move || completed.recv_timeout(Duration::from_secs(5)))
        .await
        .unwrap()
        .unwrap();
    assert!(ack.await.unwrap().is_err());
    assert_eq!(fixture.sink.append_attempt_count(), 1);
    assert_eq!(fixture.facts().len(), 1);
    assert!(fixture.facts()[0].context_exposed);
}

#[tokio::test]
async fn failed_append_cannot_remove_a_replacement_registration_with_same_key() {
    // Preserve the original full-ledger failure after the new preparation.
    let fixture = Arc::new(AcknowledgmentFixture::new(165, 2).await);
    fixture
        .sink
        .append(
            &fixture.owner,
            /*body_generation*/ 1,
            /*request_id*/ 1,
            &observation("full ledger"),
        )
        .unwrap();
    let response = fixture.read("lemon", 41).await;
    let before = fixture.sink.snapshot_for_test();
    assert_eq!(before.records().len(), 2);
    assert_unexposed_preparation(&before.records()[1].event);
    let RetrievalAppendPauseControl {
        entered,
        release,
        completed,
    } = fixture.sink.pause_next_append();
    let owned = Arc::clone(&fixture);
    let ack = tokio::spawn(async move { owned.acknowledge(&response).await });
    tokio::task::spawn_blocking(move || entered.recv_timeout(Duration::from_secs(5)))
        .await
        .unwrap()
        .unwrap();
    // Fault-inject reuse of the exact map key while the earlier writer waits.
    // Cleanup must compare the registration token, not just the wire key.
    let replacement = Arc::new(crate::cognitive_context::ContextPublication {
        published: std::sync::atomic::AtomicBool::new(true),
        learning: None,
    });
    let key = {
        let mut leases = fixture.plans.leases.lock().unwrap();
        let (key, lease) = leases.iter_mut().next().unwrap();
        lease.publication = Arc::clone(&replacement);
        key.clone()
    };
    release.send(()).unwrap();
    tokio::task::spawn_blocking(move || completed.recv_timeout(Duration::from_secs(5)))
        .await
        .unwrap()
        .unwrap();
    assert!(matches!(
        ack.await.unwrap(),
        Err(CognitiveContextError::RetrievalLearningUnavailable)
    ));
    assert_eq!(fixture.sink.snapshot_for_test(), before);
    assert_eq!(fixture.sink.append_attempt_count(), 2);
    assert!(Arc::ptr_eq(
        &fixture
            .plans
            .leases
            .lock()
            .unwrap()
            .get(&key)
            .unwrap()
            .publication,
        &replacement
    ));
}

#[tokio::test]
async fn expired_or_evicted_unacknowledged_reads_do_not_create_negative_samples() {
    let mut fixture = AcknowledgmentFixture::new(161, 128).await;
    fixture.plans = Arc::new(ContextPlanningHostV1::with_manual_clock_for_test());
    let expired = fixture.read("lemon", 41).await;
    fixture
        .plans
        .clock
        .advance(crate::cognitive_context::CONTEXT_PLAN_LEASE_DURATION);
    assert!(fixture.acknowledge(&expired).await.is_err());
    let evicted = fixture.read("lemon", 42).await;
    // Keep expiry separate from capacity eviction even when native cleanup
    // takes longer than the production lease. Later entries are strictly newer.
    fixture.plans.clock.advance(Duration::from_nanos(1));
    // Exercise the bounded registry with unrelated, non-learning publications;
    // no synthetic lease is ever submitted to the owner as a valid ACK.
    let base_lease = fixture
        .plans
        .leases
        .lock()
        .unwrap()
        .values()
        .next()
        .unwrap()
        .lease
        .clone();
    for index in 0..crate::cognitive_context::CONTEXT_PLAN_LEASE_CAPACITY {
        let mut other = evicted.clone();
        let receipt = Digest32::of_bytes(&index.to_be_bytes()).to_string();
        other.plan.as_mut().unwrap().plan_receipt_digest = receipt.clone();
        other.plan.as_mut().unwrap().evaluated_context_digest = receipt.clone();
        let mut lease = base_lease.clone();
        lease.wire_receipt_digest = receipt.clone();
        lease.authenticated_receipt_digest = receipt.parse().unwrap();
        lease.publication_id = Digest32::of_bytes(&index.to_be_bytes());
        lease.expires_at =
            fixture.plans.clock.now() + crate::cognitive_context::CONTEXT_PLAN_LEASE_DURATION;
        crate::cognitive_context::register_plan_lease(
            &fixture.plans,
            &fixture.owner,
            /*body_generation*/ 1,
            &other,
            lease,
            /*learning*/ None,
        )
        .unwrap()
        .publish();
    }
    assert_eq!(
        fixture.plans.leases.lock().unwrap().len(),
        crate::cognitive_context::CONTEXT_PLAN_LEASE_CAPACITY
    );
    assert!(fixture.acknowledge(&evicted).await.is_err());
    fixture.assert_no_append();
}

#[tokio::test]
async fn empty_abstaining_response_requires_ack_and_records_no_exposed_context() {
    let mut fixture = AcknowledgmentFixture::new(162, 128).await;
    // A validated empty engram has no selected support and explicitly abstains.
    // An unmatched query alone can still recall real supported owner records.
    fixture.replace_engram_nodes(Vec::new());
    let response = fixture.read("lemon", 41).await;
    assert!(response.items.is_empty());
    assert!(!response.plan.as_ref().unwrap().read_allowed);
    fixture.assert_no_append();
    fixture.acknowledge(&response).await.unwrap();
    let facts = fixture.facts();
    assert_eq!(facts.len(), 1);
    assert!(!facts[0].context_exposed);
    assert_eq!(facts[0].published_context_digest, None);
    assert!(facts[0].delivered_candidate_indices.is_empty());
    assert_eq!(fixture.sink.append_attempt_count(), 1);
}

#[tokio::test]
async fn coalesced_ack_keeps_the_real_receipt_when_the_original_waiter_is_cancelled() {
    let mut fixture = AcknowledgmentFixture::new(172, 128).await;
    fixture.plans = Arc::new(ContextPlanningHostV1::with_manual_clock_for_test());
    let fixture = Arc::new(fixture);
    let response = fixture.read("lemon", 41).await;
    let expected_episode = fixture.expected_episode(41, &response);
    let RetrievalAppendPauseControl {
        entered,
        release,
        completed,
    } = fixture.sink.pause_next_append();
    let owned = Arc::clone(&fixture);
    let first_response = response.clone();
    let first = tokio::spawn(async move { owned.acknowledge(&first_response).await });
    tokio::task::spawn_blocking(move || entered.recv_timeout(Duration::from_secs(5)))
        .await
        .unwrap()
        .unwrap();
    let repeated = fixture.prepare_ack(&response).await.unwrap();
    let repeated = repeated.acknowledge_with_selector();
    tokio::pin!(repeated);
    poll_pending_once(repeated.as_mut()).await;
    first.abort();
    assert!(first.await.unwrap_err().is_cancelled());
    assert_eq!(fixture.sink.append_attempt_count(), 1);
    assert_only_preparations(&fixture.sink, 1);
    release.send(()).unwrap();
    tokio::task::spawn_blocking(move || completed.recv_timeout(Duration::from_secs(5)))
        .await
        .unwrap()
        .unwrap();
    let retained = repeated.await.unwrap();
    let retry = fixture
        .prepare_ack(&response)
        .await
        .unwrap()
        .acknowledge_with_selector()
        .await
        .unwrap();
    assert_eq!(retained, retry);
    assert_eq!(fixture.sink.append_attempt_count(), 1);
    let facts = fixture.facts();
    assert_eq!(facts.len(), 1);
    assert_eq!(facts[0].episode_id.as_str(), expected_episode);
    assert!(facts[0].context_exposed);
    assert_eq!(
        facts[0].published_context_digest,
        Some(Digest32::of_bytes(&serde_json::to_vec(&response).unwrap()))
    );
    assert_eq!(fixture.plans.leases.lock().unwrap().len(), 1);
}

#[tokio::test]
async fn cancelling_a_queued_distinct_ack_cannot_append_or_remove_its_response_lease() {
    let mut fixture = AcknowledgmentFixture::new(173, 128).await;
    fixture.plans = Arc::new(ContextPlanningHostV1::with_manual_clock_for_test());
    let fixture = Arc::new(fixture);
    let first_response = fixture.read("lemon", 41).await;
    let second_response = fixture.read("lemon", 42).await;
    let first_episode = fixture.expected_episode(41, &first_response);
    let second_episode = fixture.expected_episode(42, &second_response);
    let RetrievalAppendPauseControl {
        entered,
        release,
        completed,
    } = fixture.sink.pause_next_append();
    let owned = Arc::clone(&fixture);
    let first = tokio::spawn(async move { owned.acknowledge(&first_response).await });
    tokio::task::spawn_blocking(move || entered.recv_timeout(Duration::from_secs(5)))
        .await
        .unwrap()
        .unwrap();
    let queued = fixture.prepare_ack(&second_response).await.unwrap();
    let mut queued = Box::pin(queued.acknowledge());
    poll_pending_once(queued.as_mut()).await;
    drop(queued);
    assert_eq!(fixture.sink.append_attempt_count(), 1);
    assert_only_preparations(&fixture.sink, 2);
    assert_eq!(fixture.plans.leases.lock().unwrap().len(), 2);
    release.send(()).unwrap();
    tokio::task::spawn_blocking(move || completed.recv_timeout(Duration::from_secs(5)))
        .await
        .unwrap()
        .unwrap();
    first.await.unwrap().unwrap();
    assert_eq!(fixture.sink.append_attempt_count(), 1);
    fixture.acknowledge(&second_response).await.unwrap();
    assert_eq!(fixture.sink.append_attempt_count(), 2);
    let facts = fixture.facts();
    assert_eq!(
        facts
            .iter()
            .map(|fact| fact.episode_id.as_str())
            .collect::<Vec<_>>(),
        vec![first_episode.as_str(), second_episode.as_str()],
    );
    assert_eq!(fixture.plans.leases.lock().unwrap().len(), 2);
}
