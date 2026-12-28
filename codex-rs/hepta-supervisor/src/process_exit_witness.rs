//! Exact observed exits. This record never proves that a failed launch created no child.

use std::fs::File;
use std::fs::Metadata;
use std::fs::OpenOptions;
use std::io::ErrorKind;
use std::io::Read;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AGENT_STATE_SCHEMA_VERSION;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentLifecycleState;
use codex_hepta_fleet::ReleaseId;
use serde::Deserialize;
use serde::Serialize;
use sha2::Digest;
use sha2::Sha256;

use crate::ProcessExit;
use crate::ProcessIdentity;
use crate::SupervisorError;
use crate::lease::PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::ProcessLease;
use crate::lease::read_lease;
use crate::lease::remove_lease;

const FILE_NAME: &str = "supervisor-observed-exit.json";
const MAX_BYTES: u64 = 16_384;
static SEQUENCE: AtomicU64 = AtomicU64::new(/*v*/ 1);

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
enum Phase {
    Observed,
    Completed,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct ExitWitness {
    schema_version: u32,
    pub lease: ProcessLease,
    pub runtime_generation: u64,
    pub expected: AgentLifecycleState,
    pub settled: AgentLifecycleState,
    pub already_fenced: bool,
    exit_success: bool,
    exit_code: Option<i32>,
    phase: Phase,
    operation_sha256: String,
    record_sha256: String,
}

impl ExitWitness {
    pub(crate) fn observed(
        lease: ProcessLease,
        runtime_generation: u64,
        expected: AgentLifecycleState,
        target: Option<AgentLifecycle>,
        already_fenced: bool,
        exit: ProcessExit,
    ) -> Result<Self, SupervisorError> {
        let mut settled = expected.clone();
        if let Some(target) = target {
            settled.generation = settled
                .generation
                .checked_add(1)
                .ok_or_else(|| corrupt("observed-exit lifecycle generation overflow"))?;
            settled.lifecycle = target;
        }
        let mut record = Self {
            schema_version: 1,
            lease,
            runtime_generation,
            expected,
            settled,
            already_fenced,
            exit_success: exit.success,
            exit_code: exit.code,
            phase: Phase::Observed,
            operation_sha256: String::new(),
            record_sha256: String::new(),
        };
        record.operation_sha256 = record.operation_digest()?;
        record.record_sha256 = record.record_digest()?;
        record.validate()?;
        Ok(record)
    }

    pub(crate) fn bridge(&self) -> crate::process_exit_bridge::ObservedExitBridge {
        crate::process_exit_bridge::ObservedExitBridge {
            runtime_generation: self.runtime_generation,
            expected: self.expected.clone(),
            settled: self.settled.clone(),
            already_fenced: self.already_fenced,
            operation_sha256: self.operation_sha256.clone(),
        }
    }

    pub(crate) fn from_bridge(
        lease: ProcessLease,
        exit: ProcessExit,
        bridge: &crate::process_exit_bridge::ObservedExitBridge,
    ) -> Result<Self, SupervisorError> {
        let target = (bridge.expected != bridge.settled).then_some(bridge.settled.lifecycle);
        let record = Self::observed(
            lease,
            bridge.runtime_generation,
            bridge.expected.clone(),
            target,
            bridge.already_fenced,
            exit,
        )?;
        if record.bridge() != *bridge {
            return Err(corrupt(
                "portable observed-exit bridge differs from its exact operation",
            ));
        }
        Ok(record)
    }

    pub(crate) fn completed(&self) -> bool {
        self.phase == Phase::Completed
    }

    pub(crate) fn phase_label(&self) -> &'static str {
        match self.phase {
            Phase::Observed => "observed",
            Phase::Completed => "completed",
        }
    }

    pub(crate) fn record_sha256(&self) -> &str {
        &self.record_sha256
    }

    pub(crate) fn fenced(&self) -> bool {
        self.already_fenced || self.expected.generation != self.runtime_generation
    }

    pub(crate) fn exit(&self) -> ProcessExit {
        ProcessExit {
            success: self.exit_success,
            code: self.exit_code,
        }
    }

