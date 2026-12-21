//! A durable fence around the main-child creation call.
//!
//! A generic driver error does not prove absence. Only an explicitly reported
//! pre-creation refusal can settle as no child; a successful ownership handoff
//! instead requires the exact durable process lease. Digests detect corruption,
//! and do not authenticate a writer outside the cooperative private owner.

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

use crate::ProcessIdentity;
use crate::SupervisorError;
use crate::lease::PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::ProcessLease;
use crate::lease::read_lease;

const FILE_NAME: &str = "supervisor-launch-attempt.json";
const MAX_BYTES: u64 = 16_384;
static SEQUENCE: AtomicU64 = AtomicU64::new(1);

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
enum Phase {
    Invoking,
    BeforeCreation,
    SettledBeforeCreation,
    NoChildCreated,
    SettledNoChildCreated,
    HandedOff,
    RetiredAfterObservedExit,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct LaunchWitness {
    schema_version: u32,
    pub agent_id: AgentId,
    pub release_id: ReleaseId,
    pub starting: AgentLifecycleState,
    pub failed: AgentLifecycleState,
    pub restart_attempt: u32,
    phase: Phase,
    handed_off_lease: Option<ProcessLease>,
    operation_sha256: String,
    record_sha256: String,
}

impl LaunchWitness {
    fn invoking(
        starting: AgentLifecycleState,
        release_id: ReleaseId,
        restart_attempt: u32,
    ) -> Result<Self, SupervisorError> {
        let mut failed = starting.clone();
        failed.generation = failed
            .generation
            .checked_add(1)
            .ok_or_else(|| corrupt("launch lifecycle generation overflow"))?;
        failed.lifecycle = AgentLifecycle::Failed;
        let mut record = Self {
            schema_version: 1,
            agent_id: starting.agent_id.clone(),
            release_id,
            starting,
            failed,
            restart_attempt,
            phase: Phase::Invoking,
            handed_off_lease: None,
            operation_sha256: String::new(),
            record_sha256: String::new(),
        };
        record.operation_sha256 = record.operation_digest()?;
        record.record_sha256 = record.record_digest()?;
        record.validate()?;
        Ok(record)
    }

    pub(crate) fn completed(&self) -> bool {
        matches!(
            self.phase,
            Phase::SettledBeforeCreation
                | Phase::SettledNoChildCreated
                | Phase::HandedOff
                | Phase::RetiredAfterObservedExit
        )
    }

    pub(crate) fn owns_handoff(&self, lease: &ProcessLease) -> bool {
        self.phase == Phase::HandedOff && self.handed_off_lease.as_ref() == Some(lease)
    }

    pub(crate) fn before_creation(&self) -> bool {
        matches!(
            self.phase,
            Phase::BeforeCreation | Phase::SettledBeforeCreation
        )
    }

    pub(crate) fn refused_without_child(&self) -> bool {
        self.before_creation()
            || matches!(
                self.phase,
                Phase::NoChildCreated | Phase::SettledNoChildCreated
            )
    }

    pub(crate) fn settled_no_child_created(&self) -> bool {
        self.phase == Phase::SettledNoChildCreated
    }

    pub(crate) fn settled_before_creation(&self) -> bool {
        self.phase == Phase::SettledBeforeCreation
    }

    fn durability_component(&self) -> &'static str {
        if matches!(
            self.phase,
            Phase::HandedOff | Phase::RetiredAfterObservedExit
        ) {
            "launch_handoff"
        } else {
            "launch_attempt"
        }
    }

    fn operation_digest(&self) -> Result<String, SupervisorError> {
        digest(&(
            "hepta.supervisor.main-launch.operation.v1",
            self.schema_version,
            &self.agent_id,
            &self.release_id,
            &self.starting,
            &self.failed,
            self.restart_attempt,
        ))
    }

    fn record_digest(&self) -> Result<String, SupervisorError> {
        digest(&(
            "hepta.supervisor.main-launch.record.v1",
            &self.operation_sha256,
            self.phase,
            &self.handed_off_lease,
        ))
    }

