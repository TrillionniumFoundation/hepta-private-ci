use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;

use codex_hepta_agentd::AgentdClient;
use codex_hepta_contracts::AgentId;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::final_use_authorizer::UnixFinalUseAuthorizer;
use codex_hepta_infer_worker_host::native_app_server::AppServerModelDriver;
use codex_hepta_infer_worker_host::native_app_server::NativeAdmission;
use codex_hepta_infer_worker_host::native_app_server::NativeIntelligenceRunBinding;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnCaptureCapacityV1;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnObservationOwnerV1;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnRecordDestinationV1;
use codex_hepta_infer_worker_host::native_app_server::NativeWorkerConfig;
use tokio::io::AsyncReadExt;
use tokio_util::sync::CancellationToken;

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    let mut socket = None;
    let mut agent_id = None;
    let mut generation = None;
    let mut model = None;
    let mut journal = None;
    let mut request_id = None;
    let mut maximum_in_flight = None;
    let mut context_query = None;
    let mut final_use_authority_config = None;
    let mut intelligence_run_id = None;
    let mut intelligence_revision = None;
    let mut intelligence_context_digest = None;
    let mut intelligence_envelope_digest = None;
    let mut capture_record_path = None;
    let mut remember_dev_owner = false;
    let mut native_profile_selected = false;
    let mut timeout_ms = 120_000_u64;
    let mut args = std::env::args().skip(1);
    while let Some(flag) = args.next() {
        if flag == "--help" {
            println!(
                "hepta-infer-worker --profile native-app-server --agentd-socket PATH --agent-id ID --generation N --model MODEL --journal PATH --request-id ID --maximum-in-flight N --final-use-authority-config ABSOLUTE_JSON [--intelligence-run-id ID --intelligence-revision N --intelligence-context-digest HEX --intelligence-envelope-digest HEX] [--context-query TEXT] [--timeout-ms N] [--capture-native-turn-record ABSOLUTE_NEW_FILE] [--remember-native-turn-with-dev-owner]\nReads one prompt from stdin; an independent final-use authority must sign the exact turn/start binding before model dispatch. Capture is opt-in, plain-input only, and requires an existing private canonical parent directory. File export grants no Memory, Replay or training permission. The explicit dev-owner option stores a private Provisional record through a separately configured owner; it grants no sharing or training permission."
            );
            return Ok(());
        }
        if flag == "--remember-native-turn-with-dev-owner" {
            if remember_dev_owner {
                return Err("dev-owner persistence must be selected only once".into());
            }
            remember_dev_owner = true;
            continue;
        }
        let value = args.next().ok_or("missing argument value")?;
        match flag.as_str() {
            "--profile" if value == "native-app-server" => native_profile_selected = true,
            "--profile" => return Err(format!("unsupported worker profile: {value}").into()),
            "--agentd-socket" => socket = Some(PathBuf::from(value)),
            "--agent-id" => agent_id = Some(AgentId::parse(value)?),
            "--generation" => generation = Some(value.parse()?),
            "--model" => model = Some(value),
            "--journal" => journal = Some(PathBuf::from(value)),
            "--request-id" => request_id = Some(value),
            "--maximum-in-flight" => maximum_in_flight = Some(value.parse()?),
            "--context-query" => context_query = Some(value),
            "--final-use-authority-config" => {
                final_use_authority_config = Some(PathBuf::from(value))
            }
            "--intelligence-run-id" => intelligence_run_id = Some(value),
            "--intelligence-revision" => intelligence_revision = Some(value.parse()?),
            "--intelligence-context-digest" => intelligence_context_digest = Some(value),
            "--intelligence-envelope-digest" => intelligence_envelope_digest = Some(value),
            "--capture-native-turn-record" => {
                if capture_record_path.replace(PathBuf::from(value)).is_some() {
                    return Err("capture record destination must be supplied only once".into());
                }
            }
            "--timeout-ms" => timeout_ms = value.parse()?,
            _ => return Err(format!("unknown argument: {flag}").into()),
        }
    }
    if !native_profile_selected {
        return Err("--profile native-app-server must be selected explicitly".into());
    }
    if (capture_record_path.is_some() || remember_dev_owner)
        && (context_query.is_some()
            || intelligence_run_id.is_some()
            || intelligence_revision.is_some()
            || intelligence_context_digest.is_some()
            || intelligence_envelope_digest.is_some())
    {
        return Err(
            "native record export or persistence cannot inherit context or intelligence permission"
                .into(),
        );
    }
    let capture_record = capture_record_path
        .map(NativeTurnRecordDestinationV1::prepare)
        .transpose()?;
    let final_use_authorizer = UnixFinalUseAuthorizer::open(
        &final_use_authority_config.ok_or("--final-use-authority-config is required")?,
    )?;
    let config = NativeWorkerConfig {
        agentd_socket: socket.ok_or("--agentd-socket is required")?,
        agent_id: agent_id.ok_or("--agent-id is required")?,
        generation: generation.ok_or("--generation is required")?,
        model: model.ok_or("--model is required")?,
        timeout: Duration::from_millis(timeout_ms),
    };
    let remember_client = remember_dev_owner
        .then(|| {
            AgentdClient::new(
                config.agentd_socket.clone(),
                config.agent_id.clone(),
                config.generation,
            )
        })
        .transpose()?;
    let capture = (capture_record.is_some() || remember_dev_owner)
        .then(|| {
            NativeTurnObservationOwnerV1::new(
                config.agent_id.clone(),
                config.generation,
                config.model.clone(),
                NativeTurnCaptureCapacityV1 {
                    maximum_records: 1,
                    maximum_payload_bytes: 2 * 1024 * 1024,
                },
            )
            .map(Arc::new)
        })
        .transpose()?;
    let mut driver = AppServerModelDriver::new(config)?
        .with_turn_start_authorizer(Arc::new(final_use_authorizer));
    if let Some(owner) = &capture {
        driver = driver.with_observation_owner(Arc::clone(owner))?;
    }
    let journal = journal.ok_or("--journal is required")?;
    if !journal.is_absolute() {
        return Err("--journal must be absolute".into());
    }
    let mut control = DurableInferenceControl::open(journal, /*capacity*/ 16_384)?;
    let admission = NativeAdmission {
        request_id: request_id.ok_or("--request-id is required")?,
        maximum_in_flight: maximum_in_flight.ok_or("--maximum-in-flight is required")?,
    };
    let capture_request_id = admission.request_id.clone();
    let mut prompt = String::new();
    tokio::io::stdin()
        .take(32 * 1024 + 1)
        .read_to_string(&mut prompt)
        .await?;
    let cancellation = CancellationToken::new();
    let signal = cancellation.clone();
    let signal_task = tokio::spawn(async move {
        if tokio::signal::ctrl_c().await.is_ok() {
            signal.cancel();
        }
    });
    let intelligence = match (
        intelligence_run_id,
        intelligence_revision,
        intelligence_context_digest,
        intelligence_envelope_digest,
    ) {
        (None, None, None, None) => None,
        (Some(run_id), Some(expected_revision), Some(context_digest), Some(envelope_digest)) => {
            Some(NativeIntelligenceRunBinding {
                run_id,
                expected_revision,
                context_digest,
                envelope_digest,
            })
        }
        _ => {
            return Err("all four --intelligence-* arguments must be supplied together".into());
        }
    };
    let result = match intelligence {
        Some(binding) => {
            driver
                .run_intelligence(
                    &mut control,
                    admission,
                    prompt,
                    context_query,
                    binding,
                    &cancellation,
                )
                .await
        }
        None => {
            driver
                .run(
                    &mut control,
                    admission,
                    prompt,
                    context_query,
                    &cancellation,
                )
                .await
        }
    };
    signal_task.abort();
    let output = result?;
    println!("{}", serde_json::to_string(&output)?);
    if !output.terminal_observed {
        return Err("model outcome is indeterminate; this request was not replayed".into());
    }
    if !output.succeeded() {
        return Err("model run lacks successful completion with verified owner authority".into());
    }
    if capture_record.is_some() || remember_client.is_some() {
        let observed = capture
            .ok_or("capture owner unavailable")?
            .take(&capture_request_id)?
            .ok_or("no fresh successful native observation; journal replay is not capture")?;
        if let Some(destination) = capture_record {
            let receipt = destination.publish(&observed)?;
            eprintln!("{}", serde_json::to_string(&receipt)?);
        }
        if let Some(client) = remember_client {
            let stored = observed.remember_with_dev_owner(&client).await?;
            eprintln!("{}", serde_json::to_string(stored.receipt())?);
        }
    }
    Ok(())
}