    fn operation_digest(&self) -> Result<String, SupervisorError> {
        digest(&(
            "hepta.supervisor.observed-exit.operation.v1",
            self.schema_version,
            &self.lease,
            self.runtime_generation,
            &self.expected,
            &self.settled,
            self.already_fenced,
            self.exit_success,
            self.exit_code,
        ))
    }

    fn record_digest(&self) -> Result<String, SupervisorError> {
        digest(&(
            "hepta.supervisor.observed-exit.record.v1",
            &self.operation_sha256,
            self.phase,
        ))
    }

    fn validate(&self) -> Result<(), SupervisorError> {
        if self.schema_version != 1
            || self.lease.schema_version != PROCESS_LEASE_SCHEMA_VERSION
            || self.lease.spawn_generation == 0
            || self.runtime_generation < self.lease.spawn_generation
            || self.expected.schema_version != AGENT_STATE_SCHEMA_VERSION
            || self.settled.schema_version != AGENT_STATE_SCHEMA_VERSION
            || self.expected.agent_id != self.lease.agent_id
            || self.settled.agent_id != self.lease.agent_id
            || self.operation_sha256 != self.operation_digest()?
            || self.record_sha256 != self.record_digest()?
        {
            return Err(corrupt("observed-exit identity or digest differs"));
        }
        ProcessIdentity::new(
            self.lease.identity.system_id(),
            self.lease.identity.incarnation(),
        )?;
        ReleaseId::parse(self.lease.release_id.as_str().to_owned())?;
        if self.expected == self.settled {
            if !self.fenced() && self.expected.lifecycle != AgentLifecycle::Stopped {
                return Err(corrupt("observed exit omits its lifecycle transition"));
            }
        } else if self.fenced()
            || self.expected.generation.checked_add(1) != Some(self.settled.generation)
            || !matches!(
                (self.expected.lifecycle, self.settled.lifecycle),
                (
                    AgentLifecycle::Starting,
                    AgentLifecycle::Failed | AgentLifecycle::Stopped
                ) | (AgentLifecycle::Running, AgentLifecycle::Failed)
                    | (
                        AgentLifecycle::Draining | AgentLifecycle::Failed,
                        AgentLifecycle::Stopped
                    )
            )
        {
            return Err(corrupt(
                "observed-exit successor is not the exact planned transition",
            ));
        }
        Ok(())
    }
}

/// Both original descriptors remain held until settlement or acknowledgement ends.
pub(crate) struct AcknowledgedExit {
    pub record: ExitWitness,
    root: PathBuf,
    file: File,
    file_metadata: Metadata,
    parent: File,
}

fn corrupt(message: &str) -> SupervisorError {
    SupervisorError::CorruptLease(message.to_owned())
}

fn digest(value: &impl Serialize) -> Result<String, SupervisorError> {
    let bytes = serde_json::to_vec(value).map_err(|error| corrupt(&error.to_string()))?;
    Ok(format!("{:x}", Sha256::digest(bytes)))
}

fn open_parent(root: &Path) -> Result<File, SupervisorError> {
    let parent = OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_DIRECTORY | libc::O_NOFOLLOW | libc::O_CLOEXEC)
        .open(root)?;
    check_parent(root, &parent)?;
    Ok(parent)
}

fn check_parent(root: &Path, parent: &File) -> Result<(), SupervisorError> {
    let held = parent.metadata()?;
    let named = std::fs::symlink_metadata(root)?;
    // SAFETY: geteuid has no arguments and does not retain any pointers.
    let uid = unsafe { libc::geteuid() };
    if !held.is_dir()
        || !named.is_dir()
        || named.file_type().is_symlink()
        || held.uid() != uid
        || held.mode() & 0o022 != 0
        || held.dev() != named.dev()
        || held.ino() != named.ino()
    {
        return Err(corrupt(
            "observed-exit parent identity or ownership changed",
        ));
    }
    Ok(())
}

