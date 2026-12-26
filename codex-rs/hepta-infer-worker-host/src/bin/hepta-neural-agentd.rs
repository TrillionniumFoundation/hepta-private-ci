//! Explicit qualified-neural composition around the original Agentd runtime.

#[cfg(target_os = "linux")]
#[path = "../smollm_cognitive_daemon_args.rs"]
mod startup_args;

#[cfg(target_os = "linux")]
fn main() -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    use codex_hepta_agentd::AgentdConfig;
    use codex_hepta_agentd::preflight_evidence_recovery;
    use codex_hepta_infer_worker_host::smollm_cognitive_host::SmolLmCognitiveCellHostInputsV2;
    use codex_hepta_infer_worker_host::smollm_cognitive_host::SmolLmCognitiveHostInputsV1;
    use codex_hepta_infer_worker_host::smollm_cognitive_host::SmolLmCognitiveHostInputsV2;
    use codex_hepta_infer_worker_host::smollm_cognitive_host::prepare_smollm_cell_neural_agentd_v2;
    use codex_hepta_infer_worker_host::smollm_cognitive_host::prepare_smollm_neural_agentd_v1;
    use codex_hepta_infer_worker_host::smollm_cognitive_host::prepare_smollm_neural_agentd_v2;
    use codex_hepta_infer_worker_host::smollm_cognitive_process::load_smollm_cognitive_cell_host_inputs_v2;
    use codex_hepta_infer_worker_host::smollm_cognitive_process::load_smollm_cognitive_host_inputs_v1;
    use codex_hepta_infer_worker_host::smollm_cognitive_process::load_smollm_cognitive_host_inputs_v2;
    use codex_utils_absolute_path::AbsolutePathBuf;
    use std::io;
    use std::os::unix::fs::MetadataExt;
    use std::os::unix::fs::OpenOptionsExt;

    enum HostInputs {
        OwnerV1(Box<SmolLmCognitiveHostInputsV1>),
        OwnerV2(Box<SmolLmCognitiveHostInputsV2>),
        CellV2(Box<SmolLmCognitiveCellHostInputsV2>),
    }

    // Helper re-execs must reach the original dispatch before daemon flags.
    codex_arg0::arg0_dispatch_or_else_with_preflight(|| {
        let arguments = std::env::args_os().skip(/*n*/ 1).collect::<Vec<_>>();
        let cell_v2 = arguments.windows(/*size*/ 2)
            .any(|pair| pair[0] == "--host-format" && pair[1] == "cell-v2");
        if cell_v2 {
            // An anonymous sealed ELF cannot supply the original path-based
            // helper re-execs inside a fresh sandbox PID namespace. Reject this
            // unsupported image before aliases, qualifications or model owners.
            let message = "Cell-v2 requires a reopenable native image for original helper/sandbox routes; anonymous sealed-image execution is unavailable";
            let image = std::fs::File::open("/proc/self/exe")?.metadata()?;
            let path = std::env::current_exe()?;
            let reopened = std::fs::OpenOptions::new().read(true)
                .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
                .open(path).map_err(|_| io::Error::other(message))?.metadata()?;
            if !reopened.is_file() || (image.dev(), image.ino()) != (reopened.dev(), reopened.ino()) {
                return Err(io::Error::other(message).into());
            }
        }
        Ok(|arg0_paths| async move {
        let arguments = std::env::args_os().skip(/*n*/ 1).collect::<Vec<_>>();
        let metadata_help = match arguments.as_slice() {
            [flag] => flag == "--help",
            [flag, format, help] => flag == "--host-format"
                && matches!(format.to_str(), Some("owner-v1" | "owner-v2" | "cell-v2"))
                && help == "--help",
            _ => false,
        };
        if metadata_help {
            println!("hepta-neural-agentd --host-config ABSOLUTE_JSON --host-config-sha256 HEX --evidence-recovery-frontier-file ABSOLUTE_JSON --evidence-recovery-frontier-trust-file ABSOLUTE_JSON [--host-format owner-v1|owner-v2|cell-v2]\nUses the normal HEPTA_AGENT_* identity and original Agentd runtime. owner-v1 (default) retains the original host-v1 decoder. owner-v2 requires the independently pinned runtime snapshot in hepta-smollm-cognitive-host-v2. cell-v2 requires hepta-smollm-cognitive-cell-host-v2 with pinned runtime, complete TCD1 and sidecar bytes. All formats require the original independent evidence recovery admission before protected host decoding and model preparation, real product-qualified neural bootstrap v3, and independently operated Unix FinalUse admission.\nOptional: --evidence-trust-file ABSOLUTE_JSON; --authbus-trust-file ABSOLUTE_JSON with --authbus-checkpoint-file ABSOLUTE_JSON; --objective-profile-file ABSOLUTE_JSON requires the AuthBus pair. Finite Root Notes and unqualified-model flags are not accepted.");
            return Ok(());
        }
        let args = startup_args::StartupInputs::parse(arguments.into_iter())
            .map_err(|error| io::Error::other(error.to_string()))?;
        let mut config = AgentdConfig::from_process_environment()?
            .with_evidence_recovery_frontier_files(args.recovery_frontier, args.recovery_trust);
        // The registered identity retains its existing writer lock. Admit the
        // original read-only recovery image before decoding host inputs or
        // opening any model, inference journal or FinalUse owner.
        preflight_evidence_recovery(&config).await?;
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
        // Preserve each current protected snapshot decoder and preparation API.
        let inputs = match args.host_format {
            startup_args::HostFormat::OwnerV1 => HostInputs::OwnerV1(Box::new(
                load_smollm_cognitive_host_inputs_v1(&args.host_config, args.host_config_sha256)
                    .map_err(io::Error::other)?)),
            startup_args::HostFormat::OwnerV2 => HostInputs::OwnerV2(Box::new(
                load_smollm_cognitive_host_inputs_v2(&args.host_config, args.host_config_sha256)
                    .map_err(io::Error::other)?)),
            startup_args::HostFormat::CellV2 => HostInputs::CellV2(Box::new(
                load_smollm_cognitive_cell_host_inputs_v2(&args.host_config, args.host_config_sha256)
                    .map_err(io::Error::other)?)),
        };
        let codex_home = AbsolutePathBuf::from_absolute_path(&config.identity().home_root)?;
        codex_utils_home_dir::set_process_codex_home_override(codex_home)?;
        let prepared = match inputs {
            HostInputs::OwnerV1(inputs) => {
                prepare_smollm_neural_agentd_v1(config, *inputs).await.map_err(io::Error::other)?
            }
            HostInputs::OwnerV2(inputs) => {
                prepare_smollm_neural_agentd_v2(config, *inputs).await.map_err(io::Error::other)?
            }
            HostInputs::CellV2(inputs) => {
                prepare_smollm_cell_neural_agentd_v2(config, *inputs).await.map_err(io::Error::other)?
            }
        };
        // The normal control socket and CognitiveContext route own evidence of
        // later use. Merely loading a model emits no synthetic success receipt.
        let result = codex_hepta_agentd::run(prepared.config, arg0_paths).await;
        let unloaded = prepared.session.shutdown().await;
        match (result, unloaded) {
            (Ok(()), Ok(())) => Ok(()),
            (Err(error), Ok(())) => Err(error.into()),
            (Ok(()), Err(error)) => Err(io::Error::other(error).into()),
            (Err(run), Err(unload)) => Err(io::Error::other(format!("Agentd failed: {run}; terminal unload failed: {unload}")).into()),
        }
        })
    }).map_err(Into::into)
}

#[cfg(not(target_os = "linux"))]
fn main() -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    Err("the qualified SmolLM cognitive host requires the Linux observed-process profile".into())
}
