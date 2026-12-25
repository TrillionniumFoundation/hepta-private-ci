#![cfg(unix)]

use std::io::Read;
use std::io::Write;
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_supervisor::SupervisordClient;

const AGENT_ID: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn product_binary_is_single_instance_owner_only_and_bad_frames_are_isolated() -> Result<()> {
    let (temp, root) = daemon_product_tempdir()?;
    let _temp = if std::env::var_os("HEPTA_KEEP_SUPERVISOR_FIXTURE_ROOTS").is_some() {
        eprintln!("SUPERVISOR_DAEMON_FIXTURE_ROOT={}", temp.keep().display());
        None
    } else {
        Some(temp)
    };
    let fleet_root = HeptaFleetRoot::parse(root.join("fleet"))?;
    let registry = FleetRegistry::initialize(fleet_root.clone())?;
    ensure!(
        registry.layout().supervisor_socket().as_os_str().len() < 104,
        "test socket exceeds portable Unix limit; select a shorter HEPTA_TEST_SOCKET_TMPDIR: {}",
        registry.layout().supervisor_socket().display()
    );
    let workspace = root.join("workspace");
    std::fs::create_dir(&workspace)?;
    let workspace = workspace.canonicalize()?;
    let agent_id = AgentId::parse(AGENT_ID).map_err(anyhow::Error::msg)?;
    registry.register(AgentManifest::new(
        agent_id.clone(),
        WorkspaceBinding::new(workspace, &fleet_root)?,
        ResourceBudget::local_default(),
    )?)?;

    let module_id = codex_hepta_types::StableId::new("optional.fixture")?;
    let module_generation = codex_hepta_types::Generation::new(7)?;
    {
        let mut owner = codex_hepta_supervisor::DurableRuntimeModuleSupervisorV1::open(
            registry.layout().runtime_module_supervisor_state(),
        )?;
        owner.register_bootstrap(codex_hepta_control_plane::RuntimeModuleAbiV1 {
            module_id: module_id.clone(),
            owner_id: codex_hepta_types::StableId::new("fixture-owner")?,
            generation: module_generation,
            implementation_digest: codex_hepta_types::Digest32::of_bytes(b"fixture image"),
            candidate_artifact_digest: codex_hepta_types::Digest32::of_bytes(b"fixture candidate"),
            predecessor_generation: None,
            rollback_predecessor_digest: codex_hepta_types::Digest32::ZERO,
            state_class: codex_hepta_control_plane::RuntimeModuleStateClassV1::Stateful,
            dependencies: vec![],
            input_ports: vec![],
            output_ports: vec![],
            authoritative_domains: Default::default(),
            effect_scope: Default::default(),
        })?;
    }
    let durable_before = std::fs::read(registry.layout().runtime_module_supervisor_state())?;
    let mut daemon = DaemonChild::spawn(fleet_root.as_path())?;
    let client = wait_for_daemon(&registry).await?;
    let health = client.health().await.context("initial daemon health")?;
    ensure!(health.ready && health.registered_agents == 1);
    let initial_epoch = health.supervisor_epoch;
    let selected = client
        .runtime_module_selection(module_id.to_string())
        .await?;
    ensure!(selected.selected.as_ref().map(|binding| binding.generation) == Some(7));
    ensure!(
        std::fs::read(registry.layout().runtime_module_supervisor_state())? == durable_before,
        "selection reads mutated the owner"
    );
    let missing = client
        .runtime_module_selection("not.registered".to_string())
        .await?;
    ensure!(missing.selected.is_none());
    ensure!(
        client
            .runtime_module_selection("../bad".to_string())
            .await
            .is_err()
    );
    let original_fence = client.snapshot(agent_id.clone()).await?.control_fence;
    let stop = tokio_util::sync::CancellationToken::new();
    let measured = client.observe_current(&original_fence, &stop).await?;
    ensure!(measured.agent.control_fence == original_fence);
    ensure!(!measured.atomic_snapshot && !measured.independently_attested);
    ensure!(!measured.production_accepted);
    ensure!(
        std::fs::metadata(registry.layout().supervisor_socket())?
            .permissions()
            .mode()
            & 0o777
            == 0o600
    );
    ensure!(
        std::fs::metadata(registry.layout().supervisor_lock())?
            .permissions()
            .mode()
            & 0o777
            == 0o600
    );

    let second = Command::new(codex_utils_cargo_bin::cargo_bin("hepta-supervisord")?)
        .arg("--fleet-root")
        .arg(fleet_root.as_path())
        .output()?;
    ensure!(
        !second.status.success(),
        "a second daemon acquired the fleet"
    );

    let malformed = send_bounded_frame(registry.layout().supervisor_socket(), b"{bad json}\n")?;
    assert_wire_error(&malformed, /*request_id*/ 0, "invalid_frame")?;
    let old_schema = send_bounded_frame(
        registry.layout().supervisor_socket(),
        br#"{"schema_version":1,"request_id":9,"method":{"type":"health"}}
"#,
    )?;
    assert_wire_error(&old_schema, /*request_id*/ 9, "unsupported_schema")?;
    let zero_request = send_bounded_frame(
        registry.layout().supervisor_socket(),
        br#"{"schema_version":2,"request_id":0,"method":{"type":"health"}}
"#,
    )?;
    assert_wire_error(&zero_request, /*request_id*/ 0, "invalid_frame")?;
    let unknown_field = send_bounded_frame(
        registry.layout().supervisor_socket(),
        br#"{"schema_version":2,"request_id":10,"method":{"type":"health"},"program":"/secret/agentd"}
"#,
    )?;
    assert_wire_error(&unknown_field, /*request_id*/ 0, "invalid_frame")?;
    ensure!(
        !unknown_field.to_string().contains("/secret/agentd"),
        "invalid frame reflected private request content"
    );
    ensure!(
        client
            .health()
            .await
            .context("health after malformed frames")?
            .ready,
        "malformed frame stopped daemon"
    );
    send_oversized_frame(registry.layout().supervisor_socket())?;
    ensure!(
        client
            .health()
            .await
            .context("health after oversized frame")?
            .ready,
        "oversized frame stopped daemon"
    );

    daemon.kill()?;
    let mut restarted = DaemonChild::spawn(fleet_root.as_path())?;
    let restarted_client = wait_for_daemon(&registry).await?;
    let restarted_health = restarted_client
        .health()
        .await
        .context("health after daemon restart")?;
    ensure!(
        restarted_client
            .runtime_module_selection(module_id.to_string())
            .await?
            == selected
    );
    ensure!(restarted_health.ready);
    ensure!(
        restarted_health.supervisor_epoch != initial_epoch,
        "supervisord reused its authority epoch after daemon restart"
    );
    ensure!(
        restarted_client
            .observe_current(&original_fence, &stop)
            .await
            .is_err()
    );
    let current_fence = restarted_client
        .snapshot(agent_id.clone())
        .await?
        .control_fence;
    let recovered = restarted_client
        .observe_current(&current_fence, &stop)
        .await?;
    ensure!(recovered.health.supervisor_epoch == restarted_health.supervisor_epoch);
    ensure!(!recovered.production_accepted);
    let roster = restarted_client.roster(/*limit*/ 16).await?;
    ensure!(roster.len() == 1 && roster[0].agent_id == agent_id);
    restarted.terminate()?;
    {
        let mut owner = codex_hepta_supervisor::DurableRuntimeModuleSupervisorV1::open(
            registry.layout().runtime_module_supervisor_state(),
        )?;
        // Explicit controlled witness: this tests durable observation, not a real
        // module's independent physical drain or external-effect reconciliation.
        owner.retire_after_reconciliation(
            &module_id,
            module_generation,
            codex_hepta_supervisor::RuntimeModuleRetirementWitnessV1 {
                drain_digest: codex_hepta_types::Digest32::of_bytes(b"fixture drain"),
                reconciliation_digest: codex_hepta_types::Digest32::of_bytes(b"fixture reconciled"),
                unknown_effect_count: 0,
            },
        )?;
    }
    let mut retired_daemon = DaemonChild::spawn(fleet_root.as_path())?;
    let retired_client = wait_for_daemon(&registry).await?;
    ensure!(
        retired_client
            .runtime_module_selection(module_id.to_string())
            .await?
            .selected
            .is_none()
    );
    retired_daemon.terminate()?;
    Ok(())
}

