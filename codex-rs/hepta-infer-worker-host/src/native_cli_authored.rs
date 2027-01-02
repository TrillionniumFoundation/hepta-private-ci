//! Explicit direct-authoring publication or read-only historical reconciliation.
use codex_arg0::Arg0DispatchPaths;
use codex_hepta_agentd::AgentdClient;
use codex_hepta_agentd::AgentdConfig;
use codex_hepta_agentd::HcsnAuthoredStoppingIntentV1;
use codex_hepta_agentd::HcsnAuthoredStoppingRequestV1;
use codex_hepta_agentd::SharedTerminalProcessActivationV1;
use codex_hepta_agentd::decode_hcsn_authored_stopping_intent_v1;
use codex_hepta_agentd::load_shared_terminal_process_bootstrap_v1;
use codex_hepta_agentd::run_until_shutdown;
use codex_hepta_infer_worker_host::authored_stopping::authored_stopping_receipt_json_v1;
use codex_hepta_infer_worker_host::authored_stopping::historical_authored_stopping_v1;
use codex_hepta_infer_worker_host::authored_stopping::publish_authored_stopping_v1;
use codex_hepta_types::Digest32;
use codex_utils_absolute_path::AbsolutePathBuf;
use serde::Deserialize;
use serde_json::Value;
use std::path::PathBuf;
use std::time::Duration;
use tokio::time::Instant;
use tokio::time::sleep;
use tokio::time::timeout_at;
use tokio_util::sync::CancellationToken;

use super::cli::AuthoredCliOptions;
use super::cli::AuthoredOperation;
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
struct Baseline {
    snapshot: PinnedFile,
    payload: PinnedFile,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Descriptor {
    schema: String,
    operation: String,
    agent_id: String,
    spawn_generation: u64,
    owner: PinnedFile,
    intent: PinnedFile,
    candidate_payload: PinnedFile,
    baseline: Option<Baseline>,
    startup_timeout_ms: u64,
    operation_timeout_ms: u64,
}
enum Request {
    Publish(Box<HcsnAuthoredStoppingRequestV1>),
    Historical(Box<HcsnAuthoredStoppingIntentV1>),
}
struct Prepared {
    config: AgentdConfig,
    activation: SharedTerminalProcessActivationV1,
    request: Request,
    startup_timeout: Duration,
    operation_timeout: Duration,
}
impl Prepared {
    fn open(options: AuthoredCliOptions) -> Result<Self> {
        let d: Descriptor =
            serde_json::from_slice(&read_pinned(&options.config, options.digest, 1_048_576)?)?;
        let operation = match options.operation {
            AuthoredOperation::Publish => "publish",
            AuthoredOperation::Historical => "historical",
        };
        if d.schema != "hepta.native-worker.hcsn-authored-publication.v1"
            || d.operation != operation
            || !(1..=120_000).contains(&d.startup_timeout_ms)
            || !(1..=30_000).contains(&d.operation_timeout_ms)
        {
            return Err("authored publication descriptor operation or bounds".into());
        }
        let bytes = read_pinned(&d.intent.path, d.intent.digest.parse()?, 524_288)?;
        let pin = d.candidate_payload.digest.parse::<Digest32>()?;
        let payload = read_pinned(&d.candidate_payload.path, pin, 16_384)?;
        let intent = decode_hcsn_authored_stopping_intent_v1(&bytes, payload)?;
        if intent
            .publication
            .admission
            .validated_manifest
            .manifest
            .bytes_digest
            != pin
        {
            return Err("authored candidate payload pin".into());
        }
        let request = match (options.operation, d.baseline) {
            (AuthoredOperation::Publish, Some(b)) => {
                let pin = b.payload.digest.parse::<Digest32>()?;
                if pin != intent.baseline_manifest.bytes_digest {
                    return Err("authored baseline payload pin".into());
                }
                Request::Publish(Box::new(HcsnAuthoredStoppingRequestV1 {
                    intent,
                    baseline_snapshot: open_pinned(
                        &b.snapshot.path,
                        b.snapshot.digest.parse()?,
                        16 * 1024 * 1024,
                    )?,
                    baseline_payload: open_pinned(&b.payload.path, pin, 16_384)?,
                }))
            }
            (AuthoredOperation::Historical, None) => Request::Historical(Box::new(intent)),
            _ => {
                return Err(
                    "publication needs the baseline files; historical lookup must omit them".into(),
                );
            }
        };
        let config = AgentdConfig::from_process_environment()?;
        let identity = config.identity();
        if identity.agent_id.as_str() != d.agent_id
            || identity.spawn_generation != d.spawn_generation
        {
            return Err("authored process identity".into());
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
            request,
            startup_timeout: Duration::from_millis(d.startup_timeout_ms),
            operation_timeout: Duration::from_millis(d.operation_timeout_ms),
        })
    }
}

async fn execute(
    handle: &codex_hepta_agentd::SharedTerminalRuntimeHandleV1,
    request: Request,
) -> Result<Value> {
    match request {
        Request::Publish(request) => Ok(authored_stopping_receipt_json_v1(
            &publish_authored_stopping_v1(handle, *request).await?,
        )),
        Request::Historical(intent) => {
            let receipt = historical_authored_stopping_v1(handle, *intent).await?;
            Ok(serde_json::json!({
                "schema":"hepta.hcsn-authored-stopping-history-result.v1",
                "found":receipt.is_some(),"receipt":receipt.as_ref().map(authored_stopping_receipt_json_v1),
                "effect":"historical_read_only","authority":"deny_all",
            }))
        }
    }
}

pub(super) async fn run(paths: Arg0DispatchPaths, options: AuthoredCliOptions) -> Result<()> {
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
            _=cancellation.cancelled()=>return Err("authored operation cancelled before activation".into()),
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
                _=cancellation.cancelled()=>return Err("authored operation cancelled before readiness".into()),
                result=timeout_at(deadline,client.health())=>{
                    match result? {
                        Ok(health) if health.fenced=>return Err("authored owner is fenced".into()),
                        Ok(health) if health.ready=>break,
                        _=>{},
                    }
                }
            }
            timeout_at(deadline, sleep(Duration::from_millis(50))).await?;
        }
        // A timeout or lost reply does not reverse an admitted publication.
        // Only the explicit historical profile may reconcile the retained intent.
        tokio::select! {
            biased;
            _=cancellation.cancelled()=>Err("authored operation interrupted; retain exact intent for historical ACK lookup".into()),
            result=timeout_at(Instant::now()+p.operation_timeout,execute(&handle,p.request))=>result?,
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
    println!("{}", serde_json::to_string(&output)?);
    Ok(())
}

#[cfg(test)]
#[path = "native_cli_authored_tests.rs"]
mod tests;
