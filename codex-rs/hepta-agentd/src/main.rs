use std::path::Path;
use std::path::PathBuf;

#[cfg(not(target_os = "linux"))]
use codex_hepta_agentd::AgentdConfig;
use codex_hepta_agentd::AgentdIntelligenceProductRunnerV1;
#[cfg(target_os = "linux")]
use codex_hepta_agentd::AgentdNotesProductionStartup;
use codex_hepta_agentd::IntelligenceAuthorityRollbackGuardV1;
use codex_hepta_agentd::IntelligenceAuthorityVerifierV1;
use codex_hepta_agentd::load_cognitive_process_bootstrap_v1;
use codex_hepta_agentd::load_native_capture_process_bootstrap_v1;
use codex_hepta_agentd::load_intuition_policy_process_bootstrap_v1;
use codex_hepta_agentd::load_plasticity_process_bootstrap_v1;
use codex_hepta_types::Digest32;
use codex_utils_absolute_path::AbsolutePathBuf;
use std::ffi::OsString;
use std::sync::Arc;

const USAGE: &str = "\
Usage: codex-hepta-agentd [OPTIONS]

Options:
  -h, --help                                     Show this help without opening daemon owners
  --authbus-trust-file PATH                       AuthBus trust configuration
  --authbus-checkpoint-file PATH                  External AuthBus replay checkpoint
  --objective-profile-file PATH                  Objective admission profile
  --automation-effect-host-file PATH             Automation effect host configuration
  --evidence-trust-file PATH                      Kernel evidence trust configuration
  --evidence-recovery-frontier-file PATH          Retained evidence recovery frontier
  --evidence-recovery-frontier-trust-file PATH    Trust for the evidence recovery frontier
  --intelligence-authority-file PATH              Current intelligence authority records
  --intelligence-authority-signer ID              Expected intelligence authority signer
  --intelligence-authority-verifying-key HEX      Intelligence authority verification key
  --intelligence-authority-key-epoch N            Expected authority signer key epoch
  --intelligence-authority-rollback-file PATH     Independent durable rollback guard
  --intelligence-authority-initial-epoch N        Original trusted rollback floor epoch
  --intelligence-authority-initial-manifest-digest HEX
                                                  Original trusted rollback floor digest
  --plasticity-bootstrap-descriptor PATH          Existing plasticity owner descriptor
  --plasticity-bootstrap-descriptor-digest HEX    Expected plasticity descriptor digest
  --intuition-policy-bootstrap-descriptor PATH    Existing intuition policy owner descriptor
  --intuition-policy-bootstrap-descriptor-digest HEX
                                                  Expected intuition policy descriptor digest

Required daemon environment:
  HEPTA_FLEET_ROOT, HEPTA_AGENT_ID, HEPTA_AGENT_GENERATION,
  HEPTA_AGENT_HOME, HEPTA_AGENT_RUN_ROOT, CODEX_HOME.
  The current directory must match the registered agent workspace.

AuthBus trust/checkpoint, evidence frontier/trust, and each descriptor/digest
must be supplied together. All seven intelligence authority options form one group.
";