fn daemon_product_tempdir() -> Result<(tempfile::TempDir, PathBuf)> {
    let mut builder = tempfile::Builder::new();
    builder.prefix("hsup-product-");

    if let Some(socket_tmp) = std::env::var_os("HEPTA_TEST_SOCKET_TMPDIR") {
        let socket_tmp = PathBuf::from(socket_tmp);
        ensure!(
            socket_tmp.is_absolute(),
            "HEPTA_TEST_SOCKET_TMPDIR must be an absolute short writable directory"
        );
        let candidate = builder.tempdir_in(socket_tmp.canonicalize()?)?;
        let root = candidate.path().canonicalize()?;
        let fleet = HeptaFleetRoot::parse(root.join("fleet"))?;
        std::os::unix::net::SocketAddr::from_pathname(fleet.layout().supervisor_socket())
            .context("select a shorter HEPTA_TEST_SOCKET_TMPDIR for the Supervisor socket")?;
        return Ok((candidate, root));
    }

    // Keep Darwin's short root. Elsewhere prefer caller storage only when the
    // real daemon socket fits after resolving any parent symlinks.
    #[cfg(not(target_os = "macos"))]
    if let Ok(candidate) = builder.tempdir()
        && let Ok(root) = candidate.path().canonicalize()
        && let Ok(fleet) = HeptaFleetRoot::parse(root.join("fleet"))
        && std::os::unix::net::SocketAddr::from_pathname(fleet.layout().supervisor_socket()).is_ok()
    {
        return Ok((candidate, root));
    }

    let candidate = builder.tempdir_in("/tmp")?;
    let root = candidate.path().canonicalize()?;
    Ok((candidate, root))
}

