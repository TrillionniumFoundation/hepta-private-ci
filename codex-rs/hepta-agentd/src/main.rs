use std::io::Write;
use std::path::Path;
use std::path::PathBuf;

#[cfg(not(target_os = "linux"))]
use codex_hepta_agentd::AgentdConfig;
use codex_hepta_agentd::AgentdIntelligenceProductRunnerV1;
use codex_hepta_agentd::IntelligenceAuthorityRollbackGuardV1;
use codex_hepta_agentd::IntelligenceAuthorityVerifierV1;
use codex_hepta_agentd::LeasedMemoryRetrievalProviderV1;
use codex_hepta_agentd::load_intuition_policy_process_bootstrap_v1;
use codex_hepta_agentd::load_plasticity_process_bootstrap_v1;
use codex_hepta_agentd::load_retrieval_learning_bootstrap_v1;
use codex_hepta_agentd::load_selected_shared_terminal_process_v2;
use codex_hepta_agentd::load_shared_terminal_process_bootstrap_v1;
use codex_hepta_types::Digest32;
use codex_utils_absolute_path::AbsolutePathBuf;
#[cfg(target_os = "linux")]
use production_entry::ProductionStartup;
use std::ffi::OsString;
use std::sync::Arc;

#[cfg(target_os = "linux")]
mod production_entry;

const USAGE: &str = "\
Usage: codex-hepta-agentd [OPTIONS]

Options:
  -h, --help                                     Show this help without opening daemon owners
  --authbus-trust-file PATH                       AuthBus trust configuration
  --authbus-checkpoint-file PATH                  External AuthBus replay checkpoint
  --objective-profile-file PATH                  Objective admission profile
  --objective-input-max-records N                Objective input record capacity
  --objective-input-max-bytes N                  Objective input byte capacity
  --dev-memory-owner-file PATH                   Development memory owner configuration
  --automation-effect-host-file PATH             Automation effect host configuration
  --evidence-trust-file PATH                      Kernel evidence trust configuration
  --evidence-recovery-frontier-file PATH          Retained evidence recovery frontier
  --evidence-recovery-frontier-trust-file PATH    Trust for the evidence recovery frontier
  --intelligence-authority-file PATH              Current intelligence authority records
  --intelligence-authority-signer ID              Expected intelligence authority signer
  --intelligence-authority-verifying-key HEX      Intelligence authority verification key
  --intelligence-authority-key-epoch N            Intelligence signer key epoch
  --intelligence-authority-rollback-file PATH      Retained intelligence rollback checkpoint
  --intelligence-authority-initial-epoch N         Independently retained rollback epoch
  --intelligence-authority-initial-manifest-digest HEX
                                                  Independently retained rollback manifest
  --production-writer-bootstrap-file PATH        Published production cognitive writer bootstrap
  --production-writer-authority-signer ID         Expected production writer authority signer
  --production-writer-authority-verifying-key HEX Production writer authority verification key
  --shared-terminal-bootstrap-descriptor PATH    Existing shared terminal owner descriptor
  --shared-terminal-bootstrap-descriptor-digest HEX
                                                  Expected shared terminal descriptor digest
  --plasticity-bootstrap-descriptor PATH          Existing plasticity owner descriptor
  --plasticity-bootstrap-descriptor-digest HEX    Expected plasticity descriptor digest
  --intuition-policy-bootstrap-descriptor PATH    Existing intuition policy owner descriptor
  --intuition-policy-bootstrap-descriptor-digest HEX
                                                  Expected intuition policy descriptor digest
  --retrieval-bootstrap-descriptor PATH           Existing retrieval owner descriptor
  --retrieval-bootstrap-descriptor-digest HEX     Expected retrieval descriptor digest
  --retrieval-learning-descriptor PATH            Existing retrieval learning descriptor
  --retrieval-learning-descriptor-digest HEX      Expected retrieval learning digest

Objective Memory command:
  objective-memory REQUEST.json

Offline maintenance:
  --prepare-evidence-recovery-image initialize|migrate --fleet-root PATH --agent-id ID --generation N

Ordinary daemon environment:
  HEPTA_FLEET_ROOT, HEPTA_AGENT_ID, HEPTA_AGENT_GENERATION,
  HEPTA_AGENT_HOME, HEPTA_AGENT_RUN_ROOT, CODEX_HOME.
  The current directory must match the registered agent workspace.

AuthBus trust/checkpoint, evidence frontier/trust, and each descriptor/digest
must be supplied together. The seven intelligence authority options form one group.
Evidence frontier and signer trust are required before owner recovery.
Explicit production profiles retain their profile-specific admission options.
";

