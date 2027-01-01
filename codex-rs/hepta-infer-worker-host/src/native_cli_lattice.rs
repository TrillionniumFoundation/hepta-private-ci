//! Explicit numerical query profile, using the same durable owner composition.
use codex_arg0::Arg0DispatchPaths;
use codex_hepta_agentd::AgentdClient;
use codex_hepta_agentd::AgentdConfig;
use codex_hepta_agentd::SharedTerminalProcessActivationV1;
use codex_hepta_agentd::decode_hcsn_lattice_manifest_v1;
use codex_hepta_agentd::load_shared_terminal_process_bootstrap_v1;
use codex_hepta_agentd::run_until_shutdown;
use codex_hepta_infer_worker_host::lattice_query::lattice_query_json_v1;
use codex_hepta_infer_worker_host::lattice_query::query_registered_lattice_v1;
use codex_hepta_types::Digest32;
use codex_utils_absolute_path::AbsolutePathBuf;
use serde::Deserialize;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Seek;
use std::path::Path;
use std::path::PathBuf;
use std::time::Duration;
use tokio::time::Instant;
use tokio::time::sleep;
use tokio::time::timeout_at;
use tokio_util::sync::CancellationToken;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct PinnedFile {
    path: PathBuf,
    digest: String,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Descriptor {
    schema: String,
    agent_id: String,
    spawn_generation: u64,
    owner: PinnedFile,
    manifest: PinnedFile,
    registry_snapshot: PinnedFile,
    payload: PinnedFile,
    startup_timeout_ms: u64,
    query_timeout_ms: u64,
}
struct Prepared {
    config: AgentdConfig,
    activation: SharedTerminalProcessActivationV1,
    manifest: Vec<u8>,
    snapshot: File,
    payload: File,
    state: u8,
    startup_timeout: Duration,
    query_timeout: Duration,
}

impl Prepared {
    fn open(options: super::cli::LatticeCliOptions) -> Result<Self> {
        let d: Descriptor =
            serde_json::from_slice(&read_pinned(&options.config, options.digest, 1_048_576)?)?;
        if d.schema != "hepta.native-worker.hcsn-lattice-query.v1"
            || options.state >= 9
            || !(1..=120_000).contains(&d.startup_timeout_ms)
            || !(1..=30_000).contains(&d.query_timeout_ms)
        {
            return Err("lattice query schema, state or timeout bounds".into());
        }
        let manifest = read_pinned(&d.manifest.path, d.manifest.digest.parse()?, 65_536)?;
        let claim = decode_hcsn_lattice_manifest_v1(&manifest)?;
        let payload_pin = d.payload.digest.parse::<Digest32>()?;
        if payload_pin != claim.bytes_digest {
            return Err("query payload selection differs from manifest".into());
        }
        let snapshot = open_pinned(
            &d.registry_snapshot.path,
            d.registry_snapshot.digest.parse()?,
            16 * 1024 * 1024,
        )?;
        let payload = open_pinned(&d.payload.path, payload_pin, 16_384)?;
        let config = AgentdConfig::from_process_environment()?;
        let identity = config.identity();
        if identity.agent_id.as_str() != d.agent_id
            || identity.spawn_generation != d.spawn_generation
        {
            return Err("query owner differs from process identity".into());
        }
        codex_utils_home_dir::set_process_codex_home_override(
            AbsolutePathBuf::from_absolute_path(&identity.home_root)?,
        )?;
        let (bootstrap, activation) = load_shared_terminal_process_bootstrap_v1(
            &d.owner.path,
            d.owner.digest.parse()?,
            identity,
        )?;
        Ok(Self {
            config: config.with_shared_terminal_process_bootstrap(bootstrap)?,
            activation,
            manifest,
            snapshot,
            payload,
            state: options.state,
            startup_timeout: Duration::from_millis(d.startup_timeout_ms),
            query_timeout: Duration::from_millis(d.query_timeout_ms),
        })
    }
}

pub(super) async fn run(
    paths: Arg0DispatchPaths,
    options: super::cli::LatticeCliOptions,
) -> Result<()> {
    let p = Prepared::open(options)?;
    let identity = p.config.identity().clone();
    let cancellation = CancellationToken::new();
    let signal = cancellation.clone();
    let signal_task = tokio::spawn(async move {
        if tokio::signal::ctrl_c().await.is_ok() {
            signal.cancel();
        }
    });
    let stop = CancellationToken::new();
    let owner_stop = stop.clone();
    let daemon = run_until_shutdown(p.config, paths, async move {
        owner_stop.cancelled().await;
        Ok(())
    });
    let work = async {
        let deadline = Instant::now() + p.startup_timeout;
        let handle = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Err("query cancelled before owner activation".into()),
            result = timeout_at(deadline, p.activation.wait()) => result??,
        };
        let client = AgentdClient::new(
            identity.control_socket,
            identity.agent_id,
            identity.spawn_generation,
        )?;
        loop {
            tokio::select! {
                biased;
                _ = cancellation.cancelled() => return Err("query cancelled before owner readiness".into()),
                result = timeout_at(deadline, client.health()) => {
                    match result? {
                        Ok(health) if health.fenced => return Err("query owner is fenced".into()),
                        Ok(health) if health.ready => break,
                        _ => {},
                    }
                }
            }
            timeout_at(deadline, sleep(Duration::from_millis(50))).await?;
        }
        let deadline = Instant::now() + p.query_timeout;
        tokio::select! {
            biased;
            _ = cancellation.cancelled() => Err("query cancelled before numerical completion".into()),
            result = timeout_at(deadline, query_registered_lattice_v1(&handle, &p.manifest, p.snapshot, p.payload, p.state)) => result?,
        }
    };
    tokio::pin!(daemon);
    tokio::pin!(work);
    let (result, daemon_result) = tokio::select! {
        result = &mut work => { stop.cancel(); (result, daemon.await) },
        daemon_result = &mut daemon => { cancellation.cancel(); (work.await, daemon_result) },
    };
    signal_task.abort();
    let output = result?;
    daemon_result?;
    println!(
        "{}",
        serde_json::to_string(&lattice_query_json_v1(&output))?
    );
    Ok(())
}

