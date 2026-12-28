//! Explicit signed execution entrypoint sharing the current native CLI parser.

use codex_hepta_contracts::AgentId;
use codex_hepta_infer_core::control_contracts::ControlTrustStore;
use codex_hepta_infer_core::control_contracts::OutputStorageMode;
use codex_hepta_infer_core::control_contracts::SignedExecutionAuthorityBundle;
use codex_hepta_infer_core::control_contracts::TrustKey;
use codex_hepta_infer_core::control_contracts::verify_execution_plan;
use codex_hepta_infer_worker_host::NativeJournalWriterActor;
use codex_hepta_infer_worker_host::NativeOutputProtector;
use codex_hepta_infer_worker_host::NativeWriterLimits;
use codex_hepta_infer_worker_host::UnixOutputProtector;
use codex_hepta_infer_worker_host::final_use_authorizer::UnixFinalUseAuthorizer;
use codex_hepta_infer_worker_host::native_app_server::AppServerModelDriver;
use codex_hepta_infer_worker_host::native_app_server::NativeAdmission;
use codex_hepta_infer_worker_host::native_app_server::NativeAuthorizedRunInput;
use codex_hepta_infer_worker_host::native_app_server::NativeIntelligenceRunBinding;
use codex_hepta_infer_worker_host::native_app_server::NativeWorkerConfig;
use codex_hepta_infer_worker_host::private_documents::read_owner_only_json;
use serde::Deserialize;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;
use tokio::io::AsyncReadExt;
use tokio_util::sync::CancellationToken;

#[path = "../native_cli.rs"]
mod native_cli;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;
const MAX_DOCUMENT_BYTES: u64 = 1024 * 1024;
const UNSUPPORTED_CAPTURE_DECISIONS: &str =
    "signed execution does not support native capture decisions";

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct TrustStoreDocument {
    schema_version: u32,
    keys: Vec<TrustKey>,
}

