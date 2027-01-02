//! Use the actual Agentd dispatcher and lifecycle owner around durable ACKs.

use std::sync::Arc;
use std::sync::Weak;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::RetrievalExecutionContextV1;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdMethod;
use crate::AgentdPayload;
use crate::CognitiveContextSnapshot;
use crate::CognitiveRetrievalLearningSink;
use crate::CurrentMemoryRetrievalContext;
use crate::cognitive_retrieval_learning::RetrievalAppendPauseControl;
use crate::cognitive_retrieval_learning::tests::sink_with_capacity;
use crate::intuition_policy_serving::ServingProfile;
use crate::state::AgentdState;

struct ReadinessContext {
    state: Weak<AgentdState>,
    context: RetrievalExecutionContextV1,
    calls: AtomicUsize,
    drain_on_call: AtomicUsize,
}

impl CurrentMemoryRetrievalContext for ReadinessContext {
    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        let state = self
            .state
            .upgrade()
            .ok_or_else(|| "serving instance gone".to_string())?;
        if owner != &state.identity().agent_id
            || body_generation != state.identity().spawn_generation
        {
            return Err("wrong serving owner".to_string());
        }
        if self.calls.fetch_add(1, Ordering::SeqCst) == self.drain_on_call.load(Ordering::SeqCst) {
            state.mark_draining().map_err(|error| error.to_string())?;
        }
        Ok(self.context.clone())
    }
}

struct ServingFixture {
    state: Arc<AgentdState>,
    registry: FleetRegistry,
    provider: Arc<ReadinessContext>,
    sink: Arc<CognitiveRetrievalLearningSink>,
    _ledger: tempfile::TempDir,
    _fleet: tempfile::TempDir,
}

impl ServingFixture {
    async fn new() -> Self {
        let temp = tempfile::tempdir().unwrap();
        let root = temp.path().canonicalize().unwrap();
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            std::fs::set_permissions(&root, std::fs::Permissions::from_mode(0o700)).unwrap();
        }
        let fleet_path = root.join("fleet");
        let fleet_root = HeptaFleetRoot::parse(fleet_path.clone()).unwrap();
        let registry = FleetRegistry::initialize(fleet_root.clone()).unwrap();
        let workspace = root.join("workspace");
        std::fs::create_dir(&workspace).unwrap();
        let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").unwrap();
        let manifest = AgentManifest::new(
            owner.clone(),
            WorkspaceBinding::new(&workspace, &fleet_root).unwrap(),
            ResourceBudget::local_default(),
        )
        .unwrap();
        let record = registry.register(manifest).unwrap();
        registry
            .compare_and_transition(
                &owner,
                /*expected_generation*/ 0,
                AgentLifecycle::Starting,
            )
            .unwrap();
        let identity = AgentdIdentity {
            agent_id: owner.clone(),
            layout: record.layout.clone(),
            spawn_generation: 1,
            fleet_root: fleet_path,
            workspace,
            resources: record.manifest.resources,
            home_root: record.layout.home_root().to_path_buf(),
            run_root: record.layout.run_root().to_path_buf(),
            control_socket: record.layout.agentd_control_socket().to_path_buf(),
            app_server_socket: record.layout.app_server_socket().to_path_buf(),
        };
        let state = Arc::new(
            AgentdState::new_with_intuition_profile(
                identity,
                registry.clone(),
                /*event_capacity*/ 16,
                ServingProfile::Test,
            )
            .unwrap(),
        );
        let store = Arc::new(CognitiveStore::open(&record.layout).await.unwrap());
        let (context, _) = super::super::seed_context(&store, &owner).await;
        state.attach_cognitive_store(store).unwrap();
        let provider = Arc::new(ReadinessContext {
            state: Arc::downgrade(&state),
            context,
            calls: AtomicUsize::new(0),
            drain_on_call: AtomicUsize::new(usize::MAX),
        });
        let current: Arc<dyn CurrentMemoryRetrievalContext> = provider.clone();
        state
            .cognitive_retrieval_context
            .set(current)
            .map_err(|_| ())
            .unwrap();
        let (ledger, sink) = sink_with_capacity(128);
        let sink = Arc::new(sink);
        state
            .cognitive_retrieval_learning
            .set(Arc::clone(&sink))
            .map_err(|_| ())
            .unwrap();
        registry
            .compare_and_transition(
                &owner,
                /*expected_generation*/ 1,
                AgentLifecycle::Running,
            )
            .unwrap();
        state.refresh_generation().unwrap();
        state.mark_runtime_prerequisites_ready().unwrap();
        state.mark_app_server_ready().unwrap();
        Self {
            state,
            registry,
            provider,
            sink,
            _ledger: ledger,
            _fleet: temp,
        }
    }

    async fn read(&self) -> CognitiveContextSnapshot {
        let response = self
            .state
            .response(
                /*request_id*/ 41,
                /*spawn_generation*/ 1,
                AgentdMethod::CognitiveContext {
                    query: "lemon".to_string(),
                    limit: 4,
                },
            )
            .await
            .unwrap();
        let AgentdPayload::CognitiveContext(snapshot) = response.payload else {
            panic!("real serving read failed: {:?}", response.payload);
        };
        snapshot
    }
}

