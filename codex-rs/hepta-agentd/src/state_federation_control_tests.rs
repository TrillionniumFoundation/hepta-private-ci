use std::fs;
use std::fs::OpenOptions;
#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;

use codex_hepta_cognitive_store::DurableCognitiveStore;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use sqlx::Connection;
use sqlx::SqliteConnection;

use super::*;
use crate::AgentdIdentity;
use crate::intuition_policy_serving::ServingProfile;
use crate::state::cognitive_owner::FederationControl;

struct Fixture {
    state: AgentdState,
    store: Arc<DurableCognitiveStore>,
    consumer: AgentId,
    _temp: tempfile::TempDir,
}

impl Fixture {
    async fn new() -> anyhow::Result<Self> {
        let temp = tempfile::tempdir()?;
        let root = temp.path().canonicalize()?;
        #[cfg(unix)]
        fs::set_permissions(&root, fs::Permissions::from_mode(/*mode*/ 0o700))?;
        let fleet_path = root.join("fleet");
        let fleet_root = HeptaFleetRoot::parse(fleet_path.clone())?;
        let registry = FleetRegistry::initialize(fleet_root.clone())?;
        let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
        let consumer = AgentId::parse("019153a4-3088-7e03-a56a-9b1964f75dd3")?;
        let workspace = root.join("owner-workspace");
        fs::create_dir(&workspace)?;
        let record = registry.register(AgentManifest::new(
            owner.clone(),
            WorkspaceBinding::new(&workspace, &fleet_root)?,
            ResourceBudget::local_default(),
        )?)?;
        let consumer_workspace = root.join("consumer-workspace");
        fs::create_dir(&consumer_workspace)?;
        registry.register(AgentManifest::new(
            consumer.clone(),
            WorkspaceBinding::new(&consumer_workspace, &fleet_root)?,
            ResourceBudget::local_default(),
        )?)?;
        registry.compare_and_transition(
            &owner,
            /*expected_generation*/ 0,
            AgentLifecycle::Starting,
        )?;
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
        let state = AgentdState::new_with_intuition_profile(
            identity,
            registry.clone(),
            /*event_capacity*/ 16,
            ServingProfile::Test,
        )?;
        let store = Arc::new(DurableCognitiveStore::open(&state.identity.layout).await?);
        state.attach_cognitive_store(Arc::clone(&store))?;
        state.mark_runtime_prerequisites_ready()?;
        registry.compare_and_transition(
            &owner,
            /*expected_generation*/ 1,
            AgentLifecycle::Running,
        )?;
        state.refresh_generation()?;
        state.mark_app_server_ready()?;
        Ok(Self {
            state,
            store,
            consumer,
            _temp: temp,
        })
    }

    fn control(&self) -> FederationControl {
        self.state
            .cognitive
            .lock()
            .expect("attached owner mutex")
            .as_ref()
            .expect("attached owner")
            .federation
            .clone()
    }

    fn access(&self) -> CognitiveAccess {
        CognitiveAccess::agent_private(self.state.identity.agent_id.clone())
    }

    fn request(&self) -> FederationGrantRequest {
        FederationGrantRequest {
            consumer_agent_id: self.consumer.clone(),
            scope: FederationGrantScope::new(
                CognitiveScope::AgentPrivate,
                Sha256Digest::for_bytes(b"fixture consumer workspace"),
            ),
            effective_at_unix_seconds: 100,
            expires_at_unix_seconds: 200,
        }
    }

    async fn connection(&self) -> Result<SqliteConnection, sqlx::Error> {
        let database_path = self
            .store
            .path()
            .to_str()
            .expect("fixture database path is UTF-8")
            .bytes()
            .map(|byte| format!("%{byte:02X}"))
            .collect::<String>();
        let database_url = format!("sqlite://{database_path}");
        assert_eq!(
            database_url
                .parse::<sqlx::sqlite::SqliteConnectOptions>()
                .expect("encoded existing filename")
                .get_filename(),
            self.store.path(),
        );
        let pool = codex_state::SqliteConfig::open_existing_lazy_durable_evidence_url(
            &database_url,
            sqlx::sqlite::SqlitePoolOptions::new().max_connections(/*max*/ 1),
        )?;
        let connection = pool.acquire().await?.detach();
        pool.close().await;
        Ok(connection)
    }
}

