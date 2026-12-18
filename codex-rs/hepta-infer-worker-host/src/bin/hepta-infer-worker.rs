use std::sync::Arc;
use std::time::Duration;

use codex_hepta_agentd::AgentdClient;
use codex_hepta_contracts::AgentId;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::final_use_authorizer::UnixFinalUseAuthorizer;
use codex_hepta_infer_worker_host::native_app_server::AppServerModelDriver;
use codex_hepta_infer_worker_host::native_app_server::NativeAdmission;
use codex_hepta_infer_worker_host::native_app_server::NativeDurableTerminalLearningV1;
use codex_hepta_infer_worker_host::native_app_server::NativeIntelligenceLearningRunV1;
use codex_hepta_infer_worker_host::native_app_server::NativeIntelligenceRunBinding;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnCaptureCapacityV1;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnObservationOwnerV1;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnRecordDestinationV1;
use codex_hepta_infer_worker_host::native_app_server::NativeWorkerConfig;
use tokio::io::AsyncReadExt;
use tokio_util::sync::CancellationToken;

#[path = "../native_cli.rs"]
mod cli;

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    let options = match cli::parse(std::env::args().skip(1))? {
        cli::Invocation::Help => {
            println!(
                "hepta-infer-worker --profile native-app-server --agentd-socket PATH --agent-id ID --generation N --model MODEL --journal PATH --request-id ID --maximum-in-flight N --final-use-authority-config ABSOLUTE_JSON [--intelligence-run-id ID --intelligence-revision N --intelligence-context-digest HEX --intelligence-envelope-digest HEX] [--context-query TEXT] [--timeout-ms N] [--capture-native-turn-record ABSOLUTE_NEW_FILE] [--remember-native-turn-with-dev-owner] [--native-capture-config ABSOLUTE_JSON --native-capture-config-digest HEX]\nReads one prompt from stdin; an independent final-use authority must sign the exact turn/start binding before model dispatch. Plain record capture is opt-in, plain-input only, and requires an existing private canonical parent directory. File export grants no Memory, Replay or training permission. The explicit dev-owner option stores a private Provisional record through a separately configured owner; it grants no sharing or training permission.\n--context-query and --intelligence-* are mutually exclusive until the owner provides a combined final-use port. Native process capture also requires the existing capture owner, Replay source, original Generator Decision and independent Observer; select it explicitly with both capture configuration options."
            );
            println!(
                "Linux explicit Generator intent: hepta-infer-worker capture-decision --operation admit|history --config ABSOLUTE_JSON --config-digest HEX. This separate command never dispatches a provider or creates a Generator signature; retain the original configuration for history after any unknown reply."
            );
            return Ok(());
        }
        cli::Invocation::Decision(options) => {
            let result = codex_hepta_infer_worker_host::run_native_capture_decision_command_v1(
                &options.config,
                options.digest.parse()?,
                options.operation,
            )
            .await?;
            println!("{}", serde_json::to_string(&result)?);
            return Ok(());
        }
        cli::Invocation::Run(options) => *options,
    };
    let intelligence = options
        .intelligence
        .map(|binding| NativeIntelligenceRunBinding {
            run_id: binding.run_id,
            expected_revision: binding.expected_revision,
            context_digest: binding.context_digest,
            envelope_digest: binding.envelope_digest,
        });
    let agent_id = AgentId::parse(options.agent_id)?;
    let capture_record = options
        .capture_record_path
        .map(NativeTurnRecordDestinationV1::prepare)
        .transpose()?;
    let final_use_authorizer = UnixFinalUseAuthorizer::open(&options.final_use_authority_config)?;
    let config = NativeWorkerConfig {
        agentd_socket: options.agentd_socket,
        agent_id,
        generation: options.generation,
        model: options.model,
        timeout: Duration::from_millis(options.timeout_ms),
    };
    let learning = options
        .native_capture_config
        .map(|(path, digest)| {
            NativeDurableTerminalLearningV1::open_process(&path, digest.parse()?, &config)
        })
        .transpose()?;
    let remember_client = options
        .remember_dev_owner
        .then(|| {
            AgentdClient::new(
                config.agentd_socket.clone(),
                config.agent_id.clone(),
                config.generation,
            )
        })
        .transpose()?;
    let capture = (capture_record.is_some() || options.remember_dev_owner)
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
    let mut control = DurableInferenceControl::open(options.journal, /*capacity*/ 16_384)?;
    let admission = NativeAdmission {
        request_id: options.request_id,
        maximum_in_flight: options.maximum_in_flight,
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
    let mut capture_status = None;
    let result = match (intelligence, learning.as_ref()) {
        (Some(binding), Some(learning)) => driver
            .run_intelligence_with_durable_learning(
                &mut control,
                NativeIntelligenceLearningRunV1 {
                    admission,
                    prompt,
                    context_query: options.context_query,
                    intelligence: binding,
                },
                Some(learning),
                &cancellation,
            )
            .await
            .map(|result| {
                capture_status = Some(result.capture.process_status());
                result.output
            }),
        (Some(binding), None) => {
            driver
                .run_intelligence(
                    &mut control,
                    admission,
                    prompt,
                    options.context_query,
                    binding,
                    &cancellation,
                )
                .await
        }
        (None, None) => {
            driver
                .run(
                    &mut control,
                    admission,
                    prompt,
                    options.context_query,
                    &cancellation,
                )
                .await
        }
        (None, Some(_)) => return Err("native capture requires an intelligence handoff".into()),
    };
    signal_task.abort();
    let output = result?;
    if let Some(capture) = capture_status {
        println!(
            "{}",
            serde_json::to_string(&serde_json::json!({"output":&output, "capture":capture}))?
        );
    } else {
        println!("{}", serde_json::to_string(&output)?);
    }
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