    fn matches_lease(&self, lease: &ProcessLease) -> bool {
        lease.schema_version == PROCESS_LEASE_SCHEMA_VERSION
            && lease.agent_id == self.agent_id
            && lease.spawn_generation == self.starting.generation
            && lease.release_id == self.release_id
    }

    fn validate(&self) -> Result<(), SupervisorError> {
        if self.schema_version != 1
            || self.starting.schema_version != AGENT_STATE_SCHEMA_VERSION
            || self.failed.schema_version != AGENT_STATE_SCHEMA_VERSION
            || self.starting.agent_id != self.agent_id
            || self.failed.agent_id != self.agent_id
            || self.starting.lifecycle != AgentLifecycle::Starting
            || self.starting.generation == 0
            || self.starting.generation.checked_add(1) != Some(self.failed.generation)
            || self.failed.lifecycle != AgentLifecycle::Failed
            || self.operation_sha256 != self.operation_digest()?
            || self.record_sha256 != self.record_digest()?
        {
            return Err(corrupt(
                "launch identity, exact successor or digest differs",
            ));
        }
        ReleaseId::parse(self.release_id.as_str().to_owned())?;
        match (self.phase, self.handed_off_lease.as_ref()) {
            (Phase::HandedOff | Phase::RetiredAfterObservedExit, Some(lease))
                if self.matches_lease(lease) =>
            {
                ProcessIdentity::new(lease.identity.system_id(), lease.identity.incarnation())?;
            }
            (
                Phase::Invoking
                | Phase::BeforeCreation
                | Phase::SettledBeforeCreation
                | Phase::NoChildCreated
                | Phase::SettledNoChildCreated,
                None,
            ) => {}
            _ => return Err(corrupt("launch handoff does not bind its exact lease")),
        }
        Ok(())
    }
}

/// Retains both descriptors while acknowledging or advancing the record.
pub(crate) struct AcknowledgedLaunch {
    pub record: LaunchWitness,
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
            "launch-attempt parent identity or ownership changed",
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
        return Err(corrupt("launch-attempt retained file changed"));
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
            "launch-attempt input is not an owned bounded regular file",
        ));
    }
    let mut bytes = Vec::new();
    file.by_ref().take(MAX_BYTES + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 != metadata.len() {
        return Err(corrupt("launch-attempt input length changed"));
    }
    check_file(path, &file, &metadata)?;
    Ok((file, metadata, bytes))
}

fn open_record(root: &Path) -> Result<Option<AcknowledgedLaunch>, SupervisorError> {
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
        return Err(corrupt("launch-attempt record has additional links"));
    }
    let record: LaunchWitness =
        serde_json::from_slice(&bytes).map_err(|error| corrupt(&error.to_string()))?;
    record.validate()?;
    check_parent(root, &parent)?;
    Ok(Some(AcknowledgedLaunch {
        record,
        root: root.to_owned(),
        file,
        file_metadata,
        parent,
    }))
}

pub(crate) fn read(root: &Path) -> Result<Option<LaunchWitness>, SupervisorError> {
    Ok(open_record(root)?.map(|opened| opened.record))
}

impl AcknowledgedLaunch {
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
        crate::durability::sync_all(&self.file, self.record.durability_component())?;
        self.sync_parent(self.record.durability_component())?;
        Ok(self)
    }
}

pub(crate) fn acknowledge(
    root: &Path,
    expected: &LaunchWitness,
) -> Result<AcknowledgedLaunch, SupervisorError> {
    let opened = open_record(root)?.ok_or_else(|| corrupt("launch-attempt record disappeared"))?;
    if opened.record != *expected {
        return Err(corrupt(
            "launch-attempt record changed before acknowledgement",
        ));
    }
    // Matching bytes are not an acknowledgement of an earlier rename.
    opened.acknowledge()
}

