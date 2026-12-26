//! A single real recovered store is shared by the configured writer, Agentd
//! state and factory. Issuers/clock are controlled; no decoder is executed.

use std::sync::atomic::AtomicBool;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_memory::CognitiveRecoveryRequirement;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::ProductionAuthorityLease;
use codex_hepta_memory::ProductionAuthorityVerifier;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use std::assert_eq;

use super::*;
use crate::AgentdConfig;
use crate::NativeMemoryShadowStartV1;
use crate::native_memory_current_test_support::CurrentMemoryFixture;
use crate::native_memory_shadow_namespace::tests::files;
use crate::native_memory_shadow_namespace::tests::profile;
use crate::native_memory_test_support::Fixture;
use crate::native_memory_test_support::Verifier;
use crate::state::TestObjectiveClockCase as ClockCase;

#[path = "native_memory_registration_lease_fixture.rs"]
mod lease_fixture;

// A test host explicitly binds the distinct local lease and process generation.
// The default verifier continues to admit only the equal-generation profile.
struct RegisteredSourceVerifier {
    inner: Arc<Verifier>,
    authority: ProductionAuthorityLease,
    lease_generation: u64,
    spawn_generation: u64,
}

impl ProductionAuthorityVerifier for RegisteredSourceVerifier {
    fn verify(&self, authority: &ProductionAuthorityLease, owner: &AgentId) -> Result<(), String> {
        self.inner.verify(authority, owner)?;
        if authority != &self.authority {
            return Err("controlled registered source authority differs".into());
        }
        Ok(())
    }

    fn verify_sender_process_binding(
        &self,
        authority: &ProductionAuthorityLease,
        owner: &AgentId,
        lease_id: &str,
        lease_generation: u64,
        spawn_generation: u64,
    ) -> Result<(), String> {
        self.verify(authority, owner)?;
        if lease_id != "registered-source-test"
            || lease_generation != self.lease_generation
            || spawn_generation != self.spawn_generation
        {
            return Err("controlled registered source process binding differs".into());
        }
        Ok(())
    }
}

pub(super) struct FactoryFixture {
    pub(super) current: CurrentMemoryFixture,
    pub(super) source: Fixture,
    pub(super) writer: Arc<AgentdProductionWriterHost>,
    pub(super) registration: Arc<AgentdNativeMemoryRegistrationV1>,
    _config: AgentdConfig,
}

async fn factory_fixture() -> Result<FactoryFixture, String> {
    factory_fixture_with_document(crate::native_memory_test_support::controlled_document_bytes())
        .await
}

pub(super) async fn factory_fixture_with_document(
    document_bytes: Vec<u8>,
) -> Result<FactoryFixture, String> {
    let f = starting_factory_fixture(document_bytes).await?;
    let state = &f.current.objective.state;
    f.current
        .objective
        .registry
        .compare_and_transition(
            &state.identity().agent_id,
            /*expected_generation*/ 1,
            AgentLifecycle::Running,
        )
        .map_err(|error| error.to_string())?;
    state
        .refresh_generation()
        .map_err(|error| error.to_string())?;
    state
        .mark_app_server_ready()
        .map_err(|error| error.to_string())?;
    state
        .start_current_run_start_record(&f.current.objective.record)
        .map_err(|error| error.to_string())?;
    Ok(f)
}

pub(super) async fn starting_factory_fixture(
    document_bytes: Vec<u8>,
) -> Result<FactoryFixture, String> {
    starting_factory_fixture_with_lease_generation(document_bytes, /*lease_generation*/ 1).await
}