fn check_file(path: &Path, file: &File, before: &Metadata) -> Result<(), SupervisorError> {
    let after = file.metadata()?;
    let named = std::fs::symlink_metadata(path)?;
    if !after.is_file()
        || !named.is_file()
        || named.file_type().is_symlink()
        || after.dev() != before.dev()
        || after.ino() != before.ino()
        || after.dev() != named.dev()
        || after.ino() != named.ino()
        || after.len() != before.len()
        || after.nlink() != before.nlink()
        || (after.mtime(), after.mtime_nsec()) != (before.mtime(), before.mtime_nsec())
        || (after.ctime(), after.ctime_nsec()) != (before.ctime(), before.ctime_nsec())
    {
        return Err(corrupt("observed-exit retained file changed"));
    }
    Ok(())
}

fn read_bounded(path: &Path) -> Result<(File, Metadata, Vec<u8>), SupervisorError> {
    let mut file = OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK | libc::O_CLOEXEC)
        .open(path)?;
    let metadata = file.metadata()?;
    // SAFETY: geteuid has no arguments and does not retain any pointers.
    let uid = unsafe { libc::geteuid() };
    if !metadata.is_file()
        || metadata.len() > MAX_BYTES
        || metadata.uid() != uid
        || metadata.mode() & 0o022 != 0
    {
        return Err(corrupt(
            "observed-exit input is not an owned bounded regular file",
        ));
    }
    let mut bytes = Vec::new();
    file.by_ref().take(MAX_BYTES + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 != metadata.len() {
        return Err(corrupt("observed-exit input length changed"));
    }
    check_file(path, &file, &metadata)?;
    Ok((file, metadata, bytes))
}

fn open_record(root: &Path) -> Result<Option<AcknowledgedExit>, SupervisorError> {
    let parent = open_parent(root)?;
    let path = root.join(FILE_NAME);
    let (file, file_metadata, bytes) = match read_bounded(&path) {
        Ok(value) => value,
        Err(SupervisorError::Io(error)) if error.kind() == ErrorKind::NotFound => {
            check_parent(root, &parent)?;
            return Ok(None);
        }
        Err(error) => return Err(error),
    };
    if file_metadata.nlink() != 1 {
        return Err(corrupt("observed-exit record has additional links"));
    }
    let record: ExitWitness =
        serde_json::from_slice(&bytes).map_err(|error| corrupt(&error.to_string()))?;
    record.validate()?;
    check_parent(root, &parent)?;
    Ok(Some(AcknowledgedExit {
        record,
        root: root.to_owned(),
        file,
        file_metadata,
        parent,
    }))
}

pub(crate) fn read(root: &Path) -> Result<Option<ExitWitness>, SupervisorError> {
    Ok(open_record(root)?.map(|opened| opened.record))
}

impl AcknowledgedExit {
    fn guard(&self) -> Result<(), SupervisorError> {
        check_parent(&self.root, &self.parent)?;
        check_file(&self.root.join(FILE_NAME), &self.file, &self.file_metadata)
    }

    fn sync_parent(&self, component: &str) -> Result<(), SupervisorError> {
        self.guard()?;
        crate::durability::check(component, "directory_sync")?;
        self.parent.sync_all()?;
        self.guard()
    }

    fn acknowledge(self) -> Result<Self, SupervisorError> {
        self.guard()?;
        crate::durability::sync_all(&self.file, "observed_exit")?;
        self.sync_parent("observed_exit")?;
        Ok(self)
    }
}

pub(crate) fn acknowledge(
    root: &Path,
    expected: &ExitWitness,
) -> Result<AcknowledgedExit, SupervisorError> {
    let opened = open_record(root)?.ok_or_else(|| corrupt("observed-exit record disappeared"))?;
    if opened.record != *expected {
        return Err(corrupt(
            "observed-exit record changed before acknowledgement",
        ));
    }
    // Matching bytes are not an acknowledgement of an earlier rename.
    opened.acknowledge()
}

fn publish(
    root: &Path,
    previous: Option<&ExitWitness>,
    record: &ExitWitness,
) -> Result<AcknowledgedExit, SupervisorError> {
    record.validate()?;
    let parent = open_parent(root)?;
    if read(root)?.as_ref() != previous {
        return Err(corrupt("observed-exit predecessor changed"));
    }
    let mut bytes = serde_json::to_vec(record).map_err(|error| corrupt(&error.to_string()))?;
    bytes.push(b'\n');
    if bytes.len() as u64 > MAX_BYTES {
        return Err(corrupt("observed-exit record exceeds its bound"));
    }
    let temp = root.join(format!(
        ".supervisor-observed-exit-{}-{}.tmp",
        std::process::id(),
        SEQUENCE.fetch_add(1, Ordering::Relaxed)
    ));
    check_parent(root, &parent)?;
    crate::durable_publish::write_atomic(&temp, &root.join(FILE_NAME), &bytes, "observed_exit")?;
    check_parent(root, &parent)?;
    acknowledge(root, record)
}