fn publish(
    root: &Path,
    previous: Option<&LaunchWitness>,
    record: &LaunchWitness,
) -> Result<AcknowledgedLaunch, SupervisorError> {
    record.validate()?;
    let parent = open_parent(root)?;
    if read(root)?.as_ref() != previous {
        return Err(corrupt("launch-attempt predecessor changed"));
    }
    let mut bytes = serde_json::to_vec(record).map_err(|error| corrupt(&error.to_string()))?;
    bytes.push(b'\n');
    if bytes.len() as u64 > MAX_BYTES {
        return Err(corrupt("launch-attempt record exceeds its bound"));
    }
    let temp = root.join(format!(
        ".supervisor-launch-attempt-{}-{}.tmp",
        std::process::id(),
        SEQUENCE.fetch_add(1, Ordering::Relaxed)
    ));
    check_parent(root, &parent)?;
    crate::durable_publish::write_atomic(
        &temp,
        &root.join(FILE_NAME),
        &bytes,
        record.durability_component(),
    )?;
    check_parent(root, &parent)?;
    acknowledge(root, record)
}

pub(crate) fn begin(
    root: &Path,
    starting: AgentLifecycleState,
    release_id: ReleaseId,
    restart_attempt: u32,
) -> Result<LaunchWitness, SupervisorError> {
    let next = LaunchWitness::invoking(starting, release_id, restart_attempt)?;
    let previous = read(root)?;
    if let Some(record) = previous.as_ref() {
        if !record.completed()
            || record.agent_id != next.agent_id
            || record.starting.generation >= next.starting.generation
        {
            return Err(SupervisorError::UnresolvedLaunch(next.agent_id));
        }
        acknowledge(root, record)?;
    }
    if read_lease(root)?.is_some() {
        return Err(SupervisorError::UnresolvedLease(next.agent_id));
    }
    publish(root, previous.as_ref(), &next)?;
    Ok(next)
}

/// The caller has an explicit driver proof that process creation was not attempted.
pub(crate) fn record_before_creation(
    root: &Path,
    expected: &LaunchWitness,
) -> Result<AcknowledgedLaunch, SupervisorError> {
    record_refusal(root, expected, /*before_creation*/ true)
}

/// The caller proves no child was created, without claiming the creation call
/// was never attempted. Keep this fact distinct in the durable phase.
pub(crate) fn record_no_child_created(
    root: &Path,
    expected: &LaunchWitness,
) -> Result<AcknowledgedLaunch, SupervisorError> {
    record_refusal(root, expected, /*before_creation*/ false)
}

fn record_refusal(
    root: &Path,
    expected: &LaunchWitness,
    before_creation: bool,
) -> Result<AcknowledgedLaunch, SupervisorError> {
    let current = read(root)?.ok_or_else(|| corrupt("launch attempt disappeared"))?;
    if current.operation_sha256 != expected.operation_sha256
        || read_lease(root)?.is_some()
        || (!matches!(current.phase, Phase::Invoking)
            && (!current.refused_without_child() || current.before_creation() != before_creation))
    {
        return Err(corrupt(
            "explicit no-child proof does not own the pending launch",
        ));
    }
    if current.refused_without_child() {
        return acknowledge(root, &current);
    }
    let mut refused = current.clone();
    refused.phase = if before_creation {
        Phase::BeforeCreation
    } else {
        Phase::NoChildCreated
    };
    refused.record_sha256 = refused.record_digest()?;
    publish(root, Some(&current), &refused)
}

fn acknowledge_failed_lifecycle(proof: &AcknowledgedLaunch) -> Result<(), SupervisorError> {
    proof.guard()?;
    let path = proof.root.join(format!(
        "lifecycle-{:020}.json",
        proof.record.failed.generation
    ));
    let (file, metadata, bytes) = read_bounded(&path)?;
    let state: AgentLifecycleState =
        serde_json::from_slice(&bytes).map_err(|error| corrupt(&error.to_string()))?;
    if state != proof.record.failed {
        return Err(corrupt("pre-creation refusal lifecycle successor differs"));
    }
    crate::durability::sync_all(&file, "launch_lifecycle")?;
    proof.sync_parent("launch_lifecycle")?;
    check_file(&path, &file, &metadata)
}

