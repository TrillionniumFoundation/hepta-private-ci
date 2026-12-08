//! Exact staged Python actor. Staging is reversible and grants no execution.
//! Only the daemon's current-run + original-Decision + FinalUse fence may
//! spawn the child. A used attempt is never overwritten or silently retried.

use std::fs::File;
use std::path::PathBuf;
use std::process::Child;
use std::process::Command;
use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_contracts::VerifiedUseTokenWitnessV1;
use codex_hepta_types::Digest32;

use crate::BoundedExecutionQualificationV1;
use crate::PreparedRegisteredSoftwareActionV1;
use crate::RegisteredSoftwareActionRequestV1;
use crate::SemanticPredictionResultV1;
use crate::cell_semantic_process::read_bounded;
use crate::cell_semantic_process::read_pinned;
use crate::cell_semantic_process::write_new;
use crate::cell_semantic_wire::public_canonical_bytes;
use crate::registered_execution_basis::RegisteredExecutionBasisV1;
use crate::registered_software_result::RegisteredSoftwareActionObservationV1;
use crate::registered_software_result::TerminalReceipt;
use crate::registered_software_result::observe_terminal;
#[path = "registered_software_stage.rs"]
mod stage;
pub(crate) use stage::RegisteredProcessSourceV1;
pub(crate) use stage::stage_registered_process;
#[cfg(target_os="linux")]
#[path="registered_software_held.rs"]
mod held;
#[cfg(target_os="linux")]
pub(crate) use held::{HeldRegisteredSoftwareV1,CapturedHeldRegisteredProgramV1};

pub struct RegisteredSoftwareProcessConfigV1 {
    pub python: PathBuf,
    pub project_root: PathBuf,
    pub workload: PathBuf,
    pub attempts_root: PathBuf,
    pub maximum_elapsed: Duration,
}

pub struct RegisteredSoftwareProcessV1 {
    config: RegisteredSoftwareProcessConfigV1,
    qualification: Arc<BoundedExecutionQualificationV1>,
}

pub(crate) struct StagedRegisteredSoftwareV1 {
    request: RegisteredSoftwareActionRequestV1,
    binding: codex_hepta_contracts::FinalUseBinding,
    basis: RegisteredExecutionBasisV1,
    path: PathBuf,
    command: Command,
    maximum_elapsed: Duration,
}

pub(crate) struct PendingRegisteredSoftwareV1 {
    request: RegisteredSoftwareActionRequestV1,
    basis: RegisteredExecutionBasisV1,
    path: PathBuf,
    child: Child,
    started: Instant,
    maximum_elapsed: Duration,
}

impl RegisteredSoftwareProcessV1 {
    pub fn new(
        config: RegisteredSoftwareProcessConfigV1,
        qualification: Arc<BoundedExecutionQualificationV1>,
    ) -> SemanticPredictionResultV1<Self> {
        if [
            &config.python,
            &config.project_root,
            &config.workload,
            &config.attempts_root,
        ]
        .iter()
        .any(|path| !path.is_absolute())
            || !(Duration::from_secs(1)..=Duration::from_secs(30)).contains(&config.maximum_elapsed)
            || !std::fs::symlink_metadata(&config.attempts_root)?.is_dir()
        {
            return Err("explicit bounded registered-program host paths required".into());
        }
        read_pinned(&config.workload, qualification.pins().workload, 1024 * 1024)?;
        Ok(Self {
            config,
            qualification,
        })
    }

    pub fn qualification(&self) -> &Arc<BoundedExecutionQualificationV1> {
        &self.qualification
    }

    pub(crate) fn record_feedback_research(
        &self,
        action: &PreparedRegisteredSoftwareActionV1,
        result: &serde_json::Value,
    ) -> SemanticPredictionResultV1<()> {
        let request = public_canonical_bytes(&serde_json::to_value(action.request())?)?;
        let directory = self
            .config
            .attempts_root
            .join(Digest32::of_bytes(&request).to_string());
        write_new(
            &directory.join("feedback-research.json"),
            &serde_json::to_vec(result)?,
        )?;
        File::open(directory)?.sync_all()?;
        Ok(())
    }

    /// Persist the actual CurrentCut/ledger routing receipt in this original
    /// attempt. It cannot repeat execution or make a source eligible for fit.
    pub(crate) fn record_feedback_route(
        &self,
        action: &PreparedRegisteredSoftwareActionV1,
        receipt: &crate::RegisteredSoftwareOutcomeReceiptV1,
    ) -> SemanticPredictionResultV1<()> {
        let Some(memory) = &receipt.feedback_memory else {
            return Ok(());
        };
        let append = receipt
            .append
            .as_ref()
            .ok_or("feedback index without actual Outcome acknowledgement")?;
        let request = public_canonical_bytes(&serde_json::to_value(action.request())?)?;
        let directory = self
            .config
            .attempts_root
            .join(Digest32::of_bytes(&request).to_string());
        let route = serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.agentd.observed-program-feedback-route.v1",
            "request_sha256": Digest32::of_bytes(&request).to_string(),
            "memory_id": memory.id.memory_id.as_str(), "memory_revision": memory.id.revision,
            "memory_content_sha256": Digest32::of_bytes(memory.content.as_bytes()).to_string(),
            "relation_sha256": receipt.relation_digest.to_string(),
            "outcome_event_sha256": append.event_digest.to_string(),
            "outcome_chain_sha256": append.chain_digest.to_string(),
            "authority":"descriptive-original-source-only",
        }))?;
        write_new(&directory.join("feedback-route.json"), &route)?;
        File::open(directory)?.sync_all()?;
        Ok(())
    }

    /// Staging retains the selected-policy qualification check unchanged.
    pub(crate) fn stage(
        &self,
        action: Arc<PreparedRegisteredSoftwareActionV1>,
    ) -> SemanticPredictionResultV1<StagedRegisteredSoftwareV1> {
        if action.qualification_digest() != self.qualification.source_digest() {
            return Err("actor and canonical qualification differ".into());
        }
        let (_, semantic) = action
            .original_observation()
            .semantic_source()
            .ok_or("actor requires full original semantic source")?;
        stage_registered_process(
            &self.config,
            RegisteredProcessSourceV1 {
                request: action.request(),
                binding: action.final_use_binding(),
                semantic,
                basis: RegisteredExecutionBasisV1::SelectedPolicy {
                    qualification: self.qualification.source_digest(),
                    workload: self.qualification.pins().workload,
                },
                provenance: self.qualification.source_bytes(),
                sources: self.qualification.source_pins(),
            },
        )
    }

    /// Read an already-completed exact attempt. This never starts a process,
    /// consumes another grant, repairs evidence, or treats UNKNOWN as success.
    pub fn recover_completed(
        &self,
        request: &RegisteredSoftwareActionRequestV1,
    ) -> SemanticPredictionResultV1<RegisteredSoftwareActionObservationV1> {
        let input = public_canonical_bytes(&serde_json::to_value(request)?)?;
        let path = self
            .config
            .attempts_root
            .join(Digest32::of_bytes(&input).to_string());
        observe_terminal(
            &path,
            request,
            RegisteredExecutionBasisV1::SelectedPolicy {
                qualification: self.qualification.source_digest(),
                workload: self.qualification.pins().workload,
            },
        )
    }
}

