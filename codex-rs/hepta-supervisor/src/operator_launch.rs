//! Explicit single-agent lifecycle owner for a newly created operator task root.
//! This host starts no turns and creates no inference or learning authority.

use std::ffi::OsString;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Write;
use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::net::SocketAddr;
use std::path::Path;
use std::path::PathBuf;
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
use serde_json::Value;
use serde_json::json;
use sha2::Digest;
use sha2::Sha256;

use crate::AgentCommand;
use crate::Supervisor;
use crate::SupervisorConfig;
use crate::UnixProcessDriver;
use crate::daemon::SingleInstanceLock;

const MAX_CONFIG_BYTES: u64 = 1024 * 1024;
const MAX_BINARY_BYTES: u64 = 1024 * 1024 * 1024;
const READY_TIMEOUT: Duration = Duration::from_secs(/*secs*/ 120);
const TICK_INTERVAL: Duration = Duration::from_millis(/*millis*/ 25);

#[path = "operator_launch_provider.rs"]
mod provider;
use provider::ProviderMode;

#[path = "operator_launch_recovery.rs"]
mod recovery;
use recovery::RecoveryInputs;

struct Options {
    task_root: PathBuf,
    agent_id: AgentId,
    agentd_bin: PathBuf,
    provider: ProviderMode,
    recovery: RecoveryInputs,
    lifetime: Duration,
}

struct Prepared {
    options: Options,
    registry: FleetRegistry,
    _instance: SingleInstanceLock,
    recovery: recovery::PendingRecovery,
    receipt: Value,
}

/// Run an explicit local lifecycle owner. The new private task root is also the
/// replay fence: a prior, partial, or completed root is never reopened here.
pub async fn run_isolated_agent_launcher(arguments: impl Iterator<Item = OsString>) -> Result<()> {
    let prepared = prepare(parse_options(arguments)?)?;
    let startup_deadline = Instant::now() + READY_TIMEOUT;
    let mut config = SupervisorConfig::local_default();
    config.health_timeout = READY_TIMEOUT;
    let (mut supervisor, recovery) = Supervisor::recover(
        prepared.registry.clone(),
        UnixProcessDriver::new(/*log_channel_capacity*/ 256)?,
        config,
        Instant::now(),
    )?;
    ensure!(
        recovery.faults.is_empty(),
        "new fleet recovery reported faults"
    );
    let mut terminate = tokio::signal::unix::signal(tokio::signal::unix::SignalKind::terminate())?;
    let mut interrupt = tokio::signal::unix::signal(tokio::signal::unix::SignalKind::interrupt())?;
    let result = async {
        let handoff = recovery::wait_for_publication(
            &prepared,
            startup_deadline,
            &mut terminate,
            &mut interrupt,
        )
        .await?;
        prepared
            .recovery
            .require_stopped_record(&prepared.registry)?;
        handoff.require_current()?;
        let digest = binary_digest(&prepared.options.agentd_bin)?;
        ensure!(
            prepared.receipt["agentd_binary_sha256"].as_str() == Some(digest.as_str()),
            "agentd binary changed during external recovery preparation"
        );
        ensure!(
            Instant::now() < startup_deadline,
            "agent startup timed out before launch"
        );
        let mut arguments = prepared.options.provider.agentd_arguments();
        handoff.append_arguments(&mut arguments);
        let command = AgentCommand::new(&prepared.options.agentd_bin, arguments)?;
        match supervisor.start(&prepared.options.agent_id, command, Instant::now()) {
            Ok(()) => {
                supervise(
                    &prepared,
                    &mut supervisor,
                    &mut terminate,
                    &mut interrupt,
                    startup_deadline,
                    &handoff,
                )
                .await
            }
            Err(error) => Err(error.into()),
        }
    }
    .await;
    let stopped = stop_owned_child(&prepared.options.agent_id, &mut supervisor).await;
    write_private_new(
        &prepared.options.task_root.join("launch-exit.json"),
        &serde_json::to_vec_pretty(&json!({
            "schema": "hepta.isolated-agent-launch-exit.v1",
            "agent_id": prepared.options.agent_id,
            "run_succeeded": result.is_ok(),
            "owned_child_stopped": stopped.is_ok(),
            "automatic_turn_retry": false,
        }))?,
    )?;
    result?;
    stopped
}

