//! Narrow ordinary Full daemon composition; finite Root Notes is not this profile.
//! Recovery authority is supplied by trusted process startup, never a Cell artifact.

use std::ffi::OsString;

use codex_hepta_agentd::AgentdConfig;
use codex_hepta_infer_worker_host::smollm_cognitive_host::PreparedSmolLmAgentdV1;
use codex_hepta_infer_worker_host::smollm_cognitive_host::prepare_smollm_cell_neural_agentd_v2;
use codex_hepta_infer_worker_host::smollm_cognitive_host::prepare_smollm_neural_agentd_v1;
use codex_hepta_infer_worker_host::smollm_cognitive_process::load_smollm_cognitive_cell_host_inputs_v2;
use codex_hepta_infer_worker_host::smollm_cognitive_process::load_smollm_cognitive_host_inputs_v2;
use codex_utils_absolute_path::AbsolutePathBuf;

#[path = "smollm_cognitive_daemon_args.rs"]
mod args;

pub(super) fn run(arguments: impl Iterator<Item = OsString>) -> anyhow::Result<()> {
    let arguments = arguments.collect::<Vec<_>>();
    let help_requested = match arguments.as_slice() {
        [flag] => flag == "--help",
        [flag, format, help] => {
            flag == "--host-format"
                && matches!(format.to_str(), Some("owner-v2" | "cell-v2"))
                && help == "--help"
        }
        _ => false,
    };
    if help_requested {
        println!(
            "Usage: hepta-neural-agentd --host-format owner-v2|cell-v2 \\
             --host-config ABSOLUTE_FILE --host-config-sha256 NONZERO_SHA256 \\
             --evidence-recovery-frontier-file ABSOLUTE_FILE \\
             --evidence-recovery-frontier-trust-file ABSOLUTE_FILE\n\
             Both recovery inputs are mandatory independent trusted startup inputs.\n\
             Optional: --evidence-trust-file ABSOLUTE_FILE; \\
             --authbus-trust-file ABSOLUTE_FILE with --authbus-checkpoint-file ABSOLUTE_FILE; \\
             --objective-profile-file ABSOLUTE_FILE (requires the AuthBus pair).\n\
             Only the ordinary Full profile is accepted; finite Root Notes flags are rejected.\n\
             Startup retains the existing registry, generation, recovery, FinalUse and owner checks."
        );
        return Ok(());
    }
    let args = args::StartupInputs::parse(arguments.into_iter())?;
    // Exactly the existing ordinary registry/generation/path and writer-lock owner.
    // No registry, Root authority, recovery image or issuer is created here.
    let config = AgentdConfig::from_process_environment()?;
    let home = AbsolutePathBuf::from_absolute_path(&config.identity().home_root)?;
    codex_utils_home_dir::set_process_codex_home_override(home)?;
    codex_arg0::arg0_dispatch_or_else(move |arg0_paths| async move {
        // The explicit V4 receiver retains the original read-only gate before
        // Cell preparation can open FinalUse or DurableInferenceControl.
        codex_hepta_agentd::preflight_evidence_recovery_paths(
            config.identity(),
            &args.recovery_frontier,
            &args.recovery_trust,
        )
        .await?;
        let mut config = config
            .with_evidence_recovery_frontier_files(args.recovery_frontier, args.recovery_trust);
        if let Some(authbus) = args.authbus {
            config = config
                .with_authbus_trust_file(authbus.trust)
                .with_authbus_checkpoint_file(authbus.checkpoint);
        }
        if let Some(path) = args.evidence_trust {
            config = config.with_evidence_trust_file(path);
        }
        if let Some(path) = args.objective_profile {
            config = config.with_objective_profile_file(path);
        }
        let prepared = match args.host_format {
            args::HostFormat::OwnerV2 => {
                let inputs = load_smollm_cognitive_host_inputs_v2(
                    &args.host_config,
                    args.host_config_sha256,
                )
                .map_err(anyhow::Error::msg)?;
                prepare_smollm_neural_agentd_v1(config, inputs).await
            }
            args::HostFormat::CellV2 => {
                let inputs = load_smollm_cognitive_cell_host_inputs_v2(
                    &args.host_config,
                    args.host_config_sha256,
                )
                .map_err(anyhow::Error::msg)?;
                prepare_smollm_cell_neural_agentd_v2(config, inputs).await
            }
        }
        .map_err(anyhow::Error::msg)?;
        let PreparedSmolLmAgentdV1 { config, session } = prepared;
        // Do not use ? before explicit unload: a failed original run still owns
        // the loaded inference session until shutdown has been observed.
        let run_result = codex_hepta_agentd::run_with_evidence_recovery_v4(config, arg0_paths).await;
        let shutdown_result = session.shutdown().await;
        match (run_result, shutdown_result) {
            (Ok(()), Ok(())) => Ok(()),
            (Err(run_error), Ok(())) => Err(anyhow::Error::new(run_error)),
            (Ok(()), Err(shutdown_error)) => {
                anyhow::bail!("neural terminal unload failed: {shutdown_error}")
            }
            (Err(run_error), Err(shutdown_error)) => Err(anyhow::Error::new(run_error).context(
                format!("neural terminal unload also failed: {shutdown_error}"),
            )),
        }
    })
}