impl StagedRegisteredSoftwareV1 {
    pub(crate) fn record_grant(
        &self,
        grant: &SignedFinalUseGrant,
    ) -> SemanticPredictionResultV1<()> {
        if grant.grant.binding != self.binding {
            return Err("issuer grant differs from the explicit registered-program effect".into());
        }
        write_new(
            &self.path.join("signed-grant.json"),
            &serde_json::to_vec(grant)?,
        )?;
        File::open(&self.path)?.sync_all()?;
        Ok(())
    }
    /// Private to the actual daemon dispatch implementation. The witness is
    /// descriptive; only the surrounding live FinalUse fence authorizes spawn.
    pub(crate) fn spawn(
        mut self,
        witness: &VerifiedUseTokenWitnessV1,
    ) -> SemanticPredictionResultV1<PendingRegisteredSoftwareV1> {
        if matches!(self.basis,RegisteredExecutionBasisV1::ResearchLearnedDecision {..}) {
            return Err("learned research requires its prestarted held-stdin source/FinalUse boundary".into());
        }
        write_new(
            &self.path.join("final-use-witness.json"),
            &serde_json::to_vec(witness)?,
        )?;
        File::open(&self.path)?.sync_all()?;
        let started = Instant::now();
        let child = match self.command.spawn() {
            Ok(child) => child,
            Err(error) => {
                write_new(
                    &self.path.join("spawn-error.json"),
                    &serde_json::to_vec(&serde_json::json!({
                        "schema":"hepta.agentd.registered-program-spawn-failure.v1", "child_started":false,
                        "error":error.to_string(), "grant_consumed":true, "retry_authorized":false,
                    }))?,
                )?;
                File::open(&self.path)?.sync_all()?;
                return Err(error.into());
            }
        };
        Ok(PendingRegisteredSoftwareV1 {
            request: self.request,
            basis: self.basis,
            path: self.path,
            child,
            started,
            maximum_elapsed: self.maximum_elapsed,
        })
    }
}

impl PendingRegisteredSoftwareV1 {
    pub(crate) fn wait(
        mut self,
    ) -> SemanticPredictionResultV1<RegisteredSoftwareActionObservationV1> {
        let mut interrupted = false;
        let status = loop {
            if let Some(status) = self.child.try_wait()? {
                break status;
            }
            if self.started.elapsed() > self.maximum_elapsed
                || std::fs::metadata(self.path.join("stdout.json"))?.len() > 256 * 1024
                || std::fs::metadata(self.path.join("stderr.log"))?.len() > 64 * 1024
            {
                interrupted = true;
                self.child.kill()?;
                break self.child.wait()?;
            }
            std::thread::sleep(Duration::from_millis(10));
        };
        let input = public_canonical_bytes(&serde_json::to_value(&self.request)?)?;
        let receipt = TerminalReceipt {
            schema: "hepta.agentd.registered-program-terminal.v1".into(),
            request_digest: Digest32::of_bytes(&input).to_string(),
            stdout_digest: Digest32::of_bytes(&read_bounded(
                &self.path.join("stdout.json"),
                512 * 1024,
            )?)
            .to_string(),
            stderr_digest: Digest32::of_bytes(&read_bounded(
                &self.path.join("stderr.log"),
                128 * 1024,
            )?)
            .to_string(),
            witness_digest: Digest32::of_bytes(&read_bounded(
                &self.path.join("final-use-witness.json"),
                64 * 1024,
            )?)
            .to_string(),
            grant_digest: Digest32::of_bytes(&read_bounded(
                &self.path.join("signed-grant.json"),
                64 * 1024,
            )?)
            .to_string(),
            exit_code: status.code(),
            elapsed_nanos: self.started.elapsed().as_nanos(),
            interrupted,
            completed_unix_ms: u64::try_from(
                std::time::SystemTime::now()
                    .duration_since(std::time::UNIX_EPOCH)?
                    .as_millis(),
            )?,
        };
        write_new(
            &self.path.join("terminal.json"),
            &serde_json::to_vec(&receipt)?,
        )?;
        File::open(&self.path)?.sync_all()?;
        observe_terminal(&self.path, &self.request, self.basis)
    }
}