pub(crate) fn complete_before_creation(
    proof: &AcknowledgedLaunch,
) -> Result<AcknowledgedLaunch, SupervisorError> {
    if !proof.record.before_creation() {
        return Err(corrupt(
            "launch has no proof that creation was not attempted",
        ));
    }
    complete_refusal(proof)
}

pub(crate) fn complete_no_child_created(
    proof: &AcknowledgedLaunch,
) -> Result<AcknowledgedLaunch, SupervisorError> {
    if !matches!(
        proof.record.phase,
        Phase::NoChildCreated | Phase::SettledNoChildCreated
    ) {
        return Err(corrupt("launch has no explicit no-child proof"));
    }
    complete_refusal(proof)
}

fn complete_refusal(proof: &AcknowledgedLaunch) -> Result<AcknowledgedLaunch, SupervisorError> {
    proof.guard()?;
    if !proof.record.refused_without_child() || read_lease(&proof.root)?.is_some() {
        return Err(corrupt(
            "launch has no explicit refusal or still has a lease",
        ));
    }
    acknowledge_failed_lifecycle(proof)?;
    if proof.record.completed() {
        return acknowledge(&proof.root, &proof.record);
    }
    let mut completed = proof.record.clone();
    completed.phase = if proof.record.before_creation() {
        Phase::SettledBeforeCreation
    } else {
        Phase::SettledNoChildCreated
    };
    completed.record_sha256 = completed.record_digest()?;
    publish(&proof.root, Some(&proof.record), &completed)
}

/// Retire an ambiguous handoff only after the same exact owner has a fully
/// acknowledged portable Completed exit and its exact lifecycle successor.
/// Lease absence alone never enters this path and is never a no-child proof.
pub(crate) fn retire_after_observed_exit(
    root: &Path,
    exit: &crate::process_exit_witness::DurableProcessExitWitness,
    lifecycle: &AgentLifecycleState,
) -> Result<(), SupervisorError> {
    let Some(current) = read(root)? else {
        return Ok(());
    };
    if current.completed() {
        return Ok(());
    }
    let lease = exit.lease().map_err(crate::process_exit_recovery::fault)?;
    if exit.phase != crate::process_exit_witness::ProcessExitWitnessPhase::Completed
        || current.phase != Phase::Invoking
        || !current.matches_lease(&lease)
        || lifecycle.agent_id != lease.agent_id
        || read_lease(root)?.is_some()
    {
        return Err(corrupt(
            "launch retirement requires the same completed exact exit",
        ));
    }
    let stored = crate::process_exit_witness::read(root)
        .map_err(crate::process_exit_recovery::fault)?
        .ok_or_else(|| corrupt("completed portable exit disappeared"))?;
    if stored != *exit {
        return Err(corrupt(
            "completed portable exit changed before launch retirement",
        ));
    }
    crate::process_exit_witness::complete(root, &lease)
        .map_err(crate::process_exit_recovery::fault)?;
    if let Some(bridge) = &exit.observed_exit_bridge {
        if lifecycle != &bridge.settled {
            return Err(corrupt(
                "launch retirement lifecycle differs from the exact exit bridge",
            ));
        }
        let observation = crate::observed_exit_witness::read(root)?
            .ok_or_else(|| corrupt("completed observed-exit proof disappeared"))?;
        if !observation.completed() || observation.lease != lease || observation.bridge() != *bridge
        {
            return Err(corrupt("launch retirement observed-exit operation differs"));
        }
        let proof = crate::observed_exit_witness::acknowledge(root, &observation)?;
        crate::observed_exit_witness::acknowledge_lifecycle(&proof)?;
    } else {
        let cleanup = exit
            .cleanup
            .ok_or_else(|| corrupt("completed exit has no cleanup"))?;
        let exact = match cleanup.lifecycle {
            Some(target) => {
                cleanup.generation.checked_add(1) == Some(lifecycle.generation)
                    && lifecycle.lifecycle == target
            }
            None => cleanup.generation == lifecycle.generation,
        };
        if !exact {
            return Err(corrupt(
                "launch retirement does not own the exact cleanup successor",
            ));
        }
    }
    let opened = acknowledge(root, &current)?;
    let path = root.join(format!("lifecycle-{:020}.json", lifecycle.generation));
    let (file, metadata, bytes) = read_bounded(&path)?;
    let stored: AgentLifecycleState =
        serde_json::from_slice(&bytes).map_err(|error| corrupt(&error.to_string()))?;
    if stored != *lifecycle {
        return Err(corrupt("launch retirement lifecycle changed"));
    }
    crate::durability::sync_all(&file, "launch_lifecycle")?;
    opened.sync_parent("launch_lifecycle")?;
    check_file(&path, &file, &metadata)?;
    let mut retired = current.clone();
    retired.phase = Phase::RetiredAfterObservedExit;
    retired.handed_off_lease = Some(lease);
    retired.record_sha256 = retired.record_digest()?;
    publish(root, Some(&current), &retired)?;
    Ok(())
}