async fn counts(connection: &mut SqliteConnection) -> (i64, i64) {
    sqlx::query_as(
        "SELECT (SELECT COUNT(*) FROM memory_federation_events),
                (SELECT COUNT(*) FROM memory_federation_heads)",
    )
    .fetch_one(connection)
    .await
    .expect("actual committed event/head counts")
}

#[tokio::test]
async fn federation_rpc_grant_and_revoke_use_the_attached_generation() {
    let fixture = Fixture::new()
        .await
        .expect("Agentd and real Cognitive owner");
    let response = fixture
        .state
        .response(
            /*request_id*/ 1,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::MemoryFederationGrant {
                consumer_agent_id: fixture.consumer.clone(),
                owner_scope: crate::MemoryFederationScopeKind::AgentPrivate,
                lifetime_seconds: 60,
            },
        )
        .await
        .expect("original public grant route");
    let AgentdPayload::MemoryFederationCapability(granted) = response.payload else {
        panic!("grant capability response");
    };
    let statuses = fixture
        .store
        .list_federation_capabilities(/*limit*/ 8)
        .await
        .expect("same original owner observes the commit");
    assert_eq!(statuses.len(), 1);
    assert_eq!(
        serde_json::to_value(&granted).unwrap(),
        serde_json::to_value(federation_snapshot(statuses[0].clone()).unwrap()).unwrap()
    );
    let response = fixture
        .state
        .response(
            /*request_id*/ 2,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::MemoryFederationRevoke {
                capability_id: granted.capability_id.clone(),
            },
        )
        .await
        .expect("original public revoke route");
    let AgentdPayload::MemoryFederationCapability(revoked) = response.payload else {
        panic!("revoke capability response");
    };
    let status = fixture
        .store
        .federation_capability_status(statuses[0].capability.id())
        .await
        .unwrap()
        .expect("same capability remains");
    assert_eq!(status.state, FederationCapabilityState::Revoked);
    assert_eq!(
        serde_json::to_value(revoked).unwrap(),
        serde_json::to_value(federation_snapshot(status).unwrap()).unwrap()
    );
    let mut connection = fixture.connection().await.unwrap();
    assert_eq!(counts(&mut connection).await, (2, 1));
    assert!(!fixture.state.is_fenced().unwrap());
    connection.close().await.unwrap();
    fixture.store.as_ref().clone().close().await;
}

#[tokio::test]
async fn federation_capability_keeps_original_error_priority() {
    let fixture = Fixture::new().await.unwrap();
    let control = fixture.control();
    let wrong_owner = CognitiveAccess::agent_private(fixture.consumer.clone());
    let mut invalid = fixture.request();
    invalid.consumer_agent_id = fixture.state.identity.agent_id.clone();
    invalid.expires_at_unix_seconds = i64::MIN;
    let owner_access = fixture.access();
    for access in [&wrong_owner, &owner_access] {
        let original = fixture
            .store
            .grant_federated_recall(access, &invalid)
            .await
            .expect_err("original rejection");
        let narrowed = control
            .grant(access, &invalid)
            .await
            .expect_err("same rejection");
        assert_eq!(
            (format!("{narrowed:?}"), narrowed.to_string()),
            (format!("{original:?}"), original.to_string())
        );
    }
    let missing =
        FederationCapabilityId::parse(format!("federation:v1:{}", "0".repeat(/*n*/ 64))).unwrap();
    let original = fixture
        .store
        .revoke_federated_recall_by_id(&wrong_owner, &missing, /*revoked_at_unix_seconds*/ 150)
        .await
        .expect_err("missing status precedes owner validation");
    let narrowed = control
        .revoke_by_id(&wrong_owner, &missing, /*revoked_at_unix_seconds*/ 150)
        .await
        .expect_err("same missing status rejection");
    assert_eq!(
        (format!("{narrowed:?}"), narrowed.to_string()),
        (format!("{original:?}"), original.to_string())
    );
    let mut connection = fixture.connection().await.unwrap();
    assert_eq!(counts(&mut connection).await, (0, 0));
    connection.close().await.unwrap();
    fixture.store.as_ref().clone().close().await;
}