fn main() -> anyhow::Result<()> {
    // Only the daemon's bare help is environment-independent. Helper aliases
    // and reserved argv1 dispatches must retain their existing arg0 path.
    let mut help_args = std::env::args_os();
    let argv0 = help_args.next().unwrap_or_default();
    let daemon_name = Path::new(&argv0).file_name().is_some_and(|name| {
        matches!(
            name.to_str(),
            Some(
                "codex-hepta-agentd"
                    | "codex-hepta-agentd.exe"
                    | "hepta-agentd"
                    | "hepta-agentd.exe"
            )
        )
    });
    if daemon_name
        && help_args
            .next()
            .is_some_and(|arg| arg == "--help" || arg == "-h")
        && help_args.next().is_none()
    {
        print!("{USAGE}");
        return Ok(());
    }
    codex_arg0::arg0_dispatch_or_else_with_preflight(|| {
        // Dispatch helpers before reading daemon configuration or setting its home.
        let arguments = std::env::args_os().skip(1).collect::<Vec<_>>();
        let prepare_image = arguments
            .first()
            .is_some_and(|arg| arg == "--prepare-evidence-recovery-image");
        let (config, arguments) = if prepare_image {
            (None, arguments)
        } else {
            #[cfg(target_os = "linux")]
            let (config, arguments) =
                AgentdNotesProductionStartup::from_process_environment(arguments)?;
            #[cfg(not(target_os = "linux"))]
            let (config, arguments) = (AgentdConfig::from_process_environment()?, arguments);
            let codex_home = AbsolutePathBuf::from_absolute_path(&config.identity().home_root)?;
            codex_utils_home_dir::set_process_codex_home_override(codex_home)?;
            (Some(config), arguments)
        };
        Ok(move |arg0_paths| async move {
            let Some(config) = config else {
                return prepare_evidence_image(&arguments).await;
            };
            #[cfg(target_os = "linux")]
            let (mut config, notes_launch) = config.receive().await?;
            #[cfg(not(target_os = "linux"))]
            let mut config = config;
            // Helper re-execs must reach arg0 dispatch before daemon-only flags.
            let mut args = arguments.into_iter();
            let mut authbus_trust = None;
            let mut dev_memory_owner_file = None;
            let mut intelligence_authority_file = None;
            let mut intelligence_authority_signer = None;
            let mut intelligence_authority_verifying_key = None;
            let mut intelligence_authority_key_epoch = None;
            let mut intelligence_authority_rollback_file = None;
            let mut intelligence_authority_initial_epoch = None;
            let mut intelligence_authority_initial_manifest_digest = None;
            let mut cognitive_bootstrap_descriptor: Option<PathBuf> = None;
            let mut cognitive_bootstrap_descriptor_digest: Option<Digest32> = None;
            let mut intuition_bootstrap_descriptor: Option<PathBuf> = None;
            let mut intuition_bootstrap_descriptor_digest: Option<Digest32> = None;
            let mut plasticity_bootstrap_descriptor: Option<PathBuf> = None;
            let mut plasticity_bootstrap_descriptor_digest: Option<Digest32> = None;
            let mut native_capture_descriptor: Option<PathBuf> = None;
            let mut native_capture_descriptor_digest: Option<Digest32> = None;
            let mut objective_profile = None;
            let mut checkpointed_objective_profile = None;
            let mut checkpointed_objective_checkpoint = None;
            let mut app_server_profile = None;
            let mut authbus_checkpoint = None;
            let mut evidence_trust = None;
            let mut automation_effect_host = None;
            let mut evidence_recovery_frontier = None;
            let mut evidence_recovery_frontier_trust = None;
            let mut borrowed_provider_auth_store = None;
            while let Some(flag) = args.next() {
                let path = args
                    .next()
                    .ok_or_else(|| anyhow::anyhow!("{flag:?} requires a path"))?;
                if flag == "--app-server-profile" {
                    anyhow::ensure!(
                        app_server_profile.is_none(),
                        "duplicate --app-server-profile"
                    );
                    anyhow::ensure!(
                        path == "original-notes-seed",
                        "unsupported App Server profile {path:?}"
                    );
                    app_server_profile = Some(path);
                } else if flag == "--borrowed-provider-auth-store" {
                    anyhow::ensure!(
                        borrowed_provider_auth_store.is_none(),
                        "duplicate --borrowed-provider-auth-store"
                    );
                    borrowed_provider_auth_store = Some(PathBuf::from(path));
                } else if flag == "--authbus-trust-file" {
                    anyhow::ensure!(authbus_trust.is_none(), "duplicate --authbus-trust-file");
                    authbus_trust = Some(path);
                } else if flag == "--dev-memory-owner-file" {
                    anyhow::ensure!(
                        dev_memory_owner_file.is_none(),
                        "duplicate --dev-memory-owner-file"
                    );
                    dev_memory_owner_file = Some(path);
                } else if flag == "--cognitive-bootstrap-descriptor" {
                    anyhow::ensure!(
                        cognitive_bootstrap_descriptor.is_none(),
                        "duplicate --cognitive-bootstrap-descriptor"
                    );
                    cognitive_bootstrap_descriptor = Some(PathBuf::from(path));
                } else if flag == "--cognitive-bootstrap-descriptor-digest" {
                    anyhow::ensure!(
                        cognitive_bootstrap_descriptor_digest.is_none(),
                        "duplicate --cognitive-bootstrap-descriptor-digest"
                    );
                    let value = path.into_string().map_err(|_| {
                        anyhow::anyhow!("cognitive descriptor digest must be UTF-8")
                    })?;
                    cognitive_bootstrap_descriptor_digest =
                        Some(value.parse::<Digest32>().map_err(|error| {
                            anyhow::anyhow!("invalid cognitive descriptor digest: {error}")
                        })?);
                } else if flag == "--native-capture-descriptor" {
                    anyhow::ensure!(
                        native_capture_descriptor.is_none(),
                        "duplicate --native-capture-descriptor"
                    );
                    native_capture_descriptor = Some(path.into());
                } else if flag == "--native-capture-descriptor-digest" {
                    anyhow::ensure!(
                        native_capture_descriptor_digest.is_none(),
                        "duplicate --native-capture-descriptor-digest"
                    );
                    let value = path
                        .into_string()
                        .map_err(|_| anyhow::anyhow!("capture digest must be UTF-8"))?;
                    native_capture_descriptor_digest = Some(value.parse::<Digest32>()?);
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
                    let value = path.into_string().map_err(|_| {
                        anyhow::anyhow!("plasticity descriptor digest must be UTF-8")
                    })?;
                    plasticity_bootstrap_descriptor_digest =
                        Some(value.parse::<Digest32>().map_err(|error| {
                            anyhow::anyhow!("invalid plasticity descriptor digest: {error}")
                        })?);
                } else if flag == "--intuition-policy-bootstrap-descriptor" {
                    anyhow::ensure!(
                        intuition_bootstrap_descriptor.is_none(),
                        "duplicate --intuition-policy-bootstrap-descriptor"
                    );
                    intuition_bootstrap_descriptor = Some(path.into());
                } else if flag == "--intuition-policy-bootstrap-descriptor-digest" {
                    anyhow::ensure!(
                        intuition_bootstrap_descriptor_digest.is_none(),
                        "duplicate --intuition-policy-bootstrap-descriptor-digest"
                    );
                    let value = path.into_string().map_err(|_| {
                        anyhow::anyhow!("intuition policy descriptor digest must be UTF-8")
                    })?;
                    intuition_bootstrap_descriptor_digest = Some(value.parse::<Digest32>()?);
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
                } else if flag == "--intelligence-authority-key-epoch" {
                    anyhow::ensure!(
                        intelligence_authority_key_epoch.is_none(),
                        "duplicate --intelligence-authority-key-epoch"
                    );
                    intelligence_authority_key_epoch = Some(parse_positive_epoch(path)?);
                } else if flag == "--intelligence-authority-rollback-file" {
                    anyhow::ensure!(
                        intelligence_authority_rollback_file.is_none(),
                        "duplicate --intelligence-authority-rollback-file"
                    );
                    intelligence_authority_rollback_file = Some(PathBuf::from(path));
                } else if flag == "--intelligence-authority-initial-epoch" {
                    anyhow::ensure!(
                        intelligence_authority_initial_epoch.is_none(),
                        "duplicate --intelligence-authority-initial-epoch"
                    );
                    intelligence_authority_initial_epoch = Some(parse_positive_epoch(path)?);
                } else if flag == "--intelligence-authority-initial-manifest-digest" {
                    anyhow::ensure!(
                        intelligence_authority_initial_manifest_digest.is_none(),
                        "duplicate --intelligence-authority-initial-manifest-digest"
                    );
                    let digest = path
                        .into_string()
                        .map_err(|_| anyhow::anyhow!("intelligence floor digest must be UTF-8"))?
                        .parse::<Digest32>()
                        .map_err(|error| {
                            anyhow::anyhow!("invalid intelligence floor digest: {error}")
                        })?;
                    anyhow::ensure!(
                        !digest.is_zero(),
                        "intelligence floor digest must be nonzero"
                    );
                    intelligence_authority_initial_manifest_digest = Some(digest);
                } else if flag == "--objective-profile-file" {
                    anyhow::ensure!(
                        objective_profile.is_none(),
                        "duplicate --objective-profile-file"
                    );
                    objective_profile = Some(path);
                } else if flag == "--checkpointed-objective-profile-file" {
                    anyhow::ensure!(
                        checkpointed_objective_profile.is_none(),
                        "duplicate --checkpointed-objective-profile-file"
                    );
                    checkpointed_objective_profile = Some(path);
                } else if flag == "--checkpointed-objective-checkpoint-file" {
                    anyhow::ensure!(
                        checkpointed_objective_checkpoint.is_none(),
                        "duplicate --checkpointed-objective-checkpoint-file"
                    );
                    checkpointed_objective_checkpoint = Some(path);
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
            #[cfg(not(target_os = "linux"))]
            anyhow::ensure!(
                app_server_profile.is_none(),
                "original Notes seed App Server profile requires Linux"
            );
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
            match (
                checkpointed_objective_profile,
                checkpointed_objective_checkpoint,
            ) {
                (None, None) => {}
                (Some(profile), Some(checkpoint)) => {
                    #[cfg(unix)]
                    {
                        config = config
                            .with_checkpointed_objective_owner(profile.into(), checkpoint.into())?;
                    }
                    #[cfg(not(unix))]
                    {
                        let _ = (profile, checkpoint);
                        anyhow::bail!("checkpointed objective compatibility owner requires Unix");
                    }
                }
                _ => anyhow::bail!(
                    "--checkpointed-objective-profile-file and --checkpointed-objective-checkpoint-file must be configured together"
                ),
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

            #[cfg(target_os = "linux")]
            if let Some(notes_launch) = notes_launch {
                // The explicit finite launch enforces the same recovery trust
                // prerequisite within its original total startup deadline.
                notes_launch.run(config).await?;
                return Ok(());
            }

            codex_hepta_agentd::preflight_evidence_recovery(&config).await?;

            let borrowed_provider_auth_store =
                if let Some(source_home) = borrowed_provider_auth_store {
                    let identity = config.identity();
                    Some(
                        codex_app_server::BorrowedProviderAuthStore::open_for_operator(
                            &source_home,
                            &identity.home_root,
                            &identity.workspace,
                        )
                        .await?,
                    )
                } else {
                    None
                };

            #[cfg(target_os = "linux")]
            if app_server_profile.is_some() {
                config = config.with_original_notes_seed_only()?;
            }

            match (
                intelligence_authority_file,
                intelligence_authority_signer,
                intelligence_authority_verifying_key,
                intelligence_authority_key_epoch,
                intelligence_authority_rollback_file,
                intelligence_authority_initial_epoch,
                intelligence_authority_initial_manifest_digest,
            ) {
                (None, None, None, None, None, None, None) => {}
                (
                    Some(path),
                    Some(signer_id),
                    Some(verifying_key),
                    Some(key_epoch),
                    Some(rollback_file),
                    Some(initial_epoch),
                    Some(initial_manifest_digest),
                ) => {
                    // These are host-owned inputs. Never derive a new checkpoint
                    // from the candidate manifest or silently reset a missing floor.
                    let rollback = Arc::new(IntelligenceAuthorityRollbackGuardV1::open(
                        &rollback_file,
                        initial_epoch,
                        initial_manifest_digest,
                    )?);
                    let runner = AgentdIntelligenceProductRunnerV1::new(
                        path,
                        IntelligenceAuthorityVerifierV1 {
                            signer_id,
                            verifying_key,
                            signer_key_epoch: key_epoch,
                        },
                        rollback,
                    )?;
                    config = config.with_intelligence_product_runner(Arc::new(runner))?;
                }
                _ => {
                    return Err(anyhow::anyhow!(
                        "intelligence authority requires file, signer, verifying-key, key-epoch, rollback-file, initial-epoch and initial-manifest-digest together"
                    ));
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

            match (
                intuition_bootstrap_descriptor,
                intuition_bootstrap_descriptor_digest,
            ) {
                (Some(path), Some(expected_digest)) => {
                    let bootstrap = load_intuition_policy_process_bootstrap_v1(
                        &path,
                        expected_digest,
                        config.identity(),
                    )?;
                    config = config.with_intuition_policy_host(bootstrap.into_host())?;
                }
                (None, None) => {}
                _ => anyhow::bail!(
                    "--intuition-policy-bootstrap-descriptor and its digest must be supplied together"
                ),
            }

            match (
                cognitive_bootstrap_descriptor,
                cognitive_bootstrap_descriptor_digest,
            ) {
                (Some(path), Some(expected_digest)) => {
                    let bootstrap = load_cognitive_process_bootstrap_v1(
                        &path,
                        expected_digest,
                        config.identity(),
                    )?;
                    config = config.with_evaluated_cognitive_bootstrap(bootstrap)?;
                }
                (None, None) => {}
                _ => anyhow::bail!(
                    "--cognitive-bootstrap-descriptor and its digest must be supplied together"
                ),
            }

            match (native_capture_descriptor, native_capture_descriptor_digest) {
                (None, None) => {}
                (Some(path), Some(digest)) => {
                    let owner =
                        load_native_capture_process_bootstrap_v1(&path, digest, config.identity())
                            .await?;
                    config = config.with_native_capture_process(owner)?;
                }
                _ => anyhow::bail!(
                    "--native-capture-descriptor and its digest must be supplied together"
                ),
            }
            if let Some(provider) = borrowed_provider_auth_store {
                codex_hepta_agentd::run_with_borrowed_provider_auth_store(
                    config, arg0_paths, provider,
                )
                .await?;
            } else {
                codex_hepta_agentd::run(config, arg0_paths).await?;
            }
            Ok(())
        })
    })
}

async fn prepare_evidence_image(arguments: &[OsString]) -> anyhow::Result<()> {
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
    let prepared = codex_hepta_agentd::prepare_evidence_recovery_image(
        &fleet_root,
        &agent_id,
        generation,
        mode,
    )
    .await?;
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

fn parse_positive_epoch(value: OsString) -> anyhow::Result<u64> {
    let epoch = value
        .into_string()
        .map_err(|_| anyhow::anyhow!("intelligence epoch must be UTF-8"))?
        .parse::<u64>()
        .map_err(|error| anyhow::anyhow!("invalid intelligence epoch: {error}"))?;
    anyhow::ensure!(epoch != 0, "intelligence epoch must be nonzero");
    Ok(epoch)
}
