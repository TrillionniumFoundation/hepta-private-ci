use std::path::Path;
use std::path::PathBuf;

#[cfg(target_os = "linux")]
mod main_startup;

#[cfg(not(target_os = "linux"))]
use codex_hepta_agentd::AgentdConfig;
use codex_hepta_agentd::AgentdIntelligenceProductRunnerV1;
use codex_hepta_agentd::IntelligenceAuthorityRollbackGuardV1;
use codex_hepta_agentd::IntelligenceAuthorityVerifierV1;
use codex_hepta_agentd::LeasedMemoryRetrievalProviderV1;
use codex_hepta_agentd::load_intuition_policy_process_bootstrap_v1;
use codex_hepta_agentd::load_native_capture_process_bootstrap_v1;
use codex_hepta_agentd::load_neuron_generation_process_bootstrap_v1;
use codex_hepta_agentd::load_plasticity_process_bootstrap_v1;
use codex_hepta_agentd::load_retrieval_learning_bootstrap_v1;
use codex_hepta_types::Digest32;
use codex_utils_absolute_path::AbsolutePathBuf;
#[cfg(target_os = "linux")]
use main_startup::AgentdStartup;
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
  --intelligence-authority-key-epoch EPOCH         Pinned intelligence signer key epoch
  --intelligence-authority-rollback-file PATH      Independent authority rollback checkpoint
  --intelligence-authority-initial-epoch EPOCH      Retained authority generation floor
  --intelligence-authority-initial-manifest-digest HEX
                                                  Retained authority manifest digest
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
must be supplied together. The seven intelligence authority options form one group.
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
        let arguments = std::env::args_os().skip(1).collect::<Vec<_>>();
        #[cfg(target_os = "linux")]
        let (startup, arguments) = AgentdStartup::from_process_environment(arguments)?;
        #[cfg(not(target_os = "linux"))]
        let mut config = AgentdConfig::from_process_environment()?;
        #[cfg(target_os = "linux")]
        let identity = startup.identity();
        #[cfg(not(target_os = "linux"))]
        let identity = config.identity();
        let codex_home = AbsolutePathBuf::from_absolute_path(&identity.home_root)?;
        codex_utils_home_dir::set_process_codex_home_override(codex_home)?;
        Ok(move |arg0_paths| async move {
            // Helper re-execs must reach arg0 dispatch before daemon-only flags.
            #[cfg(target_os = "linux")]
            let (mut config, production) = startup.receive().await?;
            if matches!(
                arguments.as_slice(),
                [flag, profile] if flag == "--app-server-profile" && profile == "original-notes-seed"
            ) {
                #[cfg(target_os = "linux")]
                {
                    anyhow::ensure!(
                        production.is_none(),
                        "Notes seed-only startup cannot install a production attachment"
                    );
                    config = config.with_original_notes_seed_only()?;
                    codex_hepta_agentd::run(config, arg0_paths).await?;
                    return Ok(());
                }
                #[cfg(not(target_os = "linux"))]
                anyhow::bail!("Original Notes thread seeding requires Linux");
            }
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
            let mut plasticity_bootstrap_descriptor: Option<PathBuf> = None;
            let mut plasticity_bootstrap_descriptor_digest: Option<Digest32> = None;
            let mut intuition_bootstrap_descriptor: Option<PathBuf> = None;
            let mut intuition_bootstrap_descriptor_digest: Option<Digest32> = None;
            let mut native_capture_descriptor: Option<PathBuf> = None;
            let mut native_capture_descriptor_digest: Option<Digest32> = None;
            let mut generation_descriptor: Option<PathBuf> = None;
            let mut generation_descriptor_digest: Option<Digest32> = None;
            let mut retrieval_bootstrap_descriptor: Option<PathBuf> = None;
            let mut retrieval_bootstrap_descriptor_digest: Option<Digest32> = None;
            let mut retrieval_learning_descriptor: Option<PathBuf> = None;
            let mut retrieval_learning_descriptor_digest: Option<Digest32> = None;
            let mut objective_profile = None;
            let mut authbus_checkpoint = None;
            let mut evidence_trust = None;
            let mut automation_effect_host = None;
            let mut evidence_recovery_frontier = None;
            let mut evidence_recovery_frontier_trust = None;
            let mut native_memory_bootstrap: Option<PathBuf> = None;
            let mut native_memory_bootstrap_digest: Option<Digest32> = None;
            while let Some(flag) = args.next() {
                let path = args
                    .next()
                    .ok_or_else(|| anyhow::anyhow!("{flag:?} requires a path"))?;
                if flag == "--authbus-trust-file" {
                    anyhow::ensure!(authbus_trust.is_none(), "duplicate --authbus-trust-file");
                    authbus_trust = Some(path);
                } else if flag == "--native-memory-bootstrap" {
                    anyhow::ensure!(
                        native_memory_bootstrap.is_none(),
                        "duplicate --native-memory-bootstrap"
                    );
                    native_memory_bootstrap = Some(path.into());
                } else if flag == "--native-memory-bootstrap-digest" {
                    anyhow::ensure!(
                        native_memory_bootstrap_digest.is_none(),
                        "duplicate --native-memory-bootstrap-digest"
                    );
                    native_memory_bootstrap_digest = Some(
                        path.into_string()
                            .map_err(|_| {
                                anyhow::anyhow!("native memory bootstrap digest must be UTF-8")
                            })?
                            .parse::<Digest32>()
                            .map_err(|error| {
                                anyhow::anyhow!("invalid native memory bootstrap digest: {error}")
                            })?,
                    );
                } else if flag == "--dev-memory-owner-file" {
                    anyhow::ensure!(
                        dev_memory_owner_file.is_none(),
                        "duplicate --dev-memory-owner-file"
                    );
                    dev_memory_owner_file = Some(path);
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
                } else if flag == "--neuron-generation-bootstrap-descriptor" {
                    anyhow::ensure!(
                        generation_descriptor.is_none(),
                        "duplicate --neuron-generation-bootstrap-descriptor"
                    );
                    generation_descriptor = Some(path.into());
                } else if flag == "--neuron-generation-bootstrap-descriptor-digest" {
                    anyhow::ensure!(
                        generation_descriptor_digest.is_none(),
                        "duplicate --neuron-generation-bootstrap-descriptor-digest"
                    );
                    let value = path.into_string().map_err(|_| {
                        anyhow::anyhow!("generation descriptor digest must be UTF-8")
                    })?;
                    generation_descriptor_digest =
                        Some(value.parse::<Digest32>().map_err(|error| {
                            anyhow::anyhow!("invalid generation descriptor digest: {error}")
                        })?);
                } else if flag == "--retrieval-bootstrap-descriptor" {
                    anyhow::ensure!(
                        retrieval_bootstrap_descriptor.is_none(),
                        "duplicate --retrieval-bootstrap-descriptor"
                    );
                    retrieval_bootstrap_descriptor = Some(path.into());
                } else if flag == "--retrieval-bootstrap-descriptor-digest" {
                    anyhow::ensure!(
                        retrieval_bootstrap_descriptor_digest.is_none(),
                        "duplicate --retrieval-bootstrap-descriptor-digest"
                    );
                    let value = path.into_string().map_err(|_| {
                        anyhow::anyhow!("retrieval descriptor digest must be UTF-8")
                    })?;
                    retrieval_bootstrap_descriptor_digest =
                        Some(value.parse::<Digest32>().map_err(|error| {
                            anyhow::anyhow!("invalid retrieval descriptor digest: {error}")
                        })?);
                } else if flag == "--retrieval-learning-descriptor" {
                    anyhow::ensure!(
                        retrieval_learning_descriptor.is_none(),
                        "duplicate --retrieval-learning-descriptor"
                    );
                    retrieval_learning_descriptor = Some(path.into());
                } else if flag == "--retrieval-learning-descriptor-digest" {
                    anyhow::ensure!(
                        retrieval_learning_descriptor_digest.is_none(),
                        "duplicate --retrieval-learning-descriptor-digest"
                    );
                    retrieval_learning_descriptor_digest = Some(
                        path.into_string()
                            .map_err(|_| {
                                anyhow::anyhow!("retrieval learning digest must be UTF-8")
                            })?
                            .parse::<Digest32>()?,
                    );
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

            match (native_memory_bootstrap, native_memory_bootstrap_digest) {
                (Some(path), Some(expected_digest)) => {
                    #[cfg(target_os = "linux")]
                    {
                        config = codex_hepta_agentd::configure_native_memory_process_v1(
                            config,
                            &path,
                            expected_digest,
                        )
                        .await?;
                    }
                    #[cfg(not(target_os = "linux"))]
                    {
                        let _ = (path, expected_digest);
                        anyhow::bail!("native memory process bootstrap requires Linux");
                    }
                }
                (None, None) => {}
                _ => anyhow::bail!(
                    "--native-memory-bootstrap and --native-memory-bootstrap-digest must be supplied together"
                ),
            }

            match (generation_descriptor, generation_descriptor_digest) {
                (Some(path), Some(expected_digest)) => {
                    config.require_neuron_generation_profile()?;
                    let (_handle, bootstrap) = load_neuron_generation_process_bootstrap_v1(
                        &path,
                        expected_digest,
                        config.identity(),
                    )?;
                    config = config
                        .with_neuron_generation_bootstrap(bootstrap.with_control_endpoint()?)?;
                }
                (None, None) => {}
                _ => anyhow::bail!(
                    "--neuron-generation-bootstrap-descriptor and its digest must be supplied together"
                ),
            }

            match (
                retrieval_bootstrap_descriptor,
                retrieval_bootstrap_descriptor_digest,
            ) {
                (Some(path), Some(expected_digest)) => {
                    let provider = LeasedMemoryRetrievalProviderV1::load_process_bootstrap(
                        &path,
                        expected_digest,
                        config.identity(),
                    )
                    .map_err(anyhow::Error::msg)?;
                    config = config.with_cognitive_retrieval_context(provider)?;
                }
                (None, None) => {}
                _ => anyhow::bail!(
                    "--retrieval-bootstrap-descriptor and its digest must be supplied together"
                ),
            }

            match (
                retrieval_learning_descriptor,
                retrieval_learning_descriptor_digest,
            ) {
                (Some(path), Some(pin)) => {
                    let sink = load_retrieval_learning_bootstrap_v1(&path, pin, config.identity())
                        .map_err(anyhow::Error::msg)?;
                    config = config.with_cognitive_retrieval_learning(sink)?;
                }
                (None, None) => {}
                _ => anyhow::bail!(
                    "--retrieval-learning-descriptor and its digest must be supplied together"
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
            #[cfg(target_os = "linux")]
            match production {
                Some(launch) => launch.run(config, arg0_paths).await?,
                None => codex_hepta_agentd::run(config, arg0_paths).await?,
            }
            #[cfg(not(target_os = "linux"))]
            codex_hepta_agentd::run(config, arg0_paths).await?;
            Ok(())
        })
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

fn parse_positive_epoch(value: OsString) -> anyhow::Result<u64> {
    let epoch = value
        .into_string()
        .map_err(|_| anyhow::anyhow!("intelligence epoch must be UTF-8"))?
        .parse::<u64>()
        .map_err(|error| anyhow::anyhow!("invalid intelligence epoch: {error}"))?;
    anyhow::ensure!(epoch != 0, "intelligence epoch must be nonzero");
    Ok(epoch)
}