fn main() -> anyhow::Result<()> {
    codex_arg0::dispatch_helper_mode();
    if std::env::args_os()
        .nth(1)
        .is_some_and(|arg| arg == "objective-memory")
    {
        return codex_arg0::arg0_dispatch_or_else(|_| async {
            let mut args = std::env::args_os().skip(2);
            let path = args.next().ok_or_else(|| {
                anyhow::anyhow!("usage: codex-hepta-agentd objective-memory REQUEST.json")
            })?;
            anyhow::ensure!(
                args.next().is_none(),
                "objective-memory accepts one request file"
            );
            let output =
                codex_hepta_agentd::run_objective_memory_command_v1(&PathBuf::from(path)).await?;
            std::io::stdout().lock().write_all(&output)?;
            Ok(())
        });
    }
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
    let arguments = std::env::args_os().skip(1).collect::<Vec<_>>();
    if arguments
        .first()
        .is_some_and(|arg| arg == "--prepare-evidence-recovery-image")
    {
        return prepare_evidence_image(&arguments);
    }
    codex_arg0::arg0_dispatch_or_else_with_preflight(move || {
        #[cfg(target_os = "linux")]
        let (startup, arguments) = ProductionStartup::from_process_environment(arguments)?;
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
            let mut args = arguments.into_iter();
            let mut production_writer_bootstrap_file = None;
            let mut production_writer_authority_signer = None;
            let mut production_writer_authority_verifying_key = None;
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
            let mut shared_terminal_descriptor: Option<PathBuf> = None;
            let mut shared_terminal_descriptor_digest: Option<Digest32> = None;
            let mut selected_startup_descriptor: Option<PathBuf> = None;
            let mut selected_startup_descriptor_digest: Option<Digest32> = None;
            let mut intuition_bootstrap_descriptor: Option<PathBuf> = None;
            let mut intuition_bootstrap_descriptor_digest: Option<Digest32> = None;
            let mut retrieval_bootstrap_descriptor: Option<PathBuf> = None;
            let mut retrieval_bootstrap_descriptor_digest: Option<Digest32> = None;
            let mut retrieval_learning_descriptor: Option<PathBuf> = None;
            let mut retrieval_learning_descriptor_digest: Option<Digest32> = None;
            let mut objective_profile = None;
            let mut objective_input_max_records = None;
            let mut objective_input_max_bytes = None;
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
                } else if flag == "--production-writer-bootstrap-file" {
                    anyhow::ensure!(
                        production_writer_bootstrap_file.is_none(),
                        "duplicate --production-writer-bootstrap-file"
                    );
                    production_writer_bootstrap_file = Some(PathBuf::from(path));
                } else if flag == "--production-writer-authority-signer" {
                    anyhow::ensure!(
                        production_writer_authority_signer.is_none(),
                        "duplicate --production-writer-authority-signer"
                    );
                    production_writer_authority_signer =
                        Some(path.into_string().map_err(|_| {
                            anyhow::anyhow!("production writer signer must be UTF-8")
                        })?);
                } else if flag == "--production-writer-authority-verifying-key" {
                    anyhow::ensure!(
                        production_writer_authority_verifying_key.is_none(),
                        "duplicate --production-writer-authority-verifying-key"
                    );
                    production_writer_authority_verifying_key =
                        Some(parse_verifying_key_hex(path, "production writer")?);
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
                    let value = path.into_string().map_err(|_| {
                        anyhow::anyhow!("plasticity descriptor digest must be UTF-8")
                    })?;
                    plasticity_bootstrap_descriptor_digest =
                        Some(value.parse::<Digest32>().map_err(|error| {
                            anyhow::anyhow!("invalid plasticity descriptor digest: {error}")
                        })?);
                } else if flag == "--shared-terminal-bootstrap-descriptor" {
                    anyhow::ensure!(
                        shared_terminal_descriptor.is_none(),
                        "duplicate --shared-terminal-bootstrap-descriptor"
                    );
                    shared_terminal_descriptor = Some(path.into());
                } else if flag == "--shared-terminal-bootstrap-descriptor-digest" {
                    anyhow::ensure!(
                        shared_terminal_descriptor_digest.is_none(),
                        "duplicate --shared-terminal-bootstrap-descriptor-digest"
                    );
                    let value = path.into_string().map_err(|_| {
                        anyhow::anyhow!("shared terminal descriptor digest must be UTF-8")
                    })?;
                    shared_terminal_descriptor_digest =
                        Some(value.parse::<Digest32>().map_err(|error| {
                            anyhow::anyhow!("invalid shared terminal descriptor digest: {error}")
                        })?);
                } else if flag == "--selected-shared-terminal-descriptor-v2" {
                    anyhow::ensure!(
                        selected_startup_descriptor.is_none(),
                        "duplicate --selected-shared-terminal-descriptor-v2"
                    );
                    selected_startup_descriptor = Some(path.into());
                } else if flag == "--selected-shared-terminal-descriptor-v2-digest" {
                    anyhow::ensure!(
                        selected_startup_descriptor_digest.is_none(),
                        "duplicate --selected-shared-terminal-descriptor-v2-digest"
                    );
                    let value = path.into_string().map_err(|_| {
                        anyhow::anyhow!("selected startup descriptor digest must be UTF-8")
                    })?;
                    selected_startup_descriptor_digest = Some(value.parse::<Digest32>()?);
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
                    intelligence_authority_verifying_key =
                        Some(parse_verifying_key_hex(path, "intelligence")?);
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
                } else if flag == "--objective-input-max-records" {
                    anyhow::ensure!(
                        objective_input_max_records.is_none(),
                        "duplicate --objective-input-max-records"
                    );
                    objective_input_max_records = Some(
                        path.into_string()
                            .map_err(|_| {
                                anyhow::anyhow!("objective input record capacity must be UTF-8")
                            })?
                            .parse::<usize>()?,
                    );
                } else if flag == "--objective-input-max-bytes" {
                    anyhow::ensure!(
                        objective_input_max_bytes.is_none(),
                        "duplicate --objective-input-max-bytes"
                    );
                    objective_input_max_bytes = Some(
                        path.into_string()
                            .map_err(|_| {
                                anyhow::anyhow!("objective input byte capacity must be UTF-8")
                            })?
                            .parse::<usize>()?,
                    );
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
            anyhow::ensure!(
                selected_startup_descriptor.is_some()
                    == selected_startup_descriptor_digest.is_some(),
                "selected shared terminal V2 descriptor and digest must be supplied together"
            );
            anyhow::ensure!(
                selected_startup_descriptor.is_none()
                    || (shared_terminal_descriptor.is_none()
                        && shared_terminal_descriptor_digest.is_none()
                        && plasticity_bootstrap_descriptor.is_none()
                        && plasticity_bootstrap_descriptor_digest.is_none()
                        && intuition_bootstrap_descriptor.is_none()
                        && intuition_bootstrap_descriptor_digest.is_none()),
                "selected shared terminal V2 and legacy shared/plasticity/intuition descriptors are mutually exclusive"
            );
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
            let (mut config, production_launch) = startup.receive().await?;

            match (
                production_writer_bootstrap_file,
                production_writer_authority_signer,
                production_writer_authority_verifying_key,
            ) {
                (None, None, None) => {}
                (Some(path), Some(signer_id), Some(verifying_key)) => {
                    let host = codex_hepta_agentd::load_production_writer_bootstrap_v1(
                        &config,
                        path,
                        codex_hepta_agentd::ProductionWriterBootstrapVerifierV1 {
                            signer_id,
                            verifying_key,
                        },
                    )
                    .await?;
                    config = config.with_production_writer_host(Arc::new(host))?;
                }
                _ => anyhow::bail!(
                    "--production-writer-bootstrap-file, --production-writer-authority-signer and --production-writer-authority-verifying-key must be supplied together"
                ),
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
            match (objective_input_max_records, objective_input_max_bytes) {
                (None, None) => {}
                (Some(maximum_records), Some(maximum_objective_bytes)) => {
                    config = config.with_bounded_objective_input_owner(
                        codex_hepta_agentd::ObjectiveInputCapacityV1 {
                            maximum_records,
                            maximum_objective_bytes,
                        },
                    )?;
                }
                _ => anyhow::bail!(
                    "--objective-input-max-records and --objective-input-max-bytes must be supplied together"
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

            anyhow::ensure!(
                shared_terminal_descriptor.is_some() == shared_terminal_descriptor_digest.is_some(),
                "--shared-terminal-bootstrap-descriptor and its digest must be supplied together"
            );
            anyhow::ensure!(
                shared_terminal_descriptor.is_none()
                    || (plasticity_bootstrap_descriptor.is_none()
                        && plasticity_bootstrap_descriptor_digest.is_none()),
                "shared terminal process and legacy plasticity descriptors are mutually exclusive"
            );
            if let (Some(path), Some(expected_digest)) = (
                shared_terminal_descriptor,
                shared_terminal_descriptor_digest,
            ) {
                let (bootstrap, _activation) = load_shared_terminal_process_bootstrap_v1(
                    &path,
                    expected_digest,
                    config.identity(),
                )?;
                config = config.with_shared_terminal_process_bootstrap(bootstrap)?;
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

            if let (Some(path), Some(expected_digest)) = (
                selected_startup_descriptor,
                selected_startup_descriptor_digest,
            ) {
                let (selected, _activation) =
                    load_selected_shared_terminal_process_v2(&path, expected_digest, config)?;
                config = selected;
            }
            #[cfg(target_os = "linux")]
            match production_launch {
                Some(launch) => launch.run(config, arg0_paths).await?,
                None => codex_hepta_agentd::run(config, arg0_paths).await?,
            }
            #[cfg(not(target_os = "linux"))]
            codex_hepta_agentd::run(config, arg0_paths).await?;
            Ok(())
        })
    })
}

fn parse_verifying_key_hex(value: OsString, label: &str) -> anyhow::Result<[u8; 32]> {
    let value = value
        .into_string()
        .map_err(|_| anyhow::anyhow!("{label} verifying key must be UTF-8 hex"))?;
    anyhow::ensure!(
        value.len() == 64 && value.bytes().all(|byte| byte.is_ascii_hexdigit()),
        "{label} verifying key must contain exactly 64 hex characters"
    );
    let mut output = [0_u8; 32];
    for (index, slot) in output.iter_mut().enumerate() {
        let offset = index * 2;
        *slot = u8::from_str_radix(&value[offset..offset + 2], 16)
            .map_err(|_| anyhow::anyhow!("invalid {label} verifying key hex"))?;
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
