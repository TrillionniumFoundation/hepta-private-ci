//! Reopen the original registered Agentd identity and existing AuthBus stores.
//! The known development ingress key signs only the new task. It has no model
//! selector or activation role, and existing trust/checkpoints are not rewritten.
use super::*;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_paths::HeptaFleetRoot;
use ed25519_dalek::SigningKey;
use tokio_util::sync::CancellationToken;
use wire::require;

pub(super) async fn reopen(export: &WarmExport) -> PipelineResult<Fixture> {
    require(export.authbus_root.is_absolute() && export.authbus_root.canonicalize()? == export.authbus_root,
        "existing canonical original AuthBus root")?;
    let fleet = HeptaFleetRoot::parse(export.authbus_root.join("fleet"))?;
    let registry = FleetRegistry::open_existing(fleet.clone())?;
    let agent = AgentId::parse(&export.agent_id)?;
    let record = registry.load_agent(&agent)?;
    let identity = AgentdIdentity { agent_id: agent, spawn_generation: 1, fleet_root: fleet.as_path().to_path_buf(),
        workspace: record.manifest.workspace.as_path().to_path_buf(), resources: record.manifest.resources,
        home_root: record.layout.home_root().to_path_buf(), run_root: record.layout.run_root().to_path_buf(),
        control_socket: record.layout.agentd_control_socket().to_path_buf(), app_server_socket: record.layout.app_server_socket().to_path_buf(),
        layout: record.layout };
    require(identity.workspace == export.authbus_root.join("workspace"), "same original workspace")?;
    let trust_file = identity.home_root.join("text-trust.json");
    let checkpoint_file = export.authbus_root.join("authbus-replay-checkpoint.json");
    wire::bytes(&trust_file)?;
    wire::bytes(&checkpoint_file)?;
    let state = Arc::new(AgentdState::new_with_intuition_profile(identity, registry.clone(), 16, ServingProfile::Development)?);
    state.refresh_generation()?;
    let cognitive = codex_hepta_cognitive_store::DurableCognitiveStore::open(&state.identity().layout).await?;
    state.attach_cognitive_store(Arc::new(cognitive))?;
    state.mark_runtime_prerequisites_ready()?;
    state.mark_app_server_ready()?;
    let host = crate::authbus_ingress::TextIngress::open(state.identity(), trust_file.clone(), checkpoint_file.clone()).await?;
    require(state.authbus.set(Arc::new(host)).is_ok(), "cold original AuthBus host attached once")?;
    Ok(Fixture { _temp: tempfile::tempdir()?, state, registry, key: SigningKey::from_bytes(&[55; 32]), trust_file, checkpoint_file })
}

pub(super) async fn attach_existing(fixture: &Fixture, owner: Arc<AgentdObjectiveInputOwnerV1>) -> PipelineResult<(
    AgentdClient, CancellationToken, tokio::task::JoinHandle<Result<(), crate::AgentdError>>)> {
    let identity = fixture.state.identity();
    let path = identity.home_root.join("objective-capture-profile.json");
    wire::bytes(&path)?;
    let host = crate::objective_runtime::ObjectiveRuntimeHost::open(identity, &path)?;
    require(fixture.state.objective_runtime.set(Arc::new(host)).is_ok()
        && fixture.state.objective_input_owner.set(owner).is_ok(), "cold original objective host attached once")?;
    let cancellation = CancellationToken::new();
    let server = AgentdControlServer::bind(identity.control_socket.clone(), Arc::clone(&fixture.state), cancellation.clone()).await?;
    let task = tokio::spawn(server.run());
    let client = AgentdClient::new(identity.control_socket.clone(), identity.agent_id.clone(), identity.spawn_generation)?;
    Ok((client, cancellation, task))
}
