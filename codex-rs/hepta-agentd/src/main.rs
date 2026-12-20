use std::path::PathBuf;

#[cfg(not(target_os = "linux"))]
use codex_hepta_agentd::AgentdConfig;
use codex_hepta_agentd::AgentdIntelligenceProductRunnerV1;
#[cfg(target_os = "linux")]
use codex_hepta_agentd::AgentdNotesProductionStartup;
use codex_hepta_agentd::IntelligenceAuthorityVerifierV1;
use codex_hepta_agentd::load_plasticity_process_bootstrap_v1;
use codex_hepta_types::Digest32;
use codex_utils_absolute_path::AbsolutePathBuf;
use std::ffi::OsString;
use std::sync::Arc;

fn main() -> anyhow::Result<()> {
    codex_arg0::dispatch_helper_mode();
    let arguments = std::env::args_os().skip(1).collect::<Vec<_>>();
    if arguments
        .first()
        .is_some_and(|arg| arg == "--prepare-evidence-recovery-image")
    {
        return prepare_evidence_image(&arguments);
    }
    #[cfg(target_os = "linux")]
    let (startup, arguments) = AgentdNotesProductionStartup::from_process_environment(arguments)?;
    #[cfg(not(target_os = "linux"))]
    let mut config = AgentdConfig::from_process_environment()?;
    #[cfg(target_os = "linux")]
    let identity = startup.identity();
    #[cfg(not(target_os = "linux"))]
    let identity = config.identity();
    let codex_home = AbsolutePathBuf::from_absolute_path(&identity.home_root)?;
    codex_utils_home_dir::set_process_codex_home_override(codex_home)?;
    codex_arg0::arg0_dispatch_or_else(move |arg0_paths| async move {
        // Helper re-execs must reach arg0 dispatch before daemon-only flags.
        let mut args = arguments.into_iter();
        let mut authbus_trust = None;
        let mut dev_memory_owner_file = None;
        let mut intelligence_authority_file = None;
        let mut intelligence_authority_signer = None;
        let mut intelligence_authority_verifying_key = None;
        let mut plasticity_bootstrap_descriptor: Option<PathBuf> = None;
        let mut plasticity_bootstrap_descriptor_digest: Option<Digest32> = None;
        let mut objective_profile = None;
        let mut authbus_checkpoint = None;
        let mut evidence_trust = None;
        let mut automation_effect_host = None;
        let mut evidence_recovery_frontier = None;
        let mut evidence_recovery_frontier_trust = None;
        while let Some(flag) = args.next() {
            let path = args
                .next()
                .ok_or_else(|| anyhow::anyhow!("{flag:?} requires a path"))?;
            if flag == "--authbus-trust-file" {
                anyhow::ensure!(authbus_trust.is_none(), "duplicate --authbus-trust-file");
                authbus_trust = Some(path);
            } else if flag == "--dev-memory-owner-file" {
                anyhow::ensure!(
                    dev_memory_owner_file.is_none(),
                    "duplicate --dev-memory-owner-file"
                );
                dev_memory_owner_file = Some(path);
            } else if flag == "--plasticity-bootstrap-descriptor" {
                anyhow::ensure!(
                    plasticity_bootstrap_descriptor.is_none(),
                    "duplicate --plasticity-bootstrap-descriptor"
                );
                plasticity_bootstrap_descriptor = Some(path.into());
            } else if flag == "--plasticity-bootstrap-descriptor-digest" {
                anyhow::ensure!(
                    plasticity_bootstrap_descriptor_digest.is_none(),
                    "duplicate --plasticity-bootstrap-descriptor-digest"
                );
                let value = path
                    .into_string()
                    .map_err(|_| anyhow::anyhow!("plasticity descriptor digest must be UTF-8"))?;
                plasticity_bootstrap_descriptor_digest =
                    Some(value.parse::<Digest32>().map_err(|error| {
                        anyhow::anyhow!("invalid plasticity descriptor digest: {error}")
                    })?);
            } else if flag == "--intelligence-authority-file" {
                anyhow::ensure!(
                    intelligence_authority_file.is_none(),
                    "duplicate --intelligence-authority-file"
                );
                intelligence_authority_file = Some(PathBuf::from(path));
            } else if flag == "--intelligence-authority-signer" {
                anyhow::ensure!(
                    intelligence_authority_signer.is_none(),
                    "duplicate --intelligence-authority-signer"
                );
                intelligence_authority_signer = Some(
                    path.into_string()
                        .map_err(|_| anyhow::anyhow!("intelligence signer must be UTF-8"))?,
                );
            } else if flag == "--intelligence-authority-verifying-key" {
                anyhow::ensure!(
                    intelligence_authority_verifying_key.is_none(),
                    "duplicate --intelligence-authority-verifying-key"
                );
                intelligence_authority_verifying_key = Some(parse_verifying_key_hex(path)?);
            } else if flag == "--objective-profile-file" {
                anyhow::ensure!(
                    objective_profile.is_none(),
                    "duplicate --objective-profile-file"
                );
                objective_profile = Some(path);
            } else if flag == "--automation-effect-host-file" {
                anyhow::ensure!(
                    automation_effect_host.is_none(),
                    "duplicate --automation-effect-host-file"
                );
                automation_effect_host = Some(path);
            } else if flag == "--authbus-checkpoint-file" {
                anyhow::ensure!(
                    authbus_checkpoint.is_none(),
                    "duplicate --authbus-checkpoint-file"
                );
                authbus_checkpoint = Some(path);
            } else if flag == "--evidence-trust-file" {
                anyhow::ensure!(evidence_trust.is_none(), "duplicate --evidence-trust-file");
                evidence_trust = Some(path);
            } else if flag == "--evidence-recovery-frontier-file" {
                anyhow::ensure!(
                    evidence_recovery_frontier.is_none(),
                    "duplicate --evidence-recovery-frontier-file"
                );
                evidence_recovery_frontier = Some(path);
            } else if flag == "--evidence-recovery-frontier-trust-file" {
                anyhow::ensure!(
                    evidence_recovery_frontier_trust.is_none(),
                    "duplicate --evidence-recovery-frontier-trust-file"
                );
                evidence_recovery_frontier_trust = Some(path);
            } else {
                anyhow::bail!("unknown Agentd argument {flag:?}");
            }
        }
        // Parsing and the read-only image gate precede Root's mutable
        // consumer recovery. Startup still owns its original descriptors and
        // has already completed the required single-threaded credential drop.
        let (frontier, trust) = match (
            evidence_recovery_frontier.as_ref(),
            evidence_recovery_frontier_trust.as_ref(),
        ) {
            (Some(frontier), Some(trust)) => (frontier, trust),
            _ => anyhow::bail!(
                "both evidence recovery frontier and signer trust are required before Agentd startup"
            ),
        };
        #[cfg(target_os = "linux")]
        let recovery_identity = startup.identity();
        #[cfg(not(target_os = "linux"))]
        let recovery_identity = config.identity();
        codex_hepta_agentd::preflight_evidence_recovery_paths(
            recovery_identity,
            std::path::Path::new(frontier),
            std::path::Path::new(trust),
        )
        .await?;
        #[cfg(target_os = "linux")]
        let (mut config, notes_launch) = startup.receive().await?;

        match (
            intelligence_authority_file,
            intelligence_authority_signer,
            intelligence_authority_verifying_key,
        ) {
            (None, None, None) => {}
            (Some(path), Some(signer_id), Some(verifying_key)) => {
                let runner = AgentdIntelligenceProductRunnerV1::new(
                    path,
                    IntelligenceAuthorityVerifierV1 {
                        signer_id,
                        verifying_key,
                    },
                )?;
                config = config.with_intelligence_product_runner(Arc::new(runner))?;
            }
            _ => {
                return Err(anyhow::anyhow!(
                    "--intelligence-authority-file, --intelligence-authority-signer and --intelligence-authority-verifying-key must be supplied together"
                ));
            }
        }
        anyhow::ensure!(
            authbus_trust.is_some() == authbus_checkpoint.is_some(),
            "--authbus-trust-file and --authbus-checkpoint-file must be configured together"
        );
        if let (Some(trust), Some(checkpoint)) = (authbus_trust, authbus_checkpoint) {
            config = config
                .with_authbus_trust_file(trust.into())
                .with_authbus_checkpoint_file(checkpoint.into());
        }
        if let Some(path) = dev_memory_owner_file {
            config = config.with_dev_memory_owner_file(path.into());
        }
        if let Some(path) = automation_effect_host {
            config = config.with_automation_effect_host_file(path.into());
        }
        if let Some(path) = objective_profile {
            config = config.with_objective_profile_file(path.into());
        }
        if let Some(path) = evidence_trust {
            config = config.with_evidence_trust_file(path.into());
        }
        match (evidence_recovery_frontier, evidence_recovery_frontier_trust) {
            (Some(frontier), Some(trust)) => {
                config =
                    config.with_evidence_recovery_frontier_files(frontier.into(), trust.into());
            }
            (None, None) => {}
            _ => anyhow::bail!(
                "--evidence-recovery-frontier-file and --evidence-recovery-frontier-trust-file must be supplied together"
            ),
        }

        match (
            plasticity_bootstrap_descriptor,
            plasticity_bootstrap_descriptor_digest,
        ) {
            (Some(path), Some(expected_digest)) => {
                let bootstrap = load_plasticity_process_bootstrap_v1(
                    &path,
                    expected_digest,
                    config.identity(),
                )?;
                config = config.with_plasticity_runtime_bootstrap(bootstrap)?;
            }
            (None, None) => {}
            _ => anyhow::bail!(
                "--plasticity-bootstrap-descriptor and its digest must be supplied together"
            ),
        }

        #[cfg(target_os = "linux")]
        match notes_launch {
            Some(launch) => launch.run(config).await?,
            None => codex_hepta_agentd::run(config, arg0_paths).await?,
        }
        #[cfg(not(target_os = "linux"))]
        codex_hepta_agentd::run(config, arg0_paths).await?;
        Ok(())
    })
}