#[tokio::main]
async fn main() -> Result<()> {
    let mut basic = Vec::new();
    let mut trust_path = None;
    let mut bundle_path = None;
    let mut protector_path = None;
    let mut limits = NativeWriterLimits::default();
    let mut arguments = std::env::args().skip(1);
    while let Some(flag) = arguments.next() {
        if flag == "--help" {
            print_help();
            return Ok(());
        }
        if flag == "capture-decision" {
            return Err(UNSUPPORTED_CAPTURE_DECISIONS.into());
        }
        let value = arguments.next().ok_or("missing argument value")?;
        match flag.as_str() {
            "--execution-trust-store" => trust_path = Some(PathBuf::from(value)),
            "--execution-authority-bundle" => bundle_path = Some(PathBuf::from(value)),
            "--output-protector-config" => protector_path = Some(PathBuf::from(value)),
            "--writer-ordinary-capacity" => limits.ordinary_queue_capacity = value.parse()?,
            "--writer-terminal-capacity" => limits.terminal_queue_capacity = value.parse()?,
            "--writer-record-observation-capacity" => {
                limits.record_observation_capacity = value.parse()?
            }
            "--writer-reply-timeout-ms" => {
                limits.reply_timeout = Duration::from_millis(value.parse()?)
            }
            "--writer-shutdown-timeout-ms" => {
                limits.shutdown_timeout = Duration::from_millis(value.parse()?)
            }
            _ => basic.extend([flag, value]),
        }
    }
    // Reuse the current complete-invocation validation, including explicit
    // profile selection and the context/intelligence mutual exclusion.
    let options = match parse_native_arguments(basic)? {
        native_cli::Invocation::Help => {
            print_help();
            return Ok(());
        }
        native_cli::Invocation::Decision(_) => {
            return Err(UNSUPPORTED_CAPTURE_DECISIONS.into());
        }
        native_cli::Invocation::Run(options) => *options,
    };
    let trust_path = required_absolute(trust_path, "--execution-trust-store")?;
    let bundle_path = required_absolute(bundle_path, "--execution-authority-bundle")?;
    if protector_path
        .as_ref()
        .is_some_and(|path| !path.is_absolute())
    {
        return Err("--output-protector-config must be absolute".into());
    }
    let native_cli::NativeCliOptions {
        agentd_socket,
        agent_id,
        generation,
        model,
        journal,
        request_id,
        maximum_in_flight,
        context_query,
        context_delivery: _,
        final_use_authority_config,
        native_capture_config: _,
        observed_turn_output: _,
        capture_record_path: _,
        remember_dev_owner: _,
        output_generation: _,
        intelligence,
        timeout_ms,
    } = options;
    let agent_id = AgentId::parse(agent_id)?;
    let trust: TrustStoreDocument =
        read_owner_only_json(&trust_path, "execution trust store", MAX_DOCUMENT_BYTES)?;
    if trust.schema_version != 1 {
        return Err("unsupported execution trust-store schema".into());
    }
    let trust = ControlTrustStore::new(trust.keys)?;
    let signed: SignedExecutionAuthorityBundle = read_owner_only_json(
        &bundle_path,
        "execution authority bundle",
        MAX_DOCUMENT_BYTES,
    )?;
    let protector = protector_path
        .as_deref()
        .map(UnixOutputProtector::open)
        .transpose()?;
    let authorizer = UnixFinalUseAuthorizer::open_production(&final_use_authority_config)?;
    let driver = AppServerModelDriver::new(NativeWorkerConfig {
        agentd_socket,
        agent_id: agent_id.clone(),
        generation,
        model: model.clone(),
        timeout: Duration::from_millis(timeout_ms),
    })?
    .with_turn_start_authorizer(Arc::new(authorizer));
    let mut prompt = String::new();
    tokio::io::stdin()
        .take(32 * 1024 + 1)
        .read_to_string(&mut prompt)
        .await?;
    if prompt.is_empty() || prompt.len() > 32 * 1024 {
        return Err("prompt must contain 1..32768 bytes".into());
    }
    // Waiting for stdin cannot extend a signed lease.
    let plan = verify_execution_plan(unix_time_ms()?, &trust, &signed)?;
    if plan.request_id() != request_id
        || plan.principal_id() != agent_id.to_string()
        || plan.resource_lease().worker_generation != generation
        || plan.manifest().model_id != model
    {
        return Err(
            "execution authority bundle does not match CLI request/Agent/model/generation".into(),
        );
    }
    if plan.output_policy().storage_mode == OutputStorageMode::ExternalEncrypted
        && protector.is_none()
    {
        return Err("external-encrypted output policy requires --output-protector-config".into());
    }
    let actor =
        NativeJournalWriterActor::spawn_with_limits(journal, /*capacity*/ 16_384, limits)?;
    let mut control = actor.handle();
    let admission = NativeAdmission {
        request_id,
        maximum_in_flight,
    };
    let intelligence = intelligence.map(|binding| NativeIntelligenceRunBinding {
        run_id: binding.run_id,
        expected_revision: binding.expected_revision,
        context_digest: binding.context_digest,
        envelope_digest: binding.envelope_digest,
    });
    let cancellation = CancellationToken::new();
    let signal = cancellation.clone();
    let signal_task = tokio::spawn(async move {
        if tokio::signal::ctrl_c().await.is_ok() {
            signal.cancel();
        }
    });
    let protector = protector
        .as_ref()
        .map(|value| value as &dyn NativeOutputProtector);
    let result = match intelligence {
        Some(binding) => {
            driver
                .run_intelligence_authorized(
                    &mut control,
                    NativeAuthorizedRunInput {
                        admission,
                        prompt,
                        context_query,
                    },
                    binding,
                    &plan,
                    protector,
                    &cancellation,
                )
                .await
        }
        None => match protector {
            Some(protector) => {
                driver
                    .run_authorized_with_output_protector(
                        &mut control,
                        NativeAuthorizedRunInput {
                            admission,
                            prompt,
                            context_query,
                        },
                        &plan,
                        protector,
                        &cancellation,
                    )
                    .await
            }
            None => {
                driver
                    .run_authorized(
                        &mut control,
                        admission,
                        prompt,
                        context_query,
                        &plan,
                        &cancellation,
                    )
                    .await
            }
        },
    };
    signal_task.abort();
    let _ = signal_task.await;
    drop(control);
    let shutdown = actor.shutdown().await;
    let output = result?;
    shutdown?;
    println!("{}", serde_json::to_string(&output)?);
    if !output.terminal_observed {
        return Err("model outcome is indeterminate; this request was not replayed".into());
    }
    if !output.succeeded() {
        return Err("model run lacks successful completion with verified owner authority".into());
    }
    Ok(())
}