fn ack_method(snapshot: &CognitiveContextSnapshot) -> AgentdMethod {
    AgentdMethod::CognitiveContextRevalidate {
        snapshot_digest: snapshot.snapshot_digest.clone(),
        read_digest: snapshot.read_digest.clone(),
        omitted_records: snapshot.omitted_records,
        items: snapshot.items.clone(),
        plan: snapshot.plan.clone(),
    }
}

#[tokio::test]
async fn dispatcher_read_post_io_fence_drops_preparation_without_append_or_lease() {
    let fixture = ServingFixture::new().await;
    // Source adds a post-preparation CURRENT observation. Drain at that
    // actual final awaited boundary, then exercise the original serving fence.
    fixture.provider.drain_on_call.store(3, Ordering::SeqCst);
    let response = fixture
        .state
        .response(
            /*request_id*/ 41,
            /*spawn_generation*/ 1,
            AgentdMethod::CognitiveContext {
                query: "lemon".to_string(),
                limit: 4,
            },
        )
        .await;
    assert!(
        matches!(
            &response,
            Err(AgentdError::Protocol(message))
                if message == "memory federation control is unavailable until this Agent generation is ready"
        ),
        "expected the existing serving-readiness rejection, got {response:?}"
    );
    assert_eq!(fixture.provider.calls.load(Ordering::SeqCst), 4);
    assert_eq!(fixture.sink.append_attempt_count(), 0);
    super::assert_only_preparations(&fixture.sink, 1);
    assert!(
        fixture
            .state
            .context_plans
            .leases
            .lock()
            .unwrap()
            .is_empty()
    );
}

#[tokio::test]
async fn dispatcher_ack_post_io_fence_prevents_learning_append() {
    let fixture = ServingFixture::new().await;
    let snapshot = fixture.read().await;
    assert_eq!(fixture.provider.calls.load(Ordering::SeqCst), 4);
    fixture.provider.drain_on_call.store(5, Ordering::SeqCst);
    let response = fixture
        .state
        .response(
            /*request_id*/ 900,
            /*spawn_generation*/ 1,
            ack_method(&snapshot),
        )
        .await;
    assert!(
        matches!(
            &response,
            Err(AgentdError::Protocol(message))
                if message == "memory federation control is unavailable until this Agent generation is ready"
        ),
        "expected the existing serving-readiness rejection, got {response:?}"
    );
    assert_eq!(fixture.provider.calls.load(Ordering::SeqCst), 6);
    assert_eq!(fixture.sink.append_attempt_count(), 0);
    super::assert_only_preparations(&fixture.sink, 1);
}

#[tokio::test]
async fn dispatcher_rechecks_real_generation_after_durable_ack_wait() {
    let fixture = ServingFixture::new().await;
    let snapshot = fixture.read().await;
    let RetrievalAppendPauseControl {
        entered,
        release,
        completed,
    } = fixture.sink.pause_next_append();
    let publication_id = fixture
        .state
        .context_plans
        .leases
        .lock()
        .unwrap()
        .values()
        .find(|entry| {
            entry.lease.wire_receipt_digest == snapshot.plan.as_ref().unwrap().plan_receipt_digest
        })
        .unwrap()
        .lease
        .publication_id;
    let owned = Arc::clone(&fixture.state);
    let method = ack_method(&snapshot);
    let ack = tokio::spawn(async move {
        owned
            .response(/*request_id*/ 900, /*spawn_generation*/ 1, method)
            .await
    });
    tokio::task::spawn_blocking(move || entered.recv_timeout(Duration::from_secs(5)))
        .await
        .unwrap()
        .unwrap();
    fixture
        .registry
        .compare_and_transition(
            &fixture.state.identity().agent_id,
            /*expected_generation*/ 2,
            AgentLifecycle::Draining,
        )
        .unwrap();
    release.send(()).unwrap();
    tokio::task::spawn_blocking(move || completed.recv_timeout(Duration::from_secs(5)))
        .await
        .unwrap()
        .unwrap();
    let response = ack.await.unwrap();
    assert!(
        matches!(
            &response,
            Err(AgentdError::Protocol(message))
                if message == "memory federation control is unavailable until this Agent generation is ready"
        ),
        "expected the existing serving-readiness rejection, got {response:?}"
    );
    assert_eq!(fixture.sink.append_attempt_count(), 1);
    let ledger = fixture.sink.snapshot_for_test();
    assert_eq!(ledger.records().len(), 2);
    super::assert_unexposed_preparation(&ledger.records()[0].event);
    let LedgerEvent::RetrievalAssignment(fact) = &ledger.records()[1].event else {
        panic!("real ACK did not retain its original retrieval fact");
    };
    assert!(fact.context_exposed);
    assert_eq!(
        fact.episode_id.as_str(),
        format!("retrieval-episode-v2:41:{publication_id}")
    );
}
