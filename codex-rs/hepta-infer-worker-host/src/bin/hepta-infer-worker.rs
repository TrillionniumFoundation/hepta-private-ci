use std::io::Read;
use std::sync::Arc;
use std::time::Duration;

use codex_hepta_agentd::AgentdClient;
use codex_hepta_contracts::AgentId;
use codex_hepta_infer_worker_host::final_use_authorizer::UnixFinalUseAuthorizer;
use codex_hepta_infer_worker_host::native_app_server::AppServerModelDriver;
use codex_hepta_infer_worker_host::native_app_server::NativeAdmission;
use codex_hepta_infer_worker_host::native_app_server::NativeContextDelivery;
use codex_hepta_infer_worker_host::native_app_server::NativeDurableTerminalLearningV1;
use codex_hepta_infer_worker_host::native_app_server::NativeGenerationAdmissionV1;
use codex_hepta_infer_worker_host::native_app_server::NativeGenerationProfileV1;
use codex_hepta_infer_worker_host::native_app_server::NativeGenerationProfileV2;
use codex_hepta_infer_worker_host::native_app_server::NativeGenerationStatusV1;
use codex_hepta_infer_worker_host::native_app_server::NativeIntelligenceLearningRunV1;
use codex_hepta_infer_worker_host::native_app_server::NativeIntelligenceRunBinding;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnCaptureCapacityV1;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnObservationOwnerV1;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnRecordDestinationV1;
use codex_hepta_infer_worker_host::native_app_server::NativeWorkerConfig;
use codex_hepta_infer_worker_host::production_metrics::open_metrics_bound_native_control_v1;
use tokio::io::AsyncReadExt;
use tokio_util::sync::CancellationToken;

#[path = "../native_cli.rs"]
mod cli;

#[path = "../native_turn_export.rs"]
mod observed_turn_export;