fn parse_options(mut arguments: impl Iterator<Item = OsString>) -> Result<Options> {
    let mut values = std::collections::BTreeMap::new();
    while let Some(flag) = arguments.next() {
        let flag = flag
            .into_string()
            .map_err(|_| anyhow::anyhow!("flag is not UTF-8"))?;
        ensure!(
            matches!(
                flag.as_str(),
                "--task-root"
                    | "--agent-id"
                    | "--agentd-bin"
                    | "--borrowed-provider-auth-store"
                    | "--agent-config"
                    | "--lifetime-seconds"
                    | "--local-ollama-model"
                    | "--local-context-tokens"
                    | "--local-idle-timeout-ms"
                    | "--evidence-recovery-frontier-file"
                    | "--evidence-recovery-frontier-trust-file"
            ),
            "unknown launcher argument"
        );
        let value = arguments
            .next()
            .context("launcher argument is missing its value")?;
        ensure!(
            values.insert(flag, value).is_none(),
            "duplicate launcher argument"
        );
    }
    let mut required = |flag| {
        values
            .remove(flag)
            .with_context(|| format!("{flag} is required"))
    };
    let task_root = required("--task-root")?.into();
    let agent_id = AgentId::parse(
        required("--agent-id")?
            .into_string()
            .map_err(|_| anyhow::anyhow!("agent id is not UTF-8"))?,
    )?;
    let agentd_bin = required("--agentd-bin")?.into();
    let seconds = required("--lifetime-seconds")?
        .into_string()
        .map_err(|_| anyhow::anyhow!("lifetime is not UTF-8"))?
        .parse::<u64>()?;
    ensure!(
        (1..=86_400).contains(&seconds),
        "lifetime must be 1..86400 seconds"
    );
    let recovery = RecoveryInputs::from_flags(&mut values)?;
    let provider = ProviderMode::from_flags(&mut values)?;
    Ok(Options {
        task_root,
        agent_id,
        agentd_bin,
        provider,
        recovery,
        lifetime: Duration::from_secs(seconds),
    })
}

fn prepare(options: Options) -> Result<Prepared> {
    let parent = options
        .task_root
        .parent()
        .context("task root has no parent")?;
    ensure!(
        options.task_root.is_absolute(),
        "task root must be absolute"
    );
    ensure!(
        options.task_root.file_name().is_some(),
        "task root has no final component"
    );
    validate_directory(parent, /*private*/ false)?;
    ensure!(
        parent.join(
            options
                .task_root
                .file_name()
                .context("task root has no name")?
        ) == options.task_root,
        "task root must be normalized"
    );
    let recovery_paths = options.recovery.prepare(&options.task_root)?;
    let (config, config_digest) = options.provider.config(&options.task_root)?;
    let binary_digest = binary_digest(&options.agentd_bin)?;
    let root = HeptaFleetRoot::parse(options.task_root.join("fleet"))?;
    let layout = root.layout().agent(&options.agent_id);
    for path in [layout.agentd_control_socket(), layout.app_server_socket()] {
        SocketAddr::from_pathname(path)
            .context("agent socket path exceeds this host's address limit")?;
    }
    // `create`, never `create_dir_all`: a prior attempt remains an explicit fence.
    std::fs::DirBuilder::new()
        .mode(0o700)
        .create(&options.task_root)?;
    validate_directory(&options.task_root, /*private*/ true)?;
    sync_directory(parent)?;
    let workspace = options.task_root.join("workspace");
    std::fs::DirBuilder::new().mode(0o700).create(&workspace)?;
    // Recovery retains this root as a private directory. Create it exclusively
    // inside the fresh task root before the general registry initializer.
    std::fs::DirBuilder::new()
        .mode(/*mode*/ 0o700)
        .create(root.as_path())?;
    sync_directory(&options.task_root)?;
    let registry = FleetRegistry::initialize(root.clone())?;
    let instance = SingleInstanceLock::acquire(registry.layout().supervisor_lock())?;
    let mut resources = ResourceBudget::local_default();
    resources.max_concurrent_turns = 1;
    let record = registry.register(AgentManifest::new(
        options.agent_id.clone(),
        WorkspaceBinding::new(&workspace, &root)?,
        resources,
    )?)?;
    write_private_new(&record.layout.home_root().join("config.toml"), &config)?;
    let recovery = recovery_paths.bind(record.clone(), &options.task_root, root.as_path())?;
    let receipt = json!({
        "schema": "hepta.isolated-agent-launch.v1",
        "task_root": options.task_root,
        "fleet_root": root.as_path(),
        "agent_id": options.agent_id,
        "workspace": workspace,
        "home_root": record.layout.home_root(),
        "control_socket": record.layout.agentd_control_socket(),
        "app_server_socket": record.layout.app_server_socket(),
        "socket_address_bytes_including_nul": {
            "control": record.layout.agentd_control_socket().as_os_str().as_encoded_bytes().len() + 1,
            "app_server": record.layout.app_server_socket().as_os_str().as_encoded_bytes().len() + 1,
        },
        "agentd_binary": options.agentd_bin,
        "agentd_binary_sha256": binary_digest,
        "agent_config_sha256": config_digest,
        "borrowed_provider_home": options.provider.borrowed_home(),
        "provider_profile": options.provider.receipt(),
        "credentials_copied": false,
        "inference_authority_created": false,
        "learning_authority_created": false,
        "lifetime_seconds": options.lifetime.as_secs(),
        "evidence_recovery": {
            "state": "external-image-preparation-and-authorization-required",
            "stopped_registry_generation": record.lifecycle.generation,
            "prepare_image_argv": [
                options.agentd_bin, "--prepare-evidence-recovery-image", "initialize",
                "--fleet-root", root.as_path(), "--agent-id", options.agent_id.to_string(),
                "--generation", record.lifecycle.generation.to_string(),
            ],
            "frontier_file": options.recovery.frontier,
            "signer_trust_file": options.recovery.trust,
            "unsigned_image_facts_are_startup_authority": false,
            "shared_startup_allowance_seconds": READY_TIMEOUT.as_secs(),
        },
    });
    write_private_new(
        &options.task_root.join("launch-prepared.json"),
        &serde_json::to_vec_pretty(&receipt)?,
    )?;
    Ok(Prepared {
        options,
        registry,
        _instance: instance,
        recovery,
        receipt,
    })
}