fn send_bounded_frame(path: &std::path::Path, frame: &[u8]) -> Result<serde_json::Value> {
    let mut stream = std::os::unix::net::UnixStream::connect(path)?;
    stream.set_read_timeout(Some(Duration::from_secs(3)))?;
    stream
        .write_all(frame)
        .context("write bounded control frame")?;
    // The newline completes this frame; the daemon may close after its reply.
    let mut response = Vec::new();
    stream
        .read_to_end(&mut response)
        .context("read bounded control response")?;
    ensure!(
        response.ends_with(b"\n"),
        "bad frame did not get bounded error"
    );
    Ok(serde_json::from_slice(&response)?)
}

fn assert_wire_error(value: &serde_json::Value, request_id: u64, code: &str) -> Result<()> {
    ensure!(
        value["schema_version"] == 2
            && value["request_id"] == request_id
            && value["payload"]["type"] == "error"
            && value["payload"]["code"] == code,
        "unexpected bounded error payload: {value}"
    );
    Ok(())
}

fn send_oversized_frame(path: &std::path::Path) -> Result<()> {
    let mut stream = std::os::unix::net::UnixStream::connect(path)?;
    stream.set_write_timeout(Some(Duration::from_secs(3)))?;
    stream
        .write_all(&vec![b'x'; 65_537])
        .context("write oversized control frame")?;
    // The extra byte reaches the server's original take(MAX + 1) rejection.
    // Dropping this peer closes it without requiring a successful half-close
    // after the server has rejected the frame and closed its end.
    Ok(())
}

async fn wait_for_daemon(registry: &FleetRegistry) -> Result<SupervisordClient> {
    let deadline = Instant::now() + Duration::from_secs(10);
    let client = SupervisordClient::new(registry.layout().supervisor_socket().to_path_buf())?;
    loop {
        let last_error = match client.health().await {
            Ok(_) => return Ok(client),
            Err(error) => error,
        };
        ensure!(
            Instant::now() < deadline,
            "supervisord did not become ready: {last_error:#}"
        );
        tokio::time::sleep(Duration::from_millis(25)).await;
    }
}

struct DaemonChild(Child);

impl DaemonChild {
    fn spawn(fleet_root: &std::path::Path) -> Result<Self> {
        let child = Command::new(codex_utils_cargo_bin::cargo_bin("hepta-supervisord")?)
            .arg("--fleet-root")
            .arg(fleet_root)
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            // Keep daemon startup failures visible to the test harness.  A
            // discarded stderr turns every early exit into the same opaque
            // "did not become ready" timeout.
            .stderr(Stdio::inherit())
            .spawn()?;
        Ok(Self(child))
    }

    fn kill(&mut self) -> Result<()> {
        self.0.kill()?;
        self.0.wait()?;
        Ok(())
    }

    fn terminate(&mut self) -> Result<()> {
        let status = Command::new("/bin/kill")
            .arg("-TERM")
            .arg(self.0.id().to_string())
            .status()?;
        ensure!(status.success(), "failed to terminate supervisord");
        let deadline = Instant::now() + Duration::from_secs(5);
        loop {
            if self.0.try_wait()?.is_some() {
                return Ok(());
            }
            ensure!(Instant::now() < deadline, "supervisord ignored SIGTERM");
            std::thread::sleep(Duration::from_millis(10));
        }
    }
}

impl Drop for DaemonChild {
    fn drop(&mut self) {
        if self.0.try_wait().ok().flatten().is_none() {
            let _ = self.0.kill();
            let _ = self.0.wait();
        }
    }
}
