use std::error::Error;
use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;
use std::time::Duration;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use codex_uds::UnixListener;
use codex_uds::UnixStream;
use tokio::io::AsyncBufReadExt;
use tokio::io::AsyncWriteExt;
use tokio::io::BufReader;
use tokio::sync::Semaphore;
use tokio::time::timeout;
use tokio_util::sync::CancellationToken;

use super::AgentdControlServer;
use super::prepare_socket;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdPayload;
use crate::AgentdRequest;
use crate::AgentdResponse;
use crate::AgentdState;

type TestResult = Result<(), Box<dyn Error>>;

fn fixture() -> anyhow::Result<(tempfile::TempDir, Arc<AgentdState>)> {
    // Darwin sockaddr_un is short. Keep /tmp as the default and use the existing
    // private Linux socket root when selected; canonicalize only Fleet state.
    #[cfg(target_os = "linux")]
    let socket_tmp = std::env::var_os("CODEX_BAZEL_LINUX_SOCKET_TMPDIR").map_or_else(
        || std::path::PathBuf::from("/tmp"),
        std::path::PathBuf::from,
    );
    #[cfg(not(target_os = "linux"))]
    let socket_tmp = std::path::PathBuf::from("/tmp");
    let temp = tempfile::Builder::new()
        .prefix("ad")
        .tempdir_in(socket_tmp)?;
    let root = temp.path().canonicalize()?;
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
    let state = AgentdState::new(identity, registry, /*event_capacity*/ 16)?;
    Ok((temp, Arc::new(state)))
}

#[tokio::test]
async fn retired_control_server_removes_its_owned_socket() -> anyhow::Result<()> {
    let (temp, state) = fixture()?;
    let socket = temp.path().join("control.sock");
    let server = AgentdControlServer::bind(socket.clone(), state, CancellationToken::new()).await?;
    assert!(fs::symlink_metadata(&socket).is_ok());
    drop(server);
    assert!(matches!(
        fs::symlink_metadata(&socket),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound
    ));
    Ok(())
}

#[tokio::test]
async fn preflight_reclaims_only_stale_socket_and_permits_exclusive_rebind() -> TestResult {
    let temp = tempfile::tempdir()?;
    let socket = temp.path().join("stale-agentd-control");
    let retired = UnixListener::bind(&socket).await?;
    drop(retired);

    prepare_socket(&socket).await?;
    assert!(
        !socket.exists(),
        "only the abandoned socket may be unlinked"
    );
    let _rebound = UnixListener::bind(&socket).await?;
    Ok(())
}

#[tokio::test]
async fn preflight_rejects_live_control_listener() -> TestResult {
    let temp = tempfile::tempdir()?;
    let socket = temp.path().join("live-agentd-control");
    let _live = UnixListener::bind(&socket).await?;

    assert!(
        matches!(prepare_socket(&socket).await, Err(AgentdError::Io(_))),
        "a running control listener must retain exclusive ownership"
    );
    assert!(
        socket.exists(),
        "preflight must preserve the active rendezvous"
    );
    Ok(())
}

#[tokio::test]
async fn preflight_preserves_unrelated_regular_file() -> TestResult {
    let temp = tempfile::tempdir()?;
    let socket = temp.path().join("reserved-agentd-control");
    std::fs::write(&socket, b"not a control socket")?;

    assert!(
        matches!(prepare_socket(&socket).await, Err(AgentdError::Io(_))),
        "a regular file cannot be reclaimed as a stale control socket"
    );
    assert_eq!(std::fs::read(&socket)?, b"not a control socket");
    Ok(())
}

#[tokio::test]
async fn retired_control_server_preserves_a_successor_socket() -> anyhow::Result<()> {
    let (temp, state) = fixture()?;
    let socket = temp.path().join("control.sock");
    let server = AgentdControlServer::bind(socket.clone(), state, CancellationToken::new()).await?;
    fs::remove_file(&socket)?;
    let mut successor = UnixListener::bind(&socket).await?;
    drop(server);
    let connected = timeout(Duration::from_secs(1), UnixStream::connect(&socket)).await??;
    timeout(Duration::from_secs(1), successor.accept()).await??;
    drop(connected);
    Ok(())
}

#[tokio::test]
async fn retired_control_server_preserves_a_replacement_file() -> anyhow::Result<()> {
    let (temp, state) = fixture()?;
    let socket = temp.path().join("control.sock");
    let server = AgentdControlServer::bind(socket.clone(), state, CancellationToken::new()).await?;
    fs::remove_file(&socket)?;
    fs::write(&socket, b"successor-owned content")?;
    drop(server);
    assert_eq!(fs::read(&socket)?, b"successor-owned content");
    Ok(())
}

