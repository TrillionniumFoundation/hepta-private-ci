use std::path::PathBuf;

use codex_hepta_agentd::AgentdConfig;
use codex_hepta_agentd::AgentdIntelligenceProductRunnerV1;
use codex_hepta_agentd::IntelligenceAuthorityVerifierV1;
use codex_hepta_agentd::load_plasticity_process_bootstrap_v1;
use codex_hepta_types::Digest32;
use codex_utils_absolute_path::AbsolutePathBuf;
use std::ffi::OsString;
use std::sync::Arc;

mod evidence_cli_profile;
mod evidence_publication_cli;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum EvidenceModeArg {
    Development,
    Production,
}

fn main() -> anyhow::Result<()> {
    let mut config = AgentdConfig::from_process_environment()?;
    let codex_home = AbsolutePathBuf::from_absolute_path(&config.identity().home_root)?;
    codex_utils_home_dir::set_process_codex_home_override(codex_home)?;
    codex_arg0::arg0_dispatch_or_else(move |arg0_paths| async move {
        // Helper re-execs must reach arg0 dispatch before daemon-only flags.
        if matches!(
            evidence_publication_cli::run_if_requested(config.identity()).await?,
            evidence_publication_cli::PublicationCliDisposition::Completed
        ) {
            return Ok(());
        }
        let mut args = std::env::args_os().skip(1);
        let mut authbus_trust = None;
        let mut dev_memory_owner_file = None;
        let mut borrowed_provider_auth_store: Option<PathBuf> = None;
        let mut intelligence_authority_file = None;
        let mut intelligence_authority_signer = None;
        let mut intelligence_authority_verifying_key = None;
        let mut plasticity_bootstrap_descriptor: Option<PathBuf> = None;
        let mut plasticity_bootstrap_descriptor_digest: Option<Digest32> = None;
        let mut objective_profile = None;
        let mut authbus_checkpoint = None;
        let mut evidence_trust = None;
        let mut evidence_mode = None;
        let mut evidence_production_config = None;
        let mut evidence_frontier_signer_trust = None;
        let mut automation_effect_host = None;
        let mut evidence_recovery_frontier = None;
        let mut evidence_recovery_frontier_trust = None;
        while let Some(flag) = args.next() {
            if let Some(value) = flag
                .to_str()
                .and_then(|value| value.strip_prefix("--evidence-mode="))
            {
                anyhow::ensure!(evidence_mode.is_none(), "duplicate --evidence-mode");
                evidence_mode = Some(parse_evidence_mode(value)?);
                continue;
            }
            let path = args
                .next()
                .ok_or_else(|| anyhow::anyhow!("{flag:?} requires a value"))?;
            if flag == "--borrowed-provider-auth-store" {
                anyhow::ensure!(
                    borrowed_provider_auth_store.is_none(),
                    "duplicate --borrowed-provider-auth-store"
                );
                borrowed_provider_auth_store = Some(path.into());
            } else if flag == "--authbus-trust-file" {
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
            } else if flag == "--evidence-mode" {
                anyhow::ensure!(evidence_mode.is_none(), "duplicate --evidence-mode");
                let value = path
                    .into_string()
                    .map_err(|_| anyhow::anyhow!("--evidence-mode must be UTF-8"))?;
                evidence_mode = Some(parse_evidence_mode(&value)?);
            } else if flag == "--evidence-production-config-file" {
                anyhow::ensure!(
                    evidence_production_config.is_none(),
                    "duplicate --evidence-production-config-file"
                );
                evidence_production_config = Some(path);
            } else if flag == "--evidence-frontier-signer-trust-file" {
                anyhow::ensure!(
                    evidence_frontier_signer_trust.is_none(),
                    "duplicate --evidence-frontier-signer-trust-file"
                );
                evidence_frontier_signer_trust = Some(path);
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
        if let Some(source_home) = borrowed_provider_auth_store {
            let store = codex_app_server::BorrowedProviderAuthStore::open_for_operator(
                &source_home,
                &config.identity().home_root,
                &config.identity().workspace,
            )
            .await?;
            config = config.with_borrowed_provider_auth_store(store)?;
        }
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
        let evidence_trust_configured = evidence_trust.is_some();
        if let Some(path) = evidence_trust {
            config = config.with_evidence_trust_file(path.into());
        }
        match evidence_mode.unwrap_or(EvidenceModeArg::Development) {
            EvidenceModeArg::Development => {
                anyhow::ensure!(
                    evidence_production_config.is_none()
                        && evidence_frontier_signer_trust.is_none(),
                    "production evidence files require --evidence-mode=production"
                );
                match (evidence_recovery_frontier, evidence_recovery_frontier_trust) {
                    (Some(frontier), Some(trust)) => {
                        config = config
                            .with_evidence_recovery_frontier_files(frontier.into(), trust.into());
                    }
                    (None, None) => {}
                    _ => anyhow::bail!(
                        "--evidence-recovery-frontier-file and --evidence-recovery-frontier-trust-file must be supplied together"
                    ),
                }
            }
            EvidenceModeArg::Production => {
                anyhow::ensure!(
                    evidence_trust_configured,
                    "production evidence mode requires --evidence-trust-file"
                );
                anyhow::ensure!(
                    evidence_recovery_frontier.is_none()
                        && evidence_recovery_frontier_trust.is_none(),
                    "legacy recovery-frontier flags are forbidden in production evidence mode"
                );
                match (evidence_production_config, evidence_frontier_signer_trust) {
                    (Some(descriptor), Some(signer_trust)) => {
                        let descriptor = PathBuf::from(descriptor);
                        evidence_cli_profile::require_production_descriptor(
                            &config.identity().home_root,
                            &descriptor,
                        )
                        .map_err(anyhow::Error::msg)?;
                        config = config.with_production_evidence_profile_files(
                            descriptor,
                            signer_trust.into(),
                        );
                    }
                    _ => anyhow::bail!(
                        "production evidence mode requires --evidence-production-config-file and --evidence-frontier-signer-trust-file"
                    ),
                }
            }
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

        codex_hepta_agentd::run(config, arg0_paths).await?;
        Ok(())
    })
}

fn parse_evidence_mode(value: &str) -> anyhow::Result<EvidenceModeArg> {
    match value {
        "development" => Ok(EvidenceModeArg::Development),
        "production" => Ok(EvidenceModeArg::Production),
        _ => anyhow::bail!("--evidence-mode must be development or production"),
    }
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
