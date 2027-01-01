//! Explicit colocated ordinary worker. No run admission, signer or outcome is created.
use codex_arg0::Arg0DispatchPaths;
use codex_hepta_agentd::AgentRunPhase;
use codex_hepta_agentd::AgentdClient;
use codex_hepta_agentd::AgentdConfig;
use codex_hepta_agentd::NativeTerminalDecisionV1;
use codex_hepta_agentd::SharedTerminalProcessActivationV1;
use codex_hepta_agentd::SharedTerminalRuntimeReplyV1 as Reply;
use codex_hepta_agentd::SharedTerminalRuntimeRequestV1 as Request;
use codex_hepta_agentd::decode_native_terminal_decision_v1;
use codex_hepta_agentd::load_shared_terminal_process_bootstrap_v1;
use codex_hepta_agentd::run_until_shutdown;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::AppServerModelDriver;
use codex_hepta_infer_worker_host::native_app_server::NativeAdmission;
use codex_hepta_infer_worker_host::native_app_server::NativeDurableLearningRunOutputV1;
use codex_hepta_infer_worker_host::native_app_server::NativeDurableTerminalLearningV1;
use codex_hepta_infer_worker_host::native_app_server::NativeIntelligenceLearningRunV1;
use codex_hepta_infer_worker_host::native_app_server::NativeIntelligenceRunBinding;
use codex_hepta_infer_worker_host::native_app_server::UnixNativeObserverConfigV1;
use codex_hepta_infer_worker_host::native_app_server::UnixNativeTerminalObserverV1;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use codex_utils_absolute_path::AbsolutePathBuf;
use serde::Deserialize;
use std::fs::OpenOptions;
use std::io::Read;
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
struct Descriptor {
    schema: String,
    owner: PinnedFile,
    original_decision: PinnedFile,
    source_policy_id: String,
    observer: Observer,
    capture_timeout_ms: u64,
    startup_timeout_ms: u64,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct PinnedFile {
    path: PathBuf,
    digest: String,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Observer {
    socket: PathBuf,
    uid: u32,
    principal_id: String,
    timeout_ms: u64,
}

pub(super) struct Prepared {
    config: AgentdConfig,
    activation: SharedTerminalProcessActivationV1,
    policy: Sha256Digest,
    decision: NativeTerminalDecisionV1,
    observer: UnixNativeTerminalObserverV1,
    capture_timeout: Duration,
    startup_timeout: Duration,
}

pub(super) struct Finished {
    pub run: NativeDurableLearningRunOutputV1,
    pub daemon_error: Option<String>,
}

impl Prepared {
    pub fn open(options: &super::cli::NativeCliOptions) -> Result<Option<Self>> {
        let Some(input) = &options.shared_learning else {
            return Ok(None);
        };
        let bytes = read_pinned(&input.path, input.digest)?;
        let d: Descriptor = serde_json::from_slice(&bytes)?;
        if d.schema != "hepta.native-worker.shared-learning.v1"
            || !(1..=30_000).contains(&d.capture_timeout_ms)
            || !(1..=120_000).contains(&d.startup_timeout_ms)
        {
            return Err("shared learning schema or timeout bounds".into());
        }
        let decision = decode_native_terminal_decision_v1(&read_pinned(
            &d.original_decision.path,
            d.original_decision.digest.parse()?,
        )?)?;
        let handoff = options
            .intelligence
            .as_ref()
            .ok_or("shared learning requires a complete intelligence handoff")?;
        if decision.decision.episode_id.as_str() != handoff.run_id {
            return Err("original Decision episode differs from the requested task".into());
        }
        let observer = UnixNativeTerminalObserverV1::new(UnixNativeObserverConfigV1 {
            socket: d.observer.socket,
            uid: d.observer.uid,
            principal_id: StableId::new(d.observer.principal_id)?,
            timeout: Duration::from_millis(d.observer.timeout_ms),
        })?;
        let policy = Sha256Digest::parse(&d.source_policy_id)?;
        let config = AgentdConfig::from_process_environment()?;
        let identity = config.identity();
        if identity.agent_id.as_str() != options.agent_id
            || identity.spawn_generation != options.generation
            || identity.control_socket != options.agentd_socket
        {
            return Err("colocated Agentd identity differs from worker arguments".into());
        }
        codex_utils_home_dir::set_process_codex_home_override(
            AbsolutePathBuf::from_absolute_path(&identity.home_root)?,
        )?;
        let (bootstrap, activation) = load_shared_terminal_process_bootstrap_v1(
            &d.owner.path,
            d.owner.digest.parse()?,
            identity,
        )?;
        Ok(Some(Self {
            config: config.with_shared_terminal_process_bootstrap(bootstrap)?,
            activation,
            policy,
            decision,
            observer,
            capture_timeout: Duration::from_millis(d.capture_timeout_ms),
            startup_timeout: Duration::from_millis(d.startup_timeout_ms),
        }))
    }

    #[allow(clippy::too_many_arguments)]
    pub async fn run(
        self,
        paths: Arg0DispatchPaths,
        driver: &AppServerModelDriver,
        control: &mut DurableInferenceControl,
        admission: NativeAdmission,
        prompt: String,
        intelligence: NativeIntelligenceRunBinding,
        cancellation: &CancellationToken,
    ) -> Result<Finished> {
        let identity = self.config.identity().clone();
        let stop = CancellationToken::new();
        let owner_stop = stop.clone();
        let daemon = run_until_shutdown(self.config, paths, async move {
            owner_stop.cancelled().await;
            Ok(())
        });
        let work = async {
            let deadline = Instant::now() + self.startup_timeout;
            let handle = tokio::select! {
                biased;
                _ = cancellation.cancelled() => return Err("worker cancelled before owner activation".into()),
                result = timeout_at(deadline, self.activation.wait()) => result??,
            };
            let client = AgentdClient::new(
                identity.control_socket,
                identity.agent_id,
                identity.spawn_generation,
            )?;
            loop {
                tokio::select! {
                    biased;
                    _ = cancellation.cancelled() => return Err("worker cancelled before task admission".into()),
                    result = timeout_at(deadline, client.health()) => {
                        match result? {
                            Ok(health) if health.fenced => return Err("colocated owner is fenced".into()),
                            Ok(health) if health.ready => {
                                let run = timeout_at(deadline, client.run_status(intelligence.run_id.clone())).await??;
                                if let Some(run) = run {
                                    if run.run_id != intelligence.run_id
                                        || run.generation != identity.spawn_generation
                                        || run.terminal_observed
                                    { return Err("existing task identity differs from worker arguments".into()); }
                                    if run.phase == AgentRunPhase::Admitted
                                        && run.revision < intelligence.expected_revision
                                    {
                                        // The original controller may still attach the context.
                                        // Waiting here grants no dispatch or model authority.
                                    } else {
                                        if run.phase != AgentRunPhase::ContextAttached
                                            || run.revision != intelligence.expected_revision
                                            || run.context_digest.as_deref() != Some(intelligence.context_digest.as_str())
                                            || run.compilation_receipt_digest.as_deref() != Some(intelligence.envelope_digest.as_str())
                                        { return Err("existing task handoff differs from worker arguments".into()); }
                                        break;
                                    }
                                }
                            }
                            _ => {}
                        }
                    }
                }
                timeout_at(deadline, sleep(Duration::from_millis(50))).await?;
            }
            // Exact historical read only. The original task/controller must have
            // admitted this run and signed/committed this Decision beforehand.
            let history = timeout_at(
                deadline,
                handle.call(Request::HistoricalDecision {
                    predecessor: self.decision.predecessor,
                    decision: Box::new(self.decision.decision.clone()),
                    evidence: Box::new(self.decision.evidence.clone()),
                }),
            )
            .await??;
            match history {
                Reply::HistoricalAppend(Some(receipt))
                    if receipt.state == HistoricalAppendStateV1::WitnessAcknowledged => {}
                _ => return Err("original Decision has no exact acknowledged history".into()),
            }
            let learning = NativeDurableTerminalLearningV1::new(
                handle,
                self.policy,
                self.decision,
                self.observer,
                self.capture_timeout,
            )?;
            driver
                .run_intelligence_with_durable_learning(
                    control,
                    NativeIntelligenceLearningRunV1 {
                        admission,
                        prompt,
                        context_query: None,
                        intelligence,
                    },
                    Some(&learning),
                    cancellation,
                )
                .await
        };
        tokio::pin!(daemon);
        tokio::pin!(work);
        let (result, daemon_result) = tokio::select! {
            result = &mut work => {
                stop.cancel();
                (result, daemon.await)
            }
            daemon_result = &mut daemon => {
                cancellation.cancel();
                (work.await, daemon_result)
            }
        };
        Ok(Finished {
            run: result?,
            daemon_error: daemon_result.err().map(|e| e.to_string()),
        })
    }
}

fn read_pinned(path: &Path, pin: Digest32) -> Result<Vec<u8>> {
    if pin.is_zero() || !path.is_absolute() || path.canonicalize()? != path {
        return Err(
            "shared learning input must have an exact canonical path and nonzero pin".into(),
        );
    }
    let mut options = OpenOptions::new();
    options.read(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        use std::os::unix::fs::OpenOptionsExt;
        options.custom_flags(rustix::fs::OFlags::NOFOLLOW.bits() as i32);
        let file = options.open(path)?;
        if file.metadata()?.nlink() != 1 || !file.metadata()?.is_file() {
            return Err("shared input must be an unaliased regular file".into());
        }
        let mut bytes = Vec::new();
        file.take(1_048_577).read_to_end(&mut bytes)?;
        if bytes.len() > 1_048_576 || Digest32::of_bytes(&bytes) != pin {
            return Err("shared input bytes differ from pin".into());
        }
        Ok(bytes)
    }
    #[cfg(not(unix))]
    {
        let _ = options;
        Err("shared learning Observer process profile requires Unix".into())
    }
}

#[cfg(all(test, unix))]
#[path = "native_cli_shared_learning_tests.rs"]
mod tests;
