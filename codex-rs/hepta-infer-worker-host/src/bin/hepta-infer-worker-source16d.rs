use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;

use codex_hepta_contracts::AgentId;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::final_use_authorizer::Source16dUnixFinalUseAuthorizer as UnixFinalUseAuthorizer;
use codex_hepta_infer_worker_host::native_app_server_source16d::AppServerModelDriver;
use codex_hepta_infer_worker_host::native_app_server_source16d::NativeAdmission;
use codex_hepta_infer_worker_host::native_app_server_source16d::NativeContextDelivery;
use codex_hepta_infer_worker_host::native_app_server_source16d::NativeIntelligenceRunBinding;
use codex_hepta_infer_worker_host::native_app_server_source16d::NativeWorkerConfig;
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
    let mut context_delivery = "attach".to_string();
    let mut final_use_authority_config = None;
    let mut intelligence_snapshot = None;
    let mut intelligence_revision = None;
    let mut intelligence_context_digest = None;
    let mut intelligence_envelope_digest = None;
    let mut native_profile_selected = false;
    let mut resume = false;
    let mut timeout_ms = 120_000_u64;
    let mut args = std::env::args().skip(1);
    while let Some(flag) = args.next() {
        if flag == "--help" {
            println!(
                "hepta-infer-worker-source16d --profile native-app-server --agentd-socket PATH --agent-id ID --generation N --model MODEL --journal PATH --request-id ID --maximum-in-flight N --final-use-authority-config ABSOLUTE_JSON [--intelligence-run-snapshot-json JSON --intelligence-revision N --intelligence-context-digest HEX --intelligence-envelope-digest HEX] [--context-query TEXT] [--context-delivery attach|withhold] [--timeout-ms N] [--resume]\nReads one prompt from stdin for a new run; an independent final-use authority must sign the exact turn/start binding before model dispatch. --resume reads only original journal input and reconciles a previously dispatched run without another turn/start. Withhold requires a context query and cannot be combined with intelligence binding."
            );
            return Ok(());
        }
        if flag == "--resume" {
            resume = true;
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
            "--context-delivery" => context_delivery = value,
            "--final-use-authority-config" => {
                final_use_authority_config = Some(PathBuf::from(value))
            }
            "--intelligence-run-snapshot-json" => {
                intelligence_snapshot = Some(parse_intelligence_snapshot(&value)?);
            }
            "--intelligence-revision" => intelligence_revision = Some(value.parse()?),
            "--intelligence-context-digest" => intelligence_context_digest = Some(value),
            "--intelligence-envelope-digest" => intelligence_envelope_digest = Some(value),
            "--timeout-ms" => timeout_ms = value.parse()?,
            _ => return Err(format!("unknown argument: {flag}").into()),
        }
    }
    if !native_profile_selected {
        return Err("--profile native-app-server must be selected explicitly".into());
    }
    if resume
        && (context_delivery != "attach"
            || context_query.is_some()
            || intelligence_snapshot.is_some()
            || intelligence_revision.is_some()
            || intelligence_context_digest.is_some()
            || intelligence_envelope_digest.is_some())
    {
        return Err(
            "--resume uses only retained input; context and intelligence arguments are forbidden"
                .into(),
        );
    }
    let context_delivery = validate_context_delivery(
        &context_delivery,
        context_query.as_deref(),
        intelligence_snapshot.is_some()
            || intelligence_revision.is_some()
            || intelligence_context_digest.is_some()
            || intelligence_envelope_digest.is_some(),
    )?;
    let driver = AppServerModelDriver::new(NativeWorkerConfig {
        agentd_socket: socket.ok_or("--agentd-socket is required")?,
        agent_id: agent_id.ok_or("--agent-id is required")?,
        generation: generation.ok_or("--generation is required")?,
        model: model.ok_or("--model is required")?,
        timeout: Duration::from_millis(timeout_ms),
    })?;
    let driver = if resume {
        driver
    } else {
        let final_use_authorizer = UnixFinalUseAuthorizer::open(
            &final_use_authority_config.ok_or("--final-use-authority-config is required")?,
        )?;
        driver.with_turn_start_authorizer(Arc::new(final_use_authorizer))
    };
    let journal = journal.ok_or("--journal is required")?;
    if !journal.is_absolute() {
        return Err("--journal must be absolute".into());
    }
    let mut control = DurableInferenceControl::open(journal, /*capacity*/ 16_384)?;
    let admission = NativeAdmission {
        request_id: request_id.ok_or("--request-id is required")?,
        maximum_in_flight: maximum_in_flight.ok_or("--maximum-in-flight is required")?,
    };
    let mut prompt = String::new();
    if !resume {
        tokio::io::stdin()
            .take(32 * 1024 + 1)
            .read_to_string(&mut prompt)
            .await?;
    }
    let cancellation = CancellationToken::new();
    let signal = cancellation.clone();
    let signal_task = tokio::spawn(async move {
        if tokio::signal::ctrl_c().await.is_ok() {
            signal.cancel();
        }
    });
    let intelligence = match (
        intelligence_snapshot,
        intelligence_revision,
        intelligence_context_digest,
        intelligence_envelope_digest,
    ) {
        (None, None, None, None) => None,
        (Some(snapshot), Some(expected_revision), Some(context_digest), Some(envelope_digest)) => {
            Some(NativeIntelligenceRunBinding {
                snapshot,
                expected_revision,
                context_digest,
                envelope_digest,
            })
        }
        _ => {
            return Err("all four --intelligence-* arguments must be supplied together".into());
        }
    };
    let result = if resume {
        driver.resume(&mut control, admission, &cancellation).await
    } else {
        match intelligence {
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
            None if context_delivery == NativeContextDelivery::Withhold => {
                driver
                    .run_with_context_delivery(
                        &mut control,
                        admission,
                        prompt,
                        context_query.ok_or("withhold requires --context-query")?,
                        context_delivery,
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

fn validate_context_delivery(
    value: &str,
    query: Option<&str>,
    intelligence: bool,
) -> Result<NativeContextDelivery, &'static str> {
    match value {
        "attach" => Ok(NativeContextDelivery::Attach),
        "withhold" if query.is_none_or(str::is_empty) => {
            Err("withhold requires a nonempty --context-query")
        }
        "withhold" if intelligence => Err("withhold cannot be combined with --intelligence-*"),
        "withhold" => Ok(NativeContextDelivery::Withhold),
        _ => Err("--context-delivery must be attach or withhold"),
    }
}

#[cfg(test)]
#[path = "hepta-infer-worker/context_delivery_tests.rs"]
mod context_delivery_tests;
fn parse_intelligence_snapshot(
    value: &str,
) -> Result<codex_hepta_agentd::AgentRunSnapshot, Box<dyn std::error::Error + Send + Sync>> {
    if value.len() > 16 * 1024 {
        return Err("intelligence run snapshot exceeds its byte bound".into());
    }
    // No default fields and no lookup of the current daemon. A retry supplies
    // the original immutable admission, which the driver checks against Agentd.
    Ok(serde_json::from_str(value)?)
}

#[cfg(test)]
#[path = "../native_worker_cli_tests.rs"]
mod tests;
