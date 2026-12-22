use std::fs;
#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;

use codex_hepta_cognitive_store::DurableCognitiveStore;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

use super::*;
use crate::AgentdIdentity;
use crate::intuition_policy_serving::ServingProfile;
use crate::state::AgentdState;

async fn fixture() -> anyhow::Result<(tempfile::TempDir, AgentdState, Arc<DurableCognitiveStore>)> {
    let temp = tempfile::tempdir()?;
    let root = temp.path().canonicalize()?;
    #[cfg(unix)]
    fs::set_permissions(&root, fs::Permissions::from_mode(0o700))?;
    let fleet_path = root.join("fleet");
    let fleet_root = HeptaFleetRoot::parse(fleet_path.clone())?;
    let registry = FleetRegistry::initialize(fleet_root.clone())?;
    let workspace = root.join("workspace");
    fs::create_dir(&workspace)?;
    let agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    let manifest = AgentManifest::new(
        agent_id.clone(),
        WorkspaceBinding::new(&workspace, &fleet_root)?,
        ResourceBudget::local_default(),
    )?;
    let record = registry.register(manifest)?;
    registry.compare_and_transition(
        &agent_id,
        /*expected_generation*/ 0,
        AgentLifecycle::Starting,
    )?;
    let identity = AgentdIdentity {
        agent_id,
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
        registry,
        /*event_capacity*/ 16,
        ServingProfile::Test,
    )?;
    let store = Arc::new(DurableCognitiveStore::open(&state.identity.layout).await?);
    state.attach_cognitive_store(store.clone())?;
    Ok((temp, state, store))
}

#[tokio::test]
async fn native_boundary_preserves_the_live_owner_and_does_not_enter_recovery() {
    let (_temp, state, store) = fixture().await.expect("real cognitive owner");
    let before = store
        .recovery_anchor()
        .await
        .expect("original store anchor");
    let error = state
        .cognitive_error_response(
            /*request_id*/ 1,
            /*current_generation*/ 1,
            CognitiveStoreError::NativeBoundary(
                "native revision reply binding differs".to_string(),
            ),
        )
        .expect_err("native integrity failure must remain an error");
    assert!(
        matches!(error, AgentdError::CognitiveStore(CognitiveStoreError::NativeBoundary(message))
        if message == "native revision reply binding differs")
    );
    let retained = state
        .cognitive
        .lock()
        .expect("owner lock")
        .clone()
        .expect("owner retained");
    assert!(Arc::ptr_eq(&retained.read_store, &store));
    assert!(!state.is_fenced().expect("generation remains unfenced"));
    assert_eq!(
        store
            .recovery_anchor()
            .await
            .expect("unchanged store anchor"),
        before
    );
}

#[tokio::test]
async fn original_corrupt_error_still_releases_the_owner_for_existing_recovery() {
    let (_temp, state, _store) = fixture().await.expect("real cognitive owner");
    state
        .cognitive_error_response(
            /*request_id*/ 1,
            /*current_generation*/ 1,
            CognitiveStoreError::Corrupt("original storage corruption".to_string()),
        )
        .expect("existing unavailable response");
    assert!(state.cognitive.lock().expect("owner lock").is_none());
}