async fn supervise(
    prepared: &Prepared,
    supervisor: &mut Supervisor<UnixProcessDriver>,
    terminate: &mut tokio::signal::unix::Signal,
    interrupt: &mut tokio::signal::unix::Signal,
    startup_deadline: Instant,
    handoff: &recovery::RecoveryHandoff,
) -> Result<()> {
    let identity = &prepared.options.agent_id;
    let generation = supervisor
        .snapshot(identity)
        .and_then(|s| s.spawn_generation)
        .context("supervisor did not bind a spawn generation")?;
    let mut ready_at = None;
    loop {
        if ready_at.is_none() {
            prepared.recovery.require_roots()?;
            handoff.require_current()?;
        }
        let report = supervisor.tick(Instant::now());
        ensure!(
            report.faults.is_empty(),
            "isolated supervisor reported a lifecycle fault"
        );
        let snapshot = supervisor
            .snapshot(identity)
            .context("agent snapshot disappeared")?;
        // A newly queued automatic restart has a positive backoff. Leave this
        // owner loop on the first exit, before a later tick could spawn again.
        ensure!(
            snapshot.active && snapshot.spawn_generation == Some(generation),
            "original agent process exited or its spawn identity changed"
        );
        if snapshot.healthy && ready_at.is_none() {
            let digest = binary_digest(&prepared.options.agentd_bin)?;
            ensure!(
                Instant::now() < startup_deadline,
                "agent startup timed out before readiness"
            );
            ensure!(
                prepared.receipt["agentd_binary_sha256"].as_str() == Some(digest.as_str()),
                "agentd binary changed at startup"
            );
            let mut receipt = prepared.receipt.clone();
            receipt["ready"] = json!(true);
            receipt["spawn_generation"] = json!(generation);
            receipt["registry_generation"] = json!(snapshot.runtime_generation);
            receipt["process_system_id"] = json!(snapshot.process_system_id);
            receipt["observed_recovery_inputs"] = handoff.receipt();
            let path = prepared.options.task_root.join("launch-ready.json");
            write_private_new(&path, &serde_json::to_vec_pretty(&receipt)?)?;
            writeln!(
                std::io::stdout(),
                "{}",
                json!({"ready_receipt": path, "agent_id": identity,
                "spawn_generation": generation})
            )?;
            ready_at = Some(Instant::now());
        }
        ensure!(
            ready_at.is_some() || Instant::now() < startup_deadline,
            "agent startup timed out"
        );
        if ready_at.is_some_and(|ready: Instant| ready.elapsed() >= prepared.options.lifetime) {
            return Ok(());
        }
        let cancelled = tokio::select! {
            _ = terminate.recv() => true,
            _ = interrupt.recv() => true,
            _ = tokio::time::sleep(TICK_INTERVAL) => false,
        };
        if cancelled {
            ensure!(ready_at.is_some(), "launcher interrupted before readiness");
            return Ok(());
        }
    }
}