/// Transfers the fence to an exact durable lease; this does not prove an exit.
pub(crate) fn handoff(root: &Path, lease: &ProcessLease) -> Result<(), SupervisorError> {
    let Some(current) = read(root)? else {
        // Pre-protocol owners retain their original lease/adoption path.
        return Ok(());
    };
    if !current.matches_lease(lease)
        || current.refused_without_child()
        || current.phase == Phase::RetiredAfterObservedExit
        || current
            .handed_off_lease
            .as_ref()
            .is_some_and(|stored| stored != lease)
    {
        return Err(corrupt("launch handoff lease identity differs"));
    }
    let opened = acknowledge(root, &current)?;
    let path = root.join("supervisor-process.json");
    let (file, metadata, bytes) = read_bounded(&path)?;
    let actual: ProcessLease =
        serde_json::from_slice(&bytes).map_err(|error| corrupt(&error.to_string()))?;
    if actual != *lease || metadata.nlink() != 1 {
        return Err(corrupt(
            "launch handoff requires its exact singly linked lease",
        ));
    }
    crate::durability::sync_all(&file, "launch_lease")?;
    opened.sync_parent("launch_lease")?;
    check_file(&path, &file, &metadata)?;
    if current.owns_handoff(lease) {
        return Ok(());
    }
    let mut completed = current.clone();
    completed.phase = Phase::HandedOff;
    completed.handed_off_lease = Some(lease.clone());
    completed.record_sha256 = completed.record_digest()?;
    publish(root, Some(&current), &completed)?;
    Ok(())
}

pub(crate) fn check_startable(root: &Path, agent_id: &AgentId) -> Result<(), SupervisorError> {
    if let Some(record) = read(root)?
        && (!record.completed() || &record.agent_id != agent_id)
    {
        return Err(SupervisorError::UnresolvedLaunch(agent_id.clone()));
    }
    Ok(())
}

pub(crate) fn failed_restart_was_before_creation(
    root: &Path,
    current: &AgentLifecycleState,
    restart_attempt: u32,
) -> Result<bool, SupervisorError> {
    let Some(record) = read(root)? else {
        return Ok(false);
    };
    if record.settled_before_creation()
        && record.failed == *current
        && record.restart_attempt == restart_attempt
    {
        acknowledge(root, &record)?;
        return Ok(true);
    }
    Ok(false)
}

pub(crate) fn failed_restart_has_no_child_proof(
    root: &Path,
    current: &AgentLifecycleState,
    restart_attempt: u32,
) -> Result<bool, SupervisorError> {
    if failed_restart_was_before_creation(root, current, restart_attempt)? {
        return Ok(true);
    }
    let Some(record) = read(root)? else {
        return Ok(false);
    };
    if record.settled_no_child_created()
        && record.failed == *current
        && record.restart_attempt == restart_attempt
    {
        acknowledge(root, &record)?;
        return Ok(true);
    }
    Ok(false)
}