// Signed execution keeps its current verified input contract. The separate
// explicit-delivery experiment is not silently treated as Attach here.
fn parse_native_arguments(
    arguments: impl IntoIterator<Item = String>,
) -> Result<native_cli::Invocation> {
    let invocation = native_cli::parse(arguments)?;
    if matches!(&invocation, native_cli::Invocation::Decision(_)) {
        return Err(UNSUPPORTED_CAPTURE_DECISIONS.into());
    }
    if let native_cli::Invocation::Run(options) = &invocation
        && options.context_delivery
            != codex_hepta_infer_worker_host::native_app_server::NativeContextDelivery::Attach
    {
        return Err("signed execution does not support explicit context withholding".into());
    }
    // This entrypoint does not compose the native capture or decision owner.
    if let native_cli::Invocation::Run(options) = &invocation
        && options.native_capture_config.is_some()
    {
        return Err("signed execution does not support native capture".into());
    }
    // This entrypoint does not attach an observation owner or export writer.
    if let native_cli::Invocation::Run(options) = &invocation
        && options.observed_turn_output.is_some()
    {
        return Err("signed execution does not support observed turn export".into());
    }
    if let native_cli::Invocation::Run(options) = &invocation
        && (options.capture_record_path.is_some() || options.remember_dev_owner)
    {
        return Err("signed execution does not support native record persistence".into());
    }
    // A single verified execution plan does not authorize a generation session.
    if let native_cli::Invocation::Run(options) = &invocation
        && options.output_generation.is_some()
    {
        return Err("signed execution does not support output generation".into());
    }
    Ok(invocation)
}

fn required_absolute(path: Option<PathBuf>, name: &str) -> Result<PathBuf> {
    let path = path.ok_or_else(|| format!("{name} is required"))?;
    if !path.is_absolute() {
        return Err(format!("{name} must be absolute").into());
    }
    Ok(path)
}

fn unix_time_ms() -> Result<u64> {
    Ok(SystemTime::now()
        .duration_since(UNIX_EPOCH)?
        .as_millis()
        .try_into()?)
}

fn print_help() {
    println!(
        "hepta-infer-authorized-worker --profile native-app-server --agentd-socket PATH --agent-id ID --generation N --model MODEL --journal ABSOLUTE_PATH --request-id ID --maximum-in-flight N --final-use-authority-config ABSOLUTE_JSON --execution-trust-store ABSOLUTE_JSON --execution-authority-bundle ABSOLUTE_JSON [--output-protector-config ABSOLUTE_JSON] [--intelligence-run-id ID --intelligence-revision N --intelligence-context-digest HEX --intelligence-envelope-digest HEX] [--context-query TEXT] [--timeout-ms N] [--writer-ordinary-capacity N --writer-terminal-capacity N --writer-record-observation-capacity N --writer-reply-timeout-ms N --writer-shutdown-timeout-ms N]\nReads one prompt from stdin. Requires the exact four-authority execution plan plus the independent final-use authority. The existing hepta-infer-worker entrypoint retains its current interface."
    );
}

#[cfg(test)]
#[path = "../native_authorized_delivery_tests.rs"]
mod delivery_contract_tests;