pub(super) fn open_pinned(path: &Path, pin: Digest32, maximum: u64) -> Result<File> {
    if pin.is_zero() || !path.is_absolute() || path.canonicalize()? != path {
        return Err("query input requires an exact canonical path and digest".into());
    }
    let mut options = OpenOptions::new();
    options.read(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        use std::os::unix::fs::OpenOptionsExt;
        options.custom_flags(rustix::fs::OFlags::NOFOLLOW.bits() as i32);
        let mut file = options.open(path)?;
        let metadata = file.metadata()?;
        if !metadata.is_file() || metadata.nlink() != 1 || metadata.len() > maximum {
            return Err("query input must be a bounded unaliased regular file".into());
        }
        let mut bytes = Vec::new();
        (&mut file).take(maximum + 1).read_to_end(&mut bytes)?;
        if bytes.len() as u64 > maximum || Digest32::of_bytes(&bytes) != pin {
            return Err("query input bytes differ from selection".into());
        }
        file.rewind()?;
        Ok(file)
    }
    #[cfg(not(unix))]
    {
        let _ = options;
        Err("colocated query profile requires Unix owner files".into())
    }
}
pub(super) fn read_pinned(path: &Path, pin: Digest32, maximum: u64) -> Result<Vec<u8>> {
    let mut file = open_pinned(path, pin, maximum)?;
    let mut bytes = Vec::new();
    (&mut file).take(maximum + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > maximum || Digest32::of_bytes(&bytes) != pin {
        return Err("query input changed".into());
    }
    Ok(bytes)
}

#[cfg(all(test, unix))]
#[path = "native_cli_lattice_tests.rs"]
mod tests;
