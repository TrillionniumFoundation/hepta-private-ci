use std::sync::Arc;
use std::time::Duration;

use codex_hepta_contracts::AgentId;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::final_use_authorizer::UnixFinalUseAuthorizer;
use codex_hepta_infer_worker_host::native_app_server::AppServerModelDriver;
use codex_hepta_infer_worker_host::native_app_server::NativeAdmission;
use codex_hepta_infer_worker_host::native_app_server::NativeIntelligenceRunBinding;
use codex_hepta_infer_worker_host::native_app_server::NativeWorkerConfig;
use tokio::io::AsyncReadExt;
use tokio_util::sync::CancellationToken;

#[path = "../native_cli.rs"]
mod cli;

#[path = "../native_cli_shared_learning.rs"]
mod shared;

#[path = "../native_cli_authored.rs"]
mod authored;
#[path = "../native_cli_lattice.rs"]
mod lattice;
#[path = "../native_cli_stopping.rs"]
mod stopping;

fn main() -> anyhow::Result<()> {
    let arguments = std::env::args().skip(1).collect::<Vec<_>>();
    if arguments
        .windows(2)
        .any(|pair| pair[0] == "--profile" && pair[1] == "gaussian-pairwise-frame-v1")
    {
        let invocation = cli::parse(arguments).map_err(anyhow::Error::from_boxed)?;
        #[cfg(all(
            feature = "gaussian-pairwise-worker",
            target_os = "linux",
            target_arch = "x86_64",
            target_env = "gnu"
        ))]
        if let cli::Invocation::GaussianPairwise(purpose) = invocation {
            use codex_hepta_neuron::GaussianPairwiseLocalPurposeV1;
            let purpose = match purpose {
                cli::GaussianLocalPurpose::FreshTransition => {
                    GaussianPairwiseLocalPurposeV1::FreshTransition
                }
                cli::GaussianLocalPurpose::DeterministicReplay => {
                    GaussianPairwiseLocalPurposeV1::DeterministicReplay
                }
            };
            return codex_hepta_infer_worker_host::run_gaussian_pairwise_worker_stdio_v1(purpose);
        }
        let _ = invocation;
        anyhow::bail!("Gaussian worker profile is unavailable in this build");
    }
    codex_arg0::arg0_dispatch_or_else(|paths| async move {
        run(paths).await.map_err(anyhow::Error::from_boxed)
    })
}

async fn run(
    paths: codex_arg0::Arg0DispatchPaths,
) -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    let options = match cli::parse(std::env::args().skip(1))? {
        cli::Invocation::Help => {
            println!(
                "hepta-infer-worker --profile native-app-server --agentd-socket PATH --agent-id ID --generation N --model MODEL --journal PATH --request-id ID --maximum-in-flight N --final-use-authority-config ABSOLUTE_JSON [--intelligence-run-id ID --intelligence-revision N --intelligence-context-digest HEX --intelligence-envelope-digest HEX] [--context-query TEXT] [--timeout-ms N] [--shared-learning-config ABSOLUTE_JSON --shared-learning-config-digest HEX]\nAlternative numerical profile: --profile hcsn-lattice-query --query-config ABSOLUTE_JSON --query-config-digest HEX --state 0..8. Requires an already registered DatasetIndependent head and returns exact read-only advice.\nTwo-payload profile: --profile hcsn-stopping-comparison --query-config ABSOLUTE_JSON --query-config-digest HEX. Both registered payloads must share the exact c=1/64 objective; this returns mathematical advice only.\nDirect parameter publication: --profile hcsn-authored-publication --publication-config ABSOLUTE_JSON --publication-config-digest HEX. Requires the original Generator Decision/ACK and external signed CURRENT. Use hcsn-authored-publication-history with a historical descriptor for read-only ACK lookup; neither profile grants selection or task effects.\nReads one prompt from stdin; an independent final-use authority must sign the exact turn/start binding before model dispatch.\n--context-query and --intelligence-* are mutually exclusive until the owner provides a combined final-use port."
            );
            return Ok(());
        }
        cli::Invocation::GaussianPairwise(_) => {
            return Err("Gaussian profile must enter before owner startup".into());
        }
        cli::Invocation::Run(options) => *options,
        cli::Invocation::Lattice(options) => return lattice::run(paths, options).await,
        cli::Invocation::StoppingComparison(options) => return stopping::run(paths, options).await,
        cli::Invocation::Authored(options) => return authored::run(paths, options).await,
    };
    let shared = shared::Prepared::open(&options)?;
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
    let mut daemon_error = None;
    let result = match (shared, intelligence) {
        (Some(prepared), Some(binding)) => {
            match prepared
                .run(
                    paths,
                    &driver,
                    &mut control,
                    admission,
                    prompt,
                    binding,
                    &cancellation,
                )
                .await
            {
                Ok(finished) => {
                    eprintln!("learning capture: {:?}", finished.run.capture);
                    daemon_error = finished.daemon_error;
                    Ok(finished.run.output)
                }
                Err(error) => Err(error),
            }
        }
        (Some(_), None) => Err("shared learning requires a complete intelligence handoff".into()),
        (None, Some(binding)) => {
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
    };
    signal_task.abort();
    let output = result?;
    println!("{}", serde_json::to_string(&output)?);
    if let Some(error) = daemon_error {
        return Err(format!("Agentd stopped with an owner error after the worker result; durable journals retained: {error}").into());
    }
    if !output.terminal_observed {
        return Err("model outcome is indeterminate; this request was not replayed".into());
    }
    if !output.succeeded() {
        return Err("model run lacks successful completion with verified owner authority".into());
    }
    Ok(())
}