fn parse_verifying_key_hex(value: OsString) -> anyhow::Result<[u8; 32]> {
    let value = value
        .into_string()
        .map_err(|_| anyhow::anyhow!("intelligence verifying key must be UTF-8 hex"))?;
    anyhow::ensure!(
        value.len() == 64 && value.bytes().all(|byte| byte.is_ascii_hexdigit()),
        "intelligence verifying key must contain exactly 64 hex characters"
    );
    let mut output = [0_u8; 32];
    for (index, slot) in output.iter_mut().enumerate() {
        let offset = index * 2;
        *slot = u8::from_str_radix(&value[offset..offset + 2], 16)
            .map_err(|_| anyhow::anyhow!("invalid intelligence verifying key hex"))?;
    }
    Ok(output)
}

/// Offline maintenance is selected before daemon startup adopts any Root lane.
/// It returns unsigned facts; it cannot issue or install a recovery authority.
fn prepare_evidence_image(arguments: &[OsString]) -> anyhow::Result<()> {
    anyhow::ensure!(
        arguments.len() == 8
            && arguments[0] == "--prepare-evidence-recovery-image"
            && arguments[2] == "--fleet-root"
            && arguments[4] == "--agent-id"
            && arguments[6] == "--generation",
        "usage: --prepare-evidence-recovery-image initialize|migrate --fleet-root PATH --agent-id ID --generation N"
    );
    let mode = if arguments[1] == "initialize" {
        codex_hepta_agentd::EvidenceRecoveryImageMode::Initialize
    } else if arguments[1] == "migrate" {
        codex_hepta_agentd::EvidenceRecoveryImageMode::Migrate
    } else {
        anyhow::bail!("image preparation mode must be initialize or migrate")
    };
    let fleet_root = PathBuf::from(&arguments[3]);
    let agent_id = codex_hepta_contracts::AgentId::parse(
        arguments[5]
            .to_str()
            .ok_or_else(|| anyhow::anyhow!("image Agent id must be UTF-8"))?,
    )
    .map_err(anyhow::Error::msg)?;
    let generation = arguments[7]
        .to_str()
        .ok_or_else(|| anyhow::anyhow!("image generation must be UTF-8"))?
        .parse::<u64>()?;
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()?;
    let prepared = runtime.block_on(codex_hepta_agentd::prepare_evidence_recovery_image(
        &fleet_root,
        &agent_id,
        generation,
        mode,
    ))?;
    // The owner API has already closed its exact pool and rechecked Registry.
    // No signing key or frontier is generated or installed by this command.
    let bytes = serde_json::to_vec(&prepared)?;
    use std::io::Write as _;
    let mut output = std::io::stdout().lock();
    output.write_all(&bytes)?;
    output.write_all(b"\n")?;
    output.flush()?;
    Ok(())
}