#[tokio::test]
async fn retired_control_server_preserves_a_replacement_symlink() -> anyhow::Result<()> {
    let (temp, state) = fixture()?;
    let socket = temp.path().join("control.sock");
    let target = temp.path().join("replacement-owner");
    fs::write(&target, b"replacement target")?;
    let server = AgentdControlServer::bind(socket.clone(), state, CancellationToken::new()).await?;
    fs::remove_file(&socket)?;
    std::os::unix::fs::symlink(&target, &socket)?;
    drop(server);
    assert_eq!(fs::read_link(&socket)?, target);
    assert_eq!(fs::read(&target)?, b"replacement target");
    Ok(())
}

#[tokio::test]
async fn retired_control_server_tolerates_an_already_removed_socket() -> anyhow::Result<()> {
    let (temp, state) = fixture()?;
    let socket = temp.path().join("control.sock");
    let server = AgentdControlServer::bind(socket.clone(), state, CancellationToken::new()).await?;
    fs::remove_file(&socket)?;
    drop(server);
    assert!(matches!(
        fs::symlink_metadata(&socket),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound
    ));
    Ok(())
}

async fn wait_for_available_connections(connections: &Semaphore, expected: usize) -> TestResult {
    timeout(Duration::from_secs(1), async {
        while connections.available_permits() != expected {
            tokio::task::yield_now().await;
        }
    })
    .await?;
    Ok(())
}

#[tokio::test]
async fn control_shutdown_joins_an_accepted_health_request() -> TestResult {
    let (temp, state) = fixture()?;
    let socket = temp.path().join("control.sock");
    let cancellation = CancellationToken::new();
    let server = AgentdControlServer::bind(socket.clone(), state, cancellation.clone()).await?;
    let connections = Arc::clone(&server.connections);
    let mut server_task = tokio::spawn(server.run());
    let mut peer = UnixStream::connect(&socket).await?;
    wait_for_available_connections(&connections, super::CONNECTION_CAPACITY - 1).await?;

    cancellation.cancel();
    assert!(
        timeout(Duration::from_millis(50), &mut server_task)
            .await
            .is_err(),
        "the control owner must wait for the accepted request"
    );
    let mut request = serde_json::to_vec(&AgentdRequest::health(
        /*request_id*/ 7, /*spawn_generation*/ 1,
    ))?;
    request.push(b'\n');
    peer.write_all(&request).await?;
    let mut response = String::new();
    timeout(
        Duration::from_secs(1),
        BufReader::new(peer).read_line(&mut response),
    )
    .await??;
    let response: AgentdResponse = serde_json::from_str(&response)?;
    assert_eq!(response.request_id, 7);
    assert!(matches!(response.payload, AgentdPayload::Health(_)));
    let completion = timeout(Duration::from_secs(1), server_task).await??;
    completion?;
    assert_eq!(connections.available_permits(), super::CONNECTION_CAPACITY);
    Ok(())
}

#[tokio::test]
async fn aborted_control_owner_cancels_its_accepted_connection() -> TestResult {
    let (temp, state) = fixture()?;
    let socket = temp.path().join("control.sock");
    let server = AgentdControlServer::bind(socket.clone(), state, CancellationToken::new()).await?;
    let connections = Arc::clone(&server.connections);
    let server_task = tokio::spawn(server.run());
    let _peer = UnixStream::connect(&socket).await?;
    wait_for_available_connections(&connections, super::CONNECTION_CAPACITY - 1).await?;

    server_task.abort();
    let stopped = timeout(Duration::from_secs(1), server_task)
        .await?
        .expect_err("the explicitly aborted owner must report cancellation");
    assert!(stopped.is_cancelled());
    wait_for_available_connections(&connections, super::CONNECTION_CAPACITY).await?;
    Ok(())
}

#[tokio::test]
async fn control_shutdown_reports_an_accepted_connection_failure() -> TestResult {
    let (temp, state) = fixture()?;
    let socket = temp.path().join("control.sock");
    let cancellation = CancellationToken::new();
    let server = AgentdControlServer::bind(socket.clone(), state, cancellation.clone()).await?;
    let connections = Arc::clone(&server.connections);
    let server_task = tokio::spawn(server.run());
    let peer = UnixStream::connect(&socket).await?;
    wait_for_available_connections(&connections, super::CONNECTION_CAPACITY - 1).await?;

    drop(peer);
    cancellation.cancel();
    let completion = timeout(Duration::from_secs(1), server_task).await??;
    assert!(matches!(
        completion,
        Err(AgentdError::Protocol(message))
            if message == "agentd control request must be one bounded newline JSON frame"
    ));
    assert_eq!(connections.available_permits(), super::CONNECTION_CAPACITY);
    Ok(())
}