async fn starting_factory_fixture_with_lease_generation(
    document_bytes: Vec<u8>,
    lease_generation: u64,
) -> Result<FactoryFixture, String> {
    let owner_root = tempfile::tempdir().map_err(|error| error.to_string())?;
    let root = owner_root
        .path()
        .canonicalize()
        .map_err(|error| error.to_string())?;
    let fleet_path = root.join("fleet");
    let fleet = HeptaFleetRoot::parse(fleet_path.clone()).map_err(|error| error.to_string())?;
    let registry = FleetRegistry::initialize(fleet.clone()).map_err(|error| error.to_string())?;
    let workspace = root.join("workspace");
    std::fs::create_dir(&workspace).map_err(|error| error.to_string())?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")
        .map_err(|error| error.to_string())?;
    let manifest = AgentManifest::new(
        owner.clone(),
        WorkspaceBinding::new(&workspace, &fleet).map_err(|error| error.to_string())?,
        ResourceBudget::local_default(),
    )
    .map_err(|error| error.to_string())?;
    let record = registry
        .register(manifest)
        .map_err(|error| error.to_string())?;
    registry
        .compare_and_transition(
            &owner,
            /*expected_generation*/ 0,
            AgentLifecycle::Starting,
        )
        .map_err(|error| error.to_string())?;
    let config = AgentdConfig::load(
        fleet_path,
        owner.clone(),
        /*spawn_generation*/ 1,
        record.layout.home_root().to_path_buf(),
        record.layout.run_root().to_path_buf(),
        record.layout.home_root().to_path_buf(),
        workspace,
    )
    .map_err(|error| error.to_string())?;
    let store = CognitiveStore::open(&config.identity().layout)
        .await
        .map_err(|error| error.to_string())?;
    let verifier = Arc::new(Verifier(AtomicBool::default()));
    let authority = lease_fixture::authority_with_released_predecessors(
        &store,
        owner,
        lease_generation,
        Arc::clone(&verifier),
    )
    .await?;
    let anchor = store
        .recovery_anchor()
        .await
        .map_err(|error| error.to_string())?;
    store.close().await;
    let writer_verifier: Arc<dyn ProductionAuthorityVerifier> = if lease_generation == 1 {
        verifier.clone()
    } else {
        Arc::new(RegisteredSourceVerifier {
            inner: Arc::clone(&verifier),
            authority: authority.clone(),
            lease_generation,
            spawn_generation: config.identity().spawn_generation,
        })
    };
    let writer = Arc::new(
        AgentdProductionWriterHost::open(
            &config,
            CognitiveRecoveryRequirement::ExactCurrentCut(&anchor),
            authority,
            writer_verifier,
            "registered-source-test",
            lease_generation,
        )
        .await
        .map_err(|error| error.to_string())?,
    );
    let config = config
        .with_production_writer_host(Arc::clone(&writer))
        .map_err(|error| error.to_string())?;
    let state = Arc::new(
        AgentdState::new(
            config.identity().clone(),
            registry.clone(),
            /*event_capacity*/ 16,
        )
        .map_err(|error| error.to_string())?,
    );
    let cognitive = writer.cognitive_runtime();
    state
        .attach_cognitive_store(Arc::clone(
            cognitive
                .available_store()
                .ok_or_else(|| "test cognitive store unavailable".to_string())?,
        ))
        .map_err(|error| error.to_string())?;
    state
        .refresh_generation()
        .map_err(|error| error.to_string())?;
    state
        .mark_runtime_prerequisites_ready()
        .map_err(|error| error.to_string())?;
    let objective = crate::state::test_unadmitted_objective_fixture_with_state(
        ClockCase::Current,
        owner_root,
        registry,
        state,
    )
    .await?;
    let current = crate::native_memory_current_test_support::fixture_with_objective(objective)?;
    let mut source = crate::native_memory_test_support::fixture_with_document_bytes(
        tempfile::tempdir().map_err(|error| error.to_string())?,
        writer.writer(),
        verifier,
        document_bytes,
    )
    .await;
    source.config.output_width = 5;
    source.config.generation = writer.writer().generation();
    std::fs::create_dir_all(&source.config.checkpoint).map_err(|error| error.to_string())?;
    let manifest = serde_json::to_vec(&serde_json::json!({
        "roots": [source.claim.production.source_content_sha256.as_str()], "scope": source.config.scope,
    })).map_err(|error| error.to_string())?;
    std::fs::write(source.config.checkpoint.join("lineage.json"), &manifest)
        .map_err(|error| error.to_string())?;
    source.config.pins.manifest_sha256 = Digest32::of_bytes(&manifest).to_string();
    let registration = Arc::new(AgentdNativeMemoryRegistrationV1::new(
        Arc::clone(&current.ndu),
        current.tick.clone(),
    ));
    let config = config
        .with_native_memory_registration(Arc::clone(&registration))
        .map_err(|error| error.to_string())?;
    Ok(FactoryFixture {
        current,
        source,
        writer,
        registration,
        _config: config,
    })
}