#[tokio::test]
async fn federation_grant_retains_the_complete_event_and_head_transaction() {
    let fixture = Fixture::new().await.unwrap();
    let control = fixture.control();
    let mut connection = fixture.connection().await.unwrap();
    sqlx::query(
        "CREATE TRIGGER fixture_reject_grant BEFORE INSERT ON memory_federation_heads
         BEGIN SELECT RAISE(ABORT, 'fixture rejects head insert'); END",
    )
    .execute(&mut connection)
    .await
    .unwrap();
    assert!(matches!(
        control.grant(&fixture.access(), &fixture.request()).await,
        Err(CognitiveStoreError::Unavailable(_))
    ));
    assert_eq!(counts(&mut connection).await, (0, 0));
    sqlx::query("DROP TRIGGER fixture_reject_grant")
        .execute(&mut connection)
        .await
        .unwrap();
    control
        .grant(&fixture.access(), &fixture.request())
        .await
        .unwrap();
    assert_eq!(counts(&mut connection).await, (1, 1));
    connection.close().await.unwrap();
    fixture.store.as_ref().clone().close().await;
}

#[tokio::test]
async fn federation_revoke_retains_the_complete_event_and_cas_transaction() {
    let fixture = Fixture::new().await.unwrap();
    let control = fixture.control();
    let capability = control
        .grant(&fixture.access(), &fixture.request())
        .await
        .unwrap();
    let before = control.status(capability.id()).await.unwrap();
    let mut connection = fixture.connection().await.unwrap();
    sqlx::query(
        "CREATE TRIGGER fixture_reject_revoke BEFORE UPDATE ON memory_federation_heads
         BEGIN SELECT RAISE(ABORT, 'fixture rejects head update'); END",
    )
    .execute(&mut connection)
    .await
    .unwrap();
    assert!(matches!(
        control
            .revoke_by_id(
                &fixture.access(),
                capability.id(),
                /*revoked_at_unix_seconds*/ 150,
            )
            .await,
        Err(CognitiveStoreError::Unavailable(_))
    ));
    assert_eq!(counts(&mut connection).await, (1, 1));
    assert_eq!(control.status(capability.id()).await.unwrap(), before);
    sqlx::query("DROP TRIGGER fixture_reject_revoke")
        .execute(&mut connection)
        .await
        .unwrap();
    control
        .revoke_by_id(
            &fixture.access(),
            capability.id(),
            /*revoked_at_unix_seconds*/ 150,
        )
        .await
        .unwrap();
    assert_eq!(counts(&mut connection).await, (2, 1));
    connection.close().await.unwrap();
    fixture.store.as_ref().clone().close().await;
}

#[tokio::test]
async fn federation_storage_failure_withdraws_read_and_control_together() {
    let fixture = Fixture::new().await.unwrap();
    fixture.store.as_ref().clone().close().await;
    let response = fixture
        .state
        .response(
            /*request_id*/ 1,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::MemoryFederationGrant {
                consumer_agent_id: fixture.consumer.clone(),
                owner_scope: crate::MemoryFederationScopeKind::AgentPrivate,
                lifetime_seconds: 60,
            },
        )
        .await
        .expect("existing unavailable payload");
    assert_eq!(
        serde_json::to_value(response.payload).unwrap(),
        serde_json::to_value(cognitive_control_unavailable()).unwrap()
    );
    assert!(fixture.state.cognitive.lock().unwrap().is_none());
    assert!(!fixture.state.is_fenced().unwrap());
}

#[tokio::test]
async fn federation_capability_retains_the_actual_store_fence_until_drop() {
    let Fixture {
        state,
        store,
        consumer: _,
        _temp,
    } = Fixture::new().await.unwrap();
    let control = state
        .cognitive
        .lock()
        .unwrap()
        .as_ref()
        .unwrap()
        .federation
        .clone();
    let second = OpenOptions::new()
        .read(true)
        .write(true)
        .open(
            state
                .identity
                .layout
                .cognitive_root()
                .join(".cognitive-store.lock"),
        )
        .expect("second independent open of the actual store lock inode");
    assert!(matches!(
        second.try_lock(),
        Err(std::fs::TryLockError::WouldBlock)
    ));
    store.as_ref().clone().close().await;
    drop(state);
    drop(store);
    assert!(matches!(
        second.try_lock(),
        Err(std::fs::TryLockError::WouldBlock)
    ));
    drop(control);
    second
        .try_lock()
        .expect("last owner view releases the actual lock");
}