async fn stop_owned_child(
    identity: &AgentId,
    supervisor: &mut Supervisor<UnixProcessDriver>,
) -> Result<()> {
    if supervisor.snapshot(identity).is_none_or(|s| !s.active) {
        return Ok(());
    }
    if supervisor.stop(identity, Instant::now()).is_err() {
        supervisor.kill(identity)?;
    }
    let start = Instant::now();
    let mut killed = false;
    loop {
        let _ = supervisor.tick(Instant::now());
        if supervisor.snapshot(identity).is_none_or(|s| !s.active) {
            return Ok(());
        }
        if start.elapsed() >= Duration::from_secs(/*secs*/ 8) && !killed {
            supervisor.kill(identity)?;
            killed = true;
        }
        ensure!(
            start.elapsed() < Duration::from_secs(/*secs*/ 12),
            "owned child exit remains unconfirmed"
        );
        tokio::time::sleep(TICK_INTERVAL).await;
    }
}

fn validate_directory(path: &Path, private: bool) -> Result<()> {
    ensure!(
        path.is_absolute() && path.canonicalize()? == path,
        "directory must be canonical"
    );
    let m = std::fs::symlink_metadata(path)?;
    ensure!(
        m.is_dir()
            && m.uid() == rustix::process::geteuid().as_raw()
            && m.mode() & (if private { 0o077 } else { 0o022 }) == 0,
        "directory ownership or permissions are unsafe"
    );
    Ok(())
}

fn open_input(path: &Path, private: bool, maximum: u64) -> Result<File> {
    ensure!(
        path.is_absolute() && path.canonicalize()? == path,
        "input must be canonical"
    );
    let f = OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
        .open(path)?;
    let m = f.metadata()?;
    ensure!(
        m.is_file()
            && m.nlink() == 1
            && m.uid() == rustix::process::geteuid().as_raw()
            && m.mode() & (if private { 0o077 } else { 0o022 }) == 0
            && m.len() <= maximum,
        "input ownership, permissions, type, or size is unsafe"
    );
    Ok(f)
}

fn file_identity(m: &std::fs::Metadata) -> (u64, u64, u64, i64, i64, i64, i64, u32) {
    (
        m.dev(),
        m.ino(),
        m.len(),
        m.mtime(),
        m.mtime_nsec(),
        m.ctime(),
        m.ctime_nsec(),
        m.mode(),
    )
}

fn read_config(path: &Path) -> Result<(Vec<u8>, String)> {
    let mut file = open_input(path, /*private*/ true, MAX_CONFIG_BYTES)?;
    let before = file_identity(&file.metadata()?);
    let mut bytes = Vec::new();
    Read::by_ref(&mut file)
        .take(MAX_CONFIG_BYTES + 1)
        .read_to_end(&mut bytes)?;
    ensure!(
        bytes.len() as u64 <= MAX_CONFIG_BYTES && file_identity(&file.metadata()?) == before,
        "agent config changed while reading"
    );
    std::str::from_utf8(&bytes).context("agent config must be UTF-8")?;
    let digest = format!("{:x}", Sha256::digest(&bytes));
    Ok((bytes, digest))
}

fn binary_digest(path: &Path) -> Result<String> {
    let mut file = open_input(path, /*private*/ false, MAX_BINARY_BYTES)?;
    let before = file_identity(&file.metadata()?);
    ensure!(
        file.metadata()?.mode() & 0o100 != 0,
        "agentd binary is not owner-executable"
    );
    let mut digest = Sha256::new();
    let mut buffer = [0_u8; 65_536];
    let mut total = 0_u64;
    loop {
        let read = file.read(&mut buffer)?;
        if read == 0 {
            break;
        }
        total += read as u64;
        ensure!(
            total <= MAX_BINARY_BYTES,
            "agentd binary exceeded its size bound"
        );
        digest.update(&buffer[..read]);
    }
    ensure!(
        file_identity(&file.metadata()?) == before,
        "agentd binary changed while hashing"
    );
    Ok(format!("{:x}", digest.finalize()))
}

fn write_private_new(path: &Path, bytes: &[u8]) -> Result<()> {
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
        .open(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    sync_directory(path.parent().context("output has no parent")?)
}

fn sync_directory(path: &Path) -> Result<()> {
    Ok(File::open(path)?.sync_all()?)
}

#[cfg(test)]
#[path = "operator_launch_tests.rs"]
mod tests;