pub(super) fn registered_source(f: &FactoryFixture) -> NativeMemorySourceConfigV1 {
    NativeMemorySourceConfigV1 {
        access: f.source.access.clone(),
        key: f.source.admission.query().key.clone(),
        claim: f.source.claim.clone(),
        model: f.source.config.clone(),
    }
}

pub(super) fn managed_tasks(
    registration: &AgentdNativeMemoryRegistrationV1,
    cancellation: &CancellationToken,
) -> Result<crate::RuntimeTasks, String> {
    let factory = registration
        .lifecycle()
        .map_err(|error| error.to_string())?;
    let mut tasks = crate::RuntimeTasks::new(
        cancellation.clone(),
        std::time::Duration::from_secs(/*secs*/ 3),
    )
    .map_err(|error| error.to_string())?;
    tasks
        .spawn_required(
            "native-memory-test-factory",
            factory
                .prepare_worker(cancellation.clone())
                .map_err(|error| error.to_string())?,
        )
        .map_err(|error| error.to_string())?;
    Ok(tasks)
}

#[tokio::test]
async fn installation_requires_no_admitted_run_and_runtime_drop_closes_live_factory_children() {
    let f = factory_fixture()
        .await
        .expect("current memory factory fixture");
    let state = &f.current.objective.state;
    let cancelled = state
        .response(
            /*request_id*/ 101,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::RunCancel {
                run_id: "run.current".into(),
                expected_revision: 1,
                reason: "registration-test".into(),
            },
        )
        .await
        .unwrap();
    let crate::AgentdPayload::RunCancellation(cancelled) = cancelled.payload else {
        panic!("expected actual run cancellation")
    };
    state
        .response(
            /*request_id*/ 102,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::RunReleaseClosed {
                run_id: "run.current".into(),
                expected_revision: cancelled.receipt.revision,
            },
        )
        .await
        .unwrap();
    assert!(f.registration.host().is_err());
    let runtime = CancellationToken::new();
    let lifetime = f
        .registration
        .attach(state, Arc::clone(&f.writer), &runtime)
        .unwrap();
    let _tasks = managed_tasks(&f.registration, &runtime).expect("required native factory worker");
    let host = f.registration.host().unwrap();
    let mut query = f
        .current
        .query("factory-later-run")
        .expect("current memory fixture operation");
    query.key = f.source.admission.query().key.clone();
    assert!(host.prepare_read("run.current", query.clone()).is_err());
    assert!(
        f.registration
            .attach(state, Arc::clone(&f.writer), &runtime)
            .is_err()
    );
    state
        .start_current_run_start_record(&f.current.objective.record)
        .unwrap();
    let prepared = host.prepare_read("run.current", query.clone()).unwrap();
    let signed = f
        .current
        .sign(prepared.binding().clone(), "factory-later-run")
        .expect("current memory fixture operation");
    let owner = host
        .open_shadow(
            prepared,
            &signed,
            registered_source(&f),
            files(f.source.temp.path(), NativeMemoryShadowStartV1::Bootstrap),
            profile(&f.source.config),
        )
        .await
        .unwrap();
    assert!(!runtime.is_cancelled());
    drop(lifetime);
    assert!(f.registration.host().is_err());
    assert!(host.prepare_read("run.current", query.clone()).is_err());
    assert!(owner.read(query).await.is_err());
    assert!(state.checked_current_objective("run.current").is_ok());
    // A required factory lifetime ending now propagates to the host.
    runtime.cancelled().await;
    assert!(runtime.is_cancelled());
}

