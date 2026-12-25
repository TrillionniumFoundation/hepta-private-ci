use pretty_assertions::assert_eq;
use std::fs;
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

use super::current_ready_running_generation;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdState;
use crate::intuition_policy_serving::ServingProfile;

struct Fixture {
    state: AgentdState,
    registry: FleetRegistry,
    _temp: tempfile::TempDir,
}

fn starting_fixture() -> anyhow::Result<Fixture> {
    let temp = tempfile::tempdir()?;
    let root = temp.path().canonicalize()?;
    fs::set_permissions(&root, fs::Permissions::from_mode(/*mode*/ 0o700))?;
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
        registry.clone(),
        /*event_capacity*/ 16,
        ServingProfile::Test,
    )?;
    Ok(Fixture {
        state,
        registry,
        _temp: temp,
    })
}

async fn attach_core_store(state: &AgentdState) -> anyhow::Result<()> {
    fs::set_permissions(
        &state.identity().home_root,
        fs::Permissions::from_mode(/*mode*/ 0o700),
    )?;
    let store = DurableCognitiveStore::open(&state.identity().layout).await?;
    state.attach_cognitive_store(Arc::new(store))?;
    state.mark_runtime_prerequisites_ready()?;
    Ok(())
}

async fn ready_running_fixture() -> anyhow::Result<Fixture> {
    let fixture = starting_fixture()?;
    fixture.registry.compare_and_transition(
        &fixture.state.identity().agent_id,
        /*expected_generation*/ 1,
        AgentLifecycle::Running,
    )?;
    fixture.state.refresh_generation()?;
    attach_core_store(&fixture.state).await?;
    fixture.state.mark_app_server_ready()?;
    Ok(fixture)
}

#[tokio::test]
async fn ready_running_generation_tracks_actual_fleet_and_core_readiness() -> anyhow::Result<()> {
    let fixture = starting_fixture()?;
    let state = &fixture.state;
    assert_eq!(
        (
            state.identity().spawn_generation,
            state.current_generation()?,
            current_ready_running_generation(state),
        ),
        (1, 1, None),
    );
    fixture.registry.compare_and_transition(
        &state.identity().agent_id,
        /*expected_generation*/ 1,
        AgentLifecycle::Running,
    )?;
    assert_eq!(
        (
            state.current_generation()?,
            current_ready_running_generation(state)
        ),
        (2, None),
    );
    attach_core_store(state).await?;
    assert_eq!(current_ready_running_generation(state), None);
    state.mark_app_server_ready()?;
    assert_eq!(
        (
            state.identity().spawn_generation,
            state.current_generation()?,
            current_ready_running_generation(state),
        ),
        (1, 2, Some(2)),
    );
    Ok(())
}

#[tokio::test]
async fn ready_running_generation_rejects_actual_draining_and_stopped() -> anyhow::Result<()> {
    let fixture = ready_running_fixture().await?;
    let state = &fixture.state;
    assert_eq!(current_ready_running_generation(state), Some(2));
    fixture.registry.compare_and_transition(
        &state.identity().agent_id,
        /*expected_generation*/ 2,
        AgentLifecycle::Draining,
    )?;
    state.refresh_generation()?;
    assert_eq!(
        (
            state.current_generation()?,
            current_ready_running_generation(state)
        ),
        (3, None),
    );
    fixture.registry.compare_and_transition(
        &state.identity().agent_id,
        /*expected_generation*/ 3,
        AgentLifecycle::Stopped,
    )?;
    assert!(matches!(
        state.refresh_generation(),
        Err(AgentdError::GenerationFenced(_))
    ));
    assert_eq!(current_ready_running_generation(state), None);
    Ok(())
}

#[tokio::test]
async fn ready_running_generation_rejects_local_drain_and_fence_without_epoch_change()
-> anyhow::Result<()> {
    let draining = ready_running_fixture().await?;
    assert_eq!(current_ready_running_generation(&draining.state), Some(2));
    draining.state.mark_draining()?;
    assert_eq!(
        (
            draining.state.current_generation()?,
            current_ready_running_generation(&draining.state),
        ),
        (2, None),
    );

    let fenced = ready_running_fixture().await?;
    assert_eq!(current_ready_running_generation(&fenced.state), Some(2));
    fenced.state.mark_fenced();
    assert_eq!(
        (
            fenced.state.current_generation()?,
            fenced.state.is_fenced()?,
            current_ready_running_generation(&fenced.state),
        ),
        (2, true, None),
    );
    Ok(())
}
