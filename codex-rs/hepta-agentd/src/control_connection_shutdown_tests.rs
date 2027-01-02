use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;

use super::*;

#[tokio::test]
async fn shutdown_joins_an_admitted_connection_and_releases_its_state() {
    let directory = tempfile::tempdir().expect("temporary control fixture");
    let fleet_path = directory.path().join("fleet");
    let fleet_root = HeptaFleetRoot::parse(fleet_path.clone()).expect("fleet root");
    let registry = FleetRegistry::initialize(fleet_root.clone()).expect("fleet registry");
    let workspace = directory.path().join("workspace");
    std::fs::create_dir(&workspace).expect("workspace");
    let workspace = workspace.canonicalize().expect("absolute workspace");
    let binding = WorkspaceBinding::new(&workspace, &fleet_root).expect("workspace binding");
    let agent_id =
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13").expect("fixed test agent");
    let manifest = AgentManifest::new(agent_id.clone(), binding, ResourceBudget::local_default())
        .expect("agent manifest");
    let record = registry.register(manifest).expect("registered agent");
    registry
        .compare_and_transition(&agent_id, 0, AgentLifecycle::Starting)
        .expect("starting generation");
    std::fs::create_dir_all(record.layout.home_root()).expect("agent home");
    std::fs::create_dir_all(record.layout.run_root()).expect("agent run directory");
    let socket = directory.path().join("control.sock");
    let state = Arc::new(
        AgentdState::new(
            crate::AgentdIdentity {
                agent_id,
                layout: record.layout.clone(),
                spawn_generation: 1,
                fleet_root: fleet_path,
                workspace,
                resources: record.manifest.resources,
                home_root: record.layout.home_root().to_path_buf(),
                run_root: record.layout.run_root().to_path_buf(),
                control_socket: socket.clone(),
                app_server_socket: record.layout.app_server_socket().to_path_buf(),
            },
            registry,
            8,
        )
        .expect("control state"),
    );
    let weak_state = Arc::downgrade(&state);
    let cancellation = CancellationToken::new();
    let server =
        AgentdControlServer::bind(socket.clone(), Arc::clone(&state), cancellation.clone())
            .await
            .expect("control socket bind");
    let permits = Arc::clone(&server.connections);
    let running = tokio::spawn(server.run());
    let mut client = UnixStream::connect(socket).await.expect("control client");
    // An incomplete frame has no request and cannot start an external effect.
    client.write_all(b"{").await.expect("partial frame");
    timeout(IO_TIMEOUT, async {
        while permits.available_permits() == CONNECTION_CAPACITY {
            tokio::task::yield_now().await;
        }
    })
    .await
    .expect("original bounded connection admission");
    drop(state);
    cancellation.cancel();
    // The existing production task host grants three seconds to stop; the
    // connection keeps its original two-second envelope within that bound.
    let result = timeout(Duration::from_secs(3), running)
        .await
        .expect("original runtime shutdown grace")
        .expect("control task join");
    // The source runtime reports the accepted frame's real timeout, so an
    // original source-capture join cannot acknowledge an incomplete request.
    // Both original timers are bounded by the same two-second envelope; a
    // delayed poll may observe either exact transport timeout first.
    assert!(
        matches!(
            &result,
            Err(AgentdError::Protocol(message))
                if matches!(
                    message.as_str(),
                    "agentd control connection timed out"
                        | "agentd control request frame timed out"
                )
        ),
        "incomplete control frame must report its original timeout: {result:?}"
    );
    assert_eq!(permits.available_permits(), CONNECTION_CAPACITY);
    assert!(weak_state.upgrade().is_none());
    let mut reply = Vec::new();
    client
        .read_to_end(&mut reply)
        .await
        .expect("closed connection");
    assert!(reply.is_empty());
}