#[tokio::test]
async fn factory_rejects_foreign_preparation_and_key_before_spending_grant() {
    let f = factory_fixture()
        .await
        .expect("current memory factory fixture");
    let state = &f.current.objective.state;
    let runtime = CancellationToken::new();
    let _lifetime = f
        .registration
        .attach(state, Arc::clone(&f.writer), &runtime)
        .unwrap();
    let _tasks = managed_tasks(&f.registration, &runtime).expect("required native factory worker");
    let host = f.registration.host().unwrap();
    let mut query = f
        .current
        .query("factory-exact-query")
        .expect("current memory fixture operation");
    query.key = f.source.admission.query().key.clone();
    // Same real owners, different enrolled host: equality of owner IDs alone
    // does not permit an opaque preparation to cross runtime handles.
    let prepared = f
        .current
        .host
        .prepare_read("run.current", query.clone())
        .unwrap();
    let signed = f
        .current
        .sign(prepared.binding().clone(), "foreign-preparation")
        .expect("current memory fixture operation");
    let before = f.current.authority.frontier().unwrap();
    assert!(
        host.open_shadow(
            prepared,
            &signed,
            registered_source(&f),
            files(f.source.temp.path(), NativeMemoryShadowStartV1::Bootstrap),
            profile(&f.source.config)
        )
        .await
        .is_err()
    );
    assert_eq!(f.current.authority.frontier().unwrap(), before);
    let prepared = host.prepare_read("run.current", query.clone()).unwrap();
    let signed = f
        .current
        .sign(prepared.binding().clone(), "wrong-source-key")
        .expect("current memory fixture operation");
    let mut source = registered_source(&f);
    source.key.relation = "another-repair".to_string();
    assert!(
        host.open_shadow(
            prepared,
            &signed,
            source,
            files(f.source.temp.path(), NativeMemoryShadowStartV1::Bootstrap),
            profile(&f.source.config)
        )
        .await
        .is_err()
    );
    assert_eq!(f.current.authority.frontier().unwrap(), before);
    let prepared = host.prepare_read("run.current", query.clone()).unwrap();
    let signed = f
        .current
        .sign(prepared.binding().clone(), "correct-source-key")
        .expect("current memory fixture operation");
    let owner = host
        .open_shadow(
            prepared,
            &signed,
            registered_source(&f),
            files(f.source.temp.path(), NativeMemoryShadowStartV1::Bootstrap),
            profile(&f.source.config),
        )
        .await
        .unwrap();
    let mut substitute = query.clone();
    substitute.request_id = crate::native_memory_current_test_support::id("different-read")
        .expect("stable test request id");
    assert!(owner.read(substitute).await.is_err());
    runtime.cancel();
    assert!(f.registration.host().is_err());
    assert!(host.prepare_read("run.current", query.clone()).is_err());
    assert!(owner.read(query).await.is_err());
    assert!(state.checked_current_objective("run.current").is_ok());
}

#[tokio::test]
async fn registration_preserves_distinct_authenticated_process_and_writer_generations() {
    let f = starting_factory_fixture_with_lease_generation(
        crate::native_memory_test_support::controlled_document_bytes(),
        /*lease_generation*/ 7,
    )
    .await
    .expect("independently bound recovered writer fixture");
    let state = &f.current.objective.state;
    let source_writer = f.writer.writer();
    assert_eq!(
        (
            f.writer.spawn_generation(),
            source_writer.generation(),
            state.identity().spawn_generation,
        ),
        (1, 7, 1)
    );
    // Possession of a source lease alone still cannot authorize this split.
    assert!(
        f.source
            .verifier
            .verify_sender_process_binding(
                source_writer.authority(),
                source_writer.owner_agent_id(),
                source_writer.lease_id(),
                source_writer.generation(),
                state.identity().spawn_generation,
            )
            .is_err()
    );
    let runtime = CancellationToken::new();
    let _lifetime = f
        .registration
        .attach(state, Arc::clone(&f.writer), &runtime)
        .expect("registration must use the authenticated process generation");
    assert!(f.registration.host().is_ok());

    // Model/source generations remain bound to the durable writer lease.
    let cell = AgentdNativeMemoryCell::from_registered_source(
        Arc::clone(&source_writer),
        registered_source(&f),
        f.source.admission.query(),
        runtime.child_token(),
    )
    .await
    .expect("the model retains the exact durable writer generation");
    assert_eq!(cell.backend_dispatch_attempts(), 0);
    let mut wrong_model_generation = registered_source(&f);
    wrong_model_generation.model.generation = state.identity().spawn_generation;
    assert!(matches!(
        AgentdNativeMemoryCell::from_registered_source(
            source_writer,
            wrong_model_generation,
            f.source.admission.query(),
            runtime.child_token(),
        )
        .await,
        Err(NativeMemoryError::Rejected(reason))
            if reason == "native model generation differs from writer"
    ));
}
