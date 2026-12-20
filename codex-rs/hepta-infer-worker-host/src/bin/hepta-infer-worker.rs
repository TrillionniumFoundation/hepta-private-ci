use std::io::Read;
use std::sync::Arc;
use std::time::Duration;

use codex_hepta_contracts::AgentId;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::final_use_authorizer::UnixFinalUseAuthorizer;
use codex_hepta_infer_worker_host::native_app_server::AppServerModelDriver;
use codex_hepta_infer_worker_host::native_app_server::NativeAdmission;
use codex_hepta_infer_worker_host::native_app_server::NativeGenerationAdmissionV1;
use codex_hepta_infer_worker_host::native_app_server::NativeGenerationProfileV1;
use codex_hepta_infer_worker_host::native_app_server::NativeGenerationProfileV2;
use codex_hepta_infer_worker_host::native_app_server::NativeGenerationStatusV1;
use codex_hepta_infer_worker_host::native_app_server::NativeIntelligenceRunBinding;
use codex_hepta_infer_worker_host::native_app_server::NativeWorkerConfig;
use tokio::io::AsyncReadExt;
use tokio_util::sync::CancellationToken;

#[path = "../native_cli.rs"]
mod cli;

enum OutputGenerationProfile {
    V1(NativeGenerationProfileV1),
    V2(NativeGenerationProfileV2),
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    let options = match cli::parse(std::env::args().skip(1))? {
        cli::Invocation::Help => {
            println!(
                "hepta-infer-worker --profile native-app-server --agentd-socket PATH --agent-id ID --generation N --model MODEL --journal PATH --request-id ID --maximum-in-flight N --final-use-authority-config ABSOLUTE_JSON [--intelligence-run-id ID --intelligence-revision N --intelligence-context-digest HEX --intelligence-envelope-digest HEX] [--context-query TEXT] [--timeout-ms N] [--output-generation-profile ABSOLUTE_JSON --output-generation-session-id N]\nReads one prompt from stdin; an independent final-use authority must sign the exact turn/start binding before model dispatch.\n--context-query and --intelligence-* are mutually exclusive until the owner provides a combined final-use port.\nOutput generation executes a fixed text/JSON structure contract and cannot be combined with --context-query or --intelligence-*.\nProfile schema 1 generates on Emit; schema 2 explicitly seals the last observed native candidate locally without another model call."
            );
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
            Ok::<_, Box<dyn std::error::Error + Send + Sync>>((
                generation.session_id,
                profile,
            ))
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
    let final_use_authorizer = UnixFinalUseAuthorizer::open(&options.final_use_authority_config)?;
    let driver = AppServerModelDriver::new(NativeWorkerConfig {
        agentd_socket: options.agentd_socket,
        agent_id,
        generation: options.generation,
        model: options.model,
        timeout: Duration::from_millis(options.timeout_ms),
    })?
    .with_turn_start_authorizer(Arc::new(final_use_authorizer));
    let mut control = DurableInferenceControl::open(options.journal, /*capacity*/ 16_384)?;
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
        println!("{}", report?);
        if status != NativeGenerationStatusV1::Completed {
            return Err("output generation ended without a completed structure contract; inspect the report and durable journal".into());
        }
        return Ok(());
    }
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
    let output = result?;
    println!("{}", serde_json::to_string(&output)?);
    if !output.terminal_observed {
        return Err("model outcome is indeterminate; this request was not replayed".into());
    }
    if !output.succeeded() {
        return Err("model run lacks successful completion with verified owner authority".into());
    }
    Ok(())
}