enum OutputGenerationProfile {
    V1(NativeGenerationProfileV1),
    V2(NativeGenerationProfileV2),
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    let options = match cli::parse(std::env::args().skip(1))? {
        cli::Invocation::Help => {
            println!(
                "hepta-infer-worker --profile native-app-server --agentd-socket PATH --agent-id ID --generation N --model MODEL --journal PATH --request-id ID --maximum-in-flight N --final-use-authority-config ABSOLUTE_JSON [--intelligence-run-id ID --intelligence-revision N --intelligence-context-digest HEX --intelligence-envelope-digest HEX] [--context-query TEXT] [--context-delivery attach|withhold] [--timeout-ms N] [--observed-turn-output ABSOLUTE_NEW_PATH] [--capture-native-turn-record ABSOLUTE_NEW_FILE] [--remember-native-turn-with-dev-owner] [--output-generation-profile ABSOLUTE_JSON --output-generation-session-id N]\nReads one prompt from stdin; an independent final-use authority must sign the exact turn/start binding before model dispatch.\n--context-query and --intelligence-* are mutually exclusive until the owner provides a combined final-use port. Withhold retains retrieval and final owner revalidation; only explicit context attachment is suppressed.\n--journal must name an absolute private Unix WAL; its sibling metrics journal must recover before serving.\n--observed-turn-output opts into a private Unix file under an existing private owner directory with no symlink ancestors. Its capture status is reported separately on stderr; stdout remains the model result. Journal replay never creates a fresh capture. Export failure does not retry the model.\n--capture-native-turn-record is plain-input only and publishes a bounded private record in an existing canonical mode 0700 owner directory. File export grants no Memory, Replay or training permission. --remember-native-turn-with-dev-owner makes one explicit private Provisional write through a separately configured owner; an unknown result must never be retried automatically.\nOutput generation executes a fixed text/JSON structure contract and cannot be combined with --context-query, --intelligence-*, or native turn observation/capture/persistence options.\nProfile schema 1 generates on Emit; schema 2 explicitly seals the last observed native candidate locally without another model call."
            );
            println!(
                "Native process capture is an explicit intelligence-only opt-in: --native-capture-config ABSOLUTE_JSON --native-capture-config-digest HEX. It requires the existing capture owner, Replay source, original Generator Decision and independent Observer. In this mode stdout wraps the original physical output with a separate capture status; a capture receipt grants no new model use."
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
    let output_generation = options
        .output_generation
        .map(|generation| {
            let mut bytes = Vec::new();
            std::fs::File::open(generation.profile)?
                .take(128 * 1024 + 1)
                .read_to_end(&mut bytes)?;
            let schema: serde_json::Value = serde_json::from_slice(&bytes)?;
            let version = schema
                .get("schema_version")
                .and_then(serde_json::Value::as_u64)
                .ok_or("generation profile requires schema_version")?;
            let profile = match version {
                1 => OutputGenerationProfile::V1(NativeGenerationProfileV1::from_json(&bytes)?),
                2 => OutputGenerationProfile::V2(NativeGenerationProfileV2::from_json(&bytes)?),
                _ => return Err("unsupported generation profile schema_version".into()),
            };
            Ok::<_, Box<dyn std::error::Error + Send + Sync>>((generation.session_id, profile))
        })
        .transpose()?;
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
    let remember_client = options
        .remember_dev_owner
        .then(|| {
            AgentdClient::new(
                options.agentd_socket.clone(),
                agent_id.clone(),
                options.generation,
            )
        })
        .transpose()?;
    let observation_owner = (options.observed_turn_output.is_some()
        || capture_record.is_some()
        || remember_client.is_some())
    .then(|| {
        NativeTurnObservationOwnerV1::new(
            agent_id.clone(),
            options.generation,
            options.model.clone(),
            NativeTurnCaptureCapacityV1 {
                maximum_records: 1,
                maximum_payload_bytes: 2 * 1024 * 1024,
            },
        )
        .map(|owner| {
            if options.observed_turn_output.is_some() {
                owner.with_final_answer_capture()
            } else {
                owner
            }
        })
        .map(Arc::new)
    })
    .transpose()?;
    let mut observed_turn_output = options
        .observed_turn_output
        .as_ref()
        .map(|path| observed_turn_export::ObservedTurnOutput::create(path, &options.request_id))
        .transpose()?;
    let final_use_authorizer =
        UnixFinalUseAuthorizer::open_production(&options.final_use_authority_config)?;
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
    let mut driver = AppServerModelDriver::new(config)?
        .with_turn_start_authorizer(Arc::new(final_use_authorizer));
    if let Some(owner) = &observation_owner {
        driver = driver.with_observation_owner(Arc::clone(owner))?;
    }
    let mut control =
        open_metrics_bound_native_control_v1(&options.journal, /*capacity*/ 16_384)?;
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
    if let Some((session_id, profile)) = output_generation {
        let admission = NativeGenerationAdmissionV1 {
            session_id,
            request: admission,
        };
        let result = match profile {
            OutputGenerationProfile::V1(profile) => driver
                .run_generation(&mut control, admission, prompt, profile, &cancellation)
                .await
                .map(|output| (output.status, serde_json::to_string(&output))),
            OutputGenerationProfile::V2(profile) => driver
                .run_generation_exact_candidate(
                    &mut control,
                    admission,
                    prompt,
                    profile,
                    &cancellation,
                )
                .await
                .map(|output| (output.status, serde_json::to_string(&output))),
        };
        signal_task.abort();
        let (status, report) = result?;
        let metrics_committed = control.flush_production_metrics();
        println!("{}", report?);
        if status != NativeGenerationStatusV1::Completed {
            return Err("output generation ended without a completed structure contract; inspect the report and durable journal".into());
        }
        if !metrics_committed {
            return Err(
                "production metrics are not durably acknowledged; terminal outcome emitted: reconcile, never replay"
                    .into(),
            );
        }
        return Ok(());
    }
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
        (None, None) if options.context_delivery == NativeContextDelivery::Withhold => {
            driver
                .run_with_context_delivery(
                    &mut control,
                    admission,
                    prompt,
                    options
                        .context_query
                        .ok_or("validated withhold context is missing")?,
                    options.context_delivery,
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
        (None, Some(_)) => Err("native capture requires an intelligence handoff".into()),
    };
    signal_task.abort();
    let output = match result {
        Ok(output) => output,
        Err(error) => {
            if let (Some(file), Some(owner)) = (&mut observed_turn_output, &observation_owner) {
                eprintln!("{}", file.finish(owner));
            }
            return Err(error);
        }
    };
    let metrics_committed = control.flush_production_metrics();
    if let Some(capture) = capture_status {
        println!(
            "{}",
            serde_json::to_string(&serde_json::json!({"output":&output, "capture":capture}))?
        );
    } else {
        println!("{}", serde_json::to_string(&output)?);
    }
    if let (Some(file), Some(owner)) = (&mut observed_turn_output, &observation_owner) {
        eprintln!("{}", file.finish(owner));
    }
    if !output.terminal_observed {
        return Err("model outcome is indeterminate; this request was not replayed".into());
    }
    if !output.succeeded() {
        return Err("model run lacks successful completion with verified owner authority".into());
    }
    if !metrics_committed {
        return Err(
            "production metrics are not durably acknowledged; terminal outcome emitted: reconcile, never replay"
                .into(),
        );
    }
    if capture_record.is_some() || remember_client.is_some() {
        let observed = observation_owner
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
