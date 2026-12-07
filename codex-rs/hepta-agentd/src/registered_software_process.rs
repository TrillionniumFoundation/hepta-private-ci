//! Exact staged Python actor. Staging is reversible and grants no execution.
//! Only the daemon's current-run + original-Decision + FinalUse fence may
//! spawn the child. A used attempt is never overwritten or silently retried.

use std::fs::File;
use std::path::PathBuf;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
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
use crate::cell_semantic_process::private_new;
use crate::cell_semantic_process::read_bounded;
use crate::cell_semantic_process::read_pinned;
use crate::cell_semantic_process::write_new;
use crate::cell_semantic_wire::public_canonical_bytes;
use crate::registered_software_result::RegisteredSoftwareActionObservationV1;
use crate::registered_software_result::TerminalReceipt;
use crate::registered_software_result::observe_terminal;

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
    pub(crate) action: Arc<PreparedRegisteredSoftwareActionV1>,
    path: PathBuf,
    command: Command,
    maximum_elapsed: Duration,
}

pub(crate) struct PendingRegisteredSoftwareV1 {
    action: Arc<PreparedRegisteredSoftwareActionV1>,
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

    /// No child is started by this operation. All mutable checkout bytes are
    /// copied only after their exact frozen pins have been verified.
    pub(crate) fn stage(
        &self,
        action: Arc<PreparedRegisteredSoftwareActionV1>,
    ) -> SemanticPredictionResultV1<StagedRegisteredSoftwareV1> {
        if action.qualification_digest() != self.qualification.source_digest() {
            return Err("actor and canonical qualification differ".into());
        }
        let workload = read_pinned(
            &self.config.workload,
            self.qualification.pins().workload,
            1024 * 1024,
        )?;
        let mut sources = Vec::new();
        for (relative, digest) in self.qualification.source_pins() {
            sources.push((
                relative.clone(),
                read_pinned(
                    &self.config.project_root.join(relative),
                    *digest,
                    512 * 1024,
                )?,
            ));
        }
        let mut input = public_canonical_bytes(&serde_json::to_value(action.request())?)?;
        let path = self
            .config
            .attempts_root
            .join(Digest32::of_bytes(&input).to_string());
        std::fs::create_dir(&path)?;
        {
            use std::os::unix::fs::PermissionsExt;
            std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o700))?;
        }
        File::open(&self.config.attempts_root)?.sync_all()?;
        input.push(b'\n');
        write_new(&path.join("request.json"), &input)?;
        write_new(&path.join("workload.json"), &workload)?;
        write_new(
            &path.join("qualification.bin"),
            self.qualification.source_bytes(),
        )?;
        write_new(
            &path.join("binding.json"),
            &serde_json::to_vec(action.final_use_binding())?,
        )?;
        if let Some((_, source)) = action.original_observation().semantic_source() {
            write_new(&path.join("predecision-source.bin"), source)?;
        } else {
            return Err("actor requires full original semantic source".into());
        }
        let package = path.join("package");
        std::fs::create_dir(&package)?;
        for (relative, bytes) in sources {
            let target = package.join(relative);
            std::fs::create_dir_all(target.parent().ok_or("source parent missing")?)?;
            write_new(&target, &bytes)?;
        }
        if !package.join("experiments/__init__.py").exists() {
            write_new(
                &package.join("experiments/__init__.py"),
                b"\"\"\"Isolated registered actor namespace.\"\"\"\n",
            )?;
        }
        for relative in self.qualification.source_pins().keys() {
            let mut directory = package
                .join(relative)
                .parent()
                .ok_or("source parent missing")?
                .to_path_buf();
            while directory.starts_with(&package) {
                File::open(&directory)?.sync_all()?;
                if !directory.pop() {
                    break;
                }
            }
        }
        let stdout = private_new(&path.join("stdout.json"))?;
        let stderr = private_new(&path.join("stderr.log"))?;
        let mut command = Command::new(&self.config.python);
        command
            .args([
                "-B",
                "-m",
                "experiments.verification_cell_verify1.software_action",
                "execute",
                "--workload",
            ])
            .arg(path.join("workload.json"))
            .arg("--workload-sha")
            .arg(self.qualification.pins().workload.to_string())
            .arg("--directory")
            .arg(path.join("actor-result"))
            .current_dir(&package)
            .env_remove("PYTHONPATH")
            .stdin(Stdio::from(File::open(path.join("request.json"))?))
            .stdout(Stdio::from(stdout))
            .stderr(Stdio::from(stderr));
        File::open(&path)?.sync_all()?;
        Ok(StagedRegisteredSoftwareV1 {
            action,
            path,
            command,
            maximum_elapsed: self.config.maximum_elapsed,
        })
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
            self.qualification.source_digest(),
            self.qualification.pins().workload,
        )
    }
}

impl StagedRegisteredSoftwareV1 {
    pub(crate) fn record_grant(
        &self,
        grant: &SignedFinalUseGrant,
    ) -> SemanticPredictionResultV1<()> {
        if &grant.grant.binding != self.action.final_use_binding() {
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
            action: self.action,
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
        let input = public_canonical_bytes(&serde_json::to_value(self.action.request())?)?;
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
        let workload_digest = Digest32::of_bytes(&read_bounded(
            &self.path.join("workload.json"),
            1024 * 1024,
        )?);
        observe_terminal(
            &self.path,
            self.action.request(),
            self.action.qualification_digest(),
            workload_digest,
        )
    }
}
