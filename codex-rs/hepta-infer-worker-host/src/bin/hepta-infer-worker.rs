use std::sync::Arc;
use std::time::Duration;

use codex_hepta_contracts::AgentId;
use codex_hepta_infer_worker_host::final_use_authorizer::UnixFinalUseAuthorizer;
use codex_hepta_infer_worker_host::native_app_server::AppServerModelDriver;
use codex_hepta_infer_worker_host::native_app_server::NativeAdmission;
use codex_hepta_infer_worker_host::native_app_server::NativeContextDelivery;
use codex_hepta_infer_worker_host::native_app_server::NativeIntelligenceRunBinding;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnCaptureCapacityV1;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnObservationOwnerV1;
use codex_hepta_infer_worker_host::native_app_server::NativeWorkerConfig;
use codex_hepta_infer_worker_host::production_metrics::open_metrics_bound_native_control_v1;
use tokio::io::AsyncReadExt;
use tokio_util::sync::CancellationToken;

#[path = "../native_cli.rs"]
mod cli;

#[path = "../native_turn_export.rs"]
mod observed_turn_export;

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    let options = match cli::parse(std::env::args().skip(1))? {
        cli::Invocation::Help => {
            println!(
                "hepta-infer-worker --profile native-app-server --agentd-socket PATH --agent-id ID --generation N --model MODEL --journal PATH --request-id ID --maximum-in-flight N --final-use-authority-config ABSOLUTE_JSON [--intelligence-run-id ID --intelligence-revision N --intelligence-context-digest HEX --intelligence-envelope-digest HEX] [--context-query TEXT] [--context-delivery attach|withhold] [--timeout-ms N] [--observed-turn-output ABSOLUTE_NEW_PATH]\nReads one prompt from stdin; an independent final-use authority must sign the exact turn/start binding before model dispatch.\n--context-query and --intelligence-* are mutually exclusive until the owner provides a combined final-use port. Withhold retains retrieval and final owner revalidation; only explicit context attachment is suppressed.\n--journal must name an absolute private Unix WAL; its sibling metrics journal must recover before serving.\n--observed-turn-output opts into a private Unix file under an existing private owner directory with no symlink ancestors. Its capture status is reported separately on stderr; stdout remains the model result. Journal replay never creates a fresh capture. Export failure does not retry the model."
            );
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
    let observation_owner = options
        .observed_turn_output
        .as_ref()
        .map(|_| {
            NativeTurnObservationOwnerV1::new(
                agent_id.clone(),
                options.generation,
                options.model.clone(),
                NativeTurnCaptureCapacityV1 {
                    maximum_records: 1,
                    maximum_payload_bytes: 2 * 1024 * 1024,
                },
            )
            .map(NativeTurnObservationOwnerV1::with_final_answer_capture)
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
    let mut driver = AppServerModelDriver::new(NativeWorkerConfig {
        agentd_socket: options.agentd_socket,
        agent_id,
        generation: options.generation,
        model: options.model,
        timeout: Duration::from_millis(options.timeout_ms),
    })?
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
    let result = match intelligence {
        Some(binding) => {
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
        None if options.context_delivery == NativeContextDelivery::Withhold => {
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
        None => {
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
    println!("{}", serde_json::to_string(&output)?);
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
    Ok(())
}