pub(crate) fn observe(
    root: &Path,
    observation: &ExitWitness,
) -> Result<AcknowledgedExit, SupervisorError> {
    observation.validate()?;
    if observation.completed() {
        return Err(corrupt(
            "a completed exit cannot be submitted as a fresh observation",
        ));
    }
    let previous = read(root)?;
    if let Some(current) = previous.as_ref() {
        if current.operation_sha256 == observation.operation_sha256 {
            // In particular, never rewrite Completed back to Observed.
            return acknowledge(root, current);
        }
        if !current.completed()
            || current.lease == observation.lease
            || current.lease.agent_id != observation.lease.agent_id
        {
            return Err(corrupt("another exact observed exit still owns settlement"));
        }
    }
    if read_lease(root)?.as_ref() != Some(&observation.lease) {
        return Err(corrupt(
            "a fresh exit observation requires its exact published lease",
        ));
    }
    publish(root, previous.as_ref(), observation)
}

pub(crate) fn remove_observed_lease(proof: &AcknowledgedExit) -> Result<(), SupervisorError> {
    proof.guard()?;
    match read_lease(&proof.root)? {
        Some(actual) if actual == proof.record.lease && !proof.record.completed() => {
            remove_lease(&proof.root, &proof.record.lease)?;
        }
        None => {}
        Some(_) => {
            return Err(corrupt(
                "observed exit cannot remove a changed or republished lease",
            ));
        }
    }
    // Absence is accepted only through this exact durably acknowledged observation.
    proof.sync_parent("observed_exit_lease")
}

pub(crate) fn acknowledge_lifecycle(proof: &AcknowledgedExit) -> Result<(), SupervisorError> {
    proof.guard()?;
    let path = proof.root.join(format!(
        "lifecycle-{:020}.json",
        proof.record.settled.generation
    ));
    let (file, metadata, bytes) = read_bounded(&path)?;
    let state: AgentLifecycleState =
        serde_json::from_slice(&bytes).map_err(|error| corrupt(&error.to_string()))?;
    if state != proof.record.settled {
        return Err(corrupt("observed-exit lifecycle successor differs"));
    }
    crate::durability::sync_all(&file, "observed_exit_lifecycle")?;
    proof.sync_parent("observed_exit_lifecycle")?;
    check_file(&path, &file, &metadata)
}

pub(crate) fn complete(proof: &AcknowledgedExit) -> Result<AcknowledgedExit, SupervisorError> {
    proof.guard()?;
    if read_lease(&proof.root)?.is_some() {
        return Err(corrupt(
            "observed-exit completion still has a process lease",
        ));
    }
    acknowledge_lifecycle(proof)?;
    if proof.record.completed() {
        return acknowledge(&proof.root, &proof.record);
    }
    let mut completed = proof.record.clone();
    completed.phase = Phase::Completed;
    completed.record_sha256 = completed.record_digest()?;
    publish(&proof.root, Some(&proof.record), &completed)
}

pub(crate) fn check_startable(root: &Path, agent_id: &AgentId) -> Result<(), SupervisorError> {
    if let Some(record) = read(root)?
        && (!record.completed() || &record.lease.agent_id != agent_id)
    {
        return Err(corrupt("observed-exit settlement is unresolved"));
    }
    Ok(())
}

pub(crate) fn acknowledge_startable(
    root: &Path,
    agent_id: &AgentId,
) -> Result<(), SupervisorError> {
    check_startable(root, agent_id)?;
    if let Some(record) = read(root)? {
        if !record.completed() || &record.lease.agent_id != agent_id {
            return Err(corrupt("observed-exit settlement changed before launch"));
        }
        acknowledge(root, &record)?;
    }
    Ok(())
}
