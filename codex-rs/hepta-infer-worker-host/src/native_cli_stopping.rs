//! Explicit fixed-objective comparison using two registered parameter payloads.
use codex_arg0::Arg0DispatchPaths;
use codex_hepta_agentd::AgentdClient;
use codex_hepta_agentd::AgentdConfig;
use codex_hepta_agentd::SharedTerminalProcessActivationV1;
use codex_hepta_agentd::decode_hcsn_lattice_manifest_v1;
use codex_hepta_agentd::load_shared_terminal_process_bootstrap_v1;
use codex_hepta_agentd::run_until_shutdown;
use codex_hepta_infer_worker_host::stopping_comparison::RegisteredStoppingInputV1;
use codex_hepta_infer_worker_host::stopping_comparison::compare_registered_stopping_v1;
use codex_hepta_infer_worker_host::stopping_comparison::stopping_comparison_json_v1;
use codex_hepta_types::Digest32;
use codex_utils_absolute_path::AbsolutePathBuf;
use serde::Deserialize;
use std::path::PathBuf;
use std::time::Duration;
use tokio::time::Instant;
use tokio::time::sleep;
use tokio::time::timeout_at;
use tokio_util::sync::CancellationToken;

use super::lattice::open_pinned;
use super::lattice::read_pinned;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct PinnedFile {
    path: PathBuf,
    digest: String,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Model {
    manifest: PinnedFile,
    payload: PinnedFile,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Descriptor {
    schema: String,
    agent_id: String,
    spawn_generation: u64,
    owner: PinnedFile,
    registry_snapshot: PinnedFile,
    candidate: Model,
    baseline: Model,
    startup_timeout_ms: u64,
    query_timeout_ms: u64,
}
struct Prepared {
    config: AgentdConfig,
    activation: SharedTerminalProcessActivationV1,
    candidate: RegisteredStoppingInputV1,
    baseline: RegisteredStoppingInputV1,
    startup_timeout: Duration,
    query_timeout: Duration,
}
fn model(d: Model, snapshot: &PinnedFile) -> Result<RegisteredStoppingInputV1> {
    let manifest_document = read_pinned(&d.manifest.path, d.manifest.digest.parse()?, 65_536)?;
    let manifest = decode_hcsn_lattice_manifest_v1(&manifest_document)?;
    let pin = d.payload.digest.parse::<Digest32>()?;
    if pin != manifest.bytes_digest {
        return Err("comparison payload differs from manifest".into());
    }
    Ok(RegisteredStoppingInputV1 {
        manifest_document,
        snapshot: open_pinned(&snapshot.path, snapshot.digest.parse()?, 16 * 1024 * 1024)?,
        payload: open_pinned(&d.payload.path, pin, 16_384)?,
    })
}
impl Prepared {
    fn open(options: super::cli::StoppingComparisonCliOptions) -> Result<Self> {
        let d: Descriptor =
            serde_json::from_slice(&read_pinned(&options.config, options.digest, 1_048_576)?)?;
        if d.schema != "hepta.native-worker.hcsn-stopping-comparison.v1"
            || !(1..=120_000).contains(&d.startup_timeout_ms)
            || !(1..=30_000).contains(&d.query_timeout_ms)
        {
            return Err("stopping comparison schema or timeout bounds".into());
        }
        let candidate = model(d.candidate, &d.registry_snapshot)?;
        let baseline = model(d.baseline, &d.registry_snapshot)?;
        let config = AgentdConfig::from_process_environment()?;
        let identity = config.identity();
        if identity.agent_id.as_str() != d.agent_id
            || identity.spawn_generation != d.spawn_generation
        {
            return Err("comparison owner differs from process identity".into());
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
            candidate,
            baseline,
            startup_timeout: Duration::from_millis(d.startup_timeout_ms),
            query_timeout: Duration::from_millis(d.query_timeout_ms),
        })
    }
}
pub(super) async fn run(
    paths: Arg0DispatchPaths,
    options: super::cli::StoppingComparisonCliOptions,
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
            _=cancellation.cancelled()=>return Err("comparison cancelled before owner activation".into()),
            result=timeout_at(deadline,p.activation.wait())=>result??,
        };
        let client = AgentdClient::new(
            identity.control_socket,
            identity.agent_id,
            identity.spawn_generation,
        )?;
        loop {
            tokio::select! {
                biased;
                _=cancellation.cancelled()=>return Err("comparison cancelled before owner readiness".into()),
                result=timeout_at(deadline,client.health())=>{
                    match result? {
                        Ok(health) if health.fenced=>return Err("comparison owner is fenced".into()),
                        Ok(health) if health.ready=>break,
                        _=>{},
                    }
                }
            }
            timeout_at(deadline, sleep(Duration::from_millis(50))).await?;
        }
        let deadline = Instant::now() + p.query_timeout;
        tokio::select! {
            biased;
            _=cancellation.cancelled()=>Err("comparison cancelled before numerical completion".into()),
            result=timeout_at(deadline,compare_registered_stopping_v1(&handle,p.candidate,p.baseline))=>result?,
        }
    };
    tokio::pin!(daemon);
    tokio::pin!(work);
    let (result, daemon_result) = tokio::select! {
        result=&mut work=>{stop.cancel();(result,daemon.await)},
        daemon_result=&mut daemon=>{cancellation.cancel();(work.await,daemon_result)},
    };
    signal_task.abort();
    let output = result?;
    daemon_result?;
    println!(
        "{}",
        serde_json::to_string(&stopping_comparison_json_v1(&output))?
    );
    Ok(())
}
