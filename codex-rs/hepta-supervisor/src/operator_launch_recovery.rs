//! External evidence preparation is a separate owner action, never a grant.
//! The foreground launcher keeps admission closed under its Supervisor flock.
//! Whole-file observations below only bind inputs for Agentd's existing verifier.

use std::collections::BTreeMap;
use std::ffi::OsString;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::time::Instant;

use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentRecord;
use codex_hepta_fleet::FleetRegistry;
use serde_json::Value;
use serde_json::json;
use sha2::Digest;
use sha2::Sha256;

use super::Prepared;
use super::TICK_INTERVAL;
use super::file_identity;
use super::open_input;
use super::validate_directory;

const FRONTIER_BOUND: u64 = 64 * 1024;
const TRUST_BOUND: u64 = 8 * 1024;

pub(super) struct RecoveryInputs {
    pub(super) frontier: PathBuf,
    pub(super) trust: PathBuf,
}

impl RecoveryInputs {
    pub(super) fn from_flags(values: &mut BTreeMap<String, OsString>) -> Result<Self> {
        let frontier = values
            .remove("--evidence-recovery-frontier-file")
            .context("--evidence-recovery-frontier-file is required")?
            .into();
        let trust = values
            .remove("--evidence-recovery-frontier-trust-file")
            .context("--evidence-recovery-frontier-trust-file is required")?
            .into();
        Ok(Self { frontier, trust })
    }

    pub(super) fn prepare(&self, task_root: &Path) -> Result<RecoveryPaths> {
        ensure!(
            self.frontier != self.trust,
            "recovery files must be distinct"
        );
        Ok(RecoveryPaths {
            frontier: ExternalPath::new(&self.frontier, task_root)?,
            trust: ExternalPath::new(&self.trust, task_root)?,
        })
    }
}

struct ExternalPath {
    path: PathBuf,
    parent: File,
}

impl ExternalPath {
    fn new(path: &Path, task_root: &Path) -> Result<Self> {
        let parent = path.parent().context("recovery file has no parent")?;
        let name = path.file_name().context("recovery file has no name")?;
        ensure!(
            path.is_absolute() && parent.join(name) == path,
            "recovery file must be normalized"
        );
        ensure!(
            !path.starts_with(task_root),
            "recovery authority must remain outside the task root"
        );
        let owner = retain_directory(parent)?;
        match std::fs::symlink_metadata(path) {
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
            Err(error) => return Err(error.into()),
            Ok(_) => anyhow::bail!("recovery inputs must not predate this fresh task"),
        }
        Ok(Self {
            path: path.to_path_buf(),
            parent: owner,
        })
    }

    fn require_parent(&self) -> Result<()> {
        require_directory(
            &self.parent,
            self.path.parent().context("recovery parent disappeared")?,
        )
    }

    fn read_published(&self, maximum: u64) -> Result<Option<PublishedFile>> {
        self.require_parent()?;
        match std::fs::symlink_metadata(&self.path) {
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(None),
            Err(error) => return Err(error.into()),
            Ok(_) => {}
        }
        let mut file = open_input(&self.path, /*private*/ true, maximum)?;
        let identity = file_identity(&file.metadata()?);
        let mut bytes = Vec::new();
        Read::by_ref(&mut file)
            .take(maximum + 1)
            .read_to_end(&mut bytes)?;
        ensure!(
            bytes.len() as u64 <= maximum,
            "recovery file exceeded its bound"
        );
        let value: Value = serde_json::from_slice(&bytes).context(
            "recovery input is incomplete or invalid JSON; publish a complete immutable file",
        )?;
        ensure!(
            value.is_object(),
            "recovery input must be a complete JSON object"
        );
        let published = PublishedFile {
            path: self.path.clone(),
            parent: self.parent.try_clone()?,
            file,
            identity,
            digest: format!("{:x}", Sha256::digest(&bytes)),
        };
        published.require_current()?;
        Ok(Some(published))
    }
}

pub(super) struct RecoveryPaths {
    frontier: ExternalPath,
    trust: ExternalPath,
}

impl RecoveryPaths {
    pub(super) fn bind(
        self,
        record: AgentRecord,
        task_root: &Path,
        fleet_root: &Path,
    ) -> Result<PendingRecovery> {
        ensure!(
            record.lifecycle.lifecycle == AgentLifecycle::Stopped
                && record.lifecycle.generation == 0,
            "external preparation requires this freshly registered stopped generation"
        );
        let roots = [
            task_root,
            fleet_root,
            record.layout.home_root(),
            record.layout.run_root(),
            record.manifest.workspace.as_path(),
        ]
        .into_iter()
        .map(|path| Ok((path.to_path_buf(), retain_directory(path)?)))
        .collect::<Result<Vec<_>>>()?;
        Ok(PendingRecovery {
            paths: self,
            record,
            roots,
        })
    }
}

pub(super) struct PendingRecovery {
    paths: RecoveryPaths,
    record: AgentRecord,
    roots: Vec<(PathBuf, File)>,
}

impl PendingRecovery {
    pub(super) fn require_roots(&self) -> Result<()> {
        for (path, owner) in &self.roots {
            require_directory(owner, path)?;
        }
        self.paths.frontier.require_parent()?;
        self.paths.trust.require_parent()
    }

    pub(super) fn require_stopped_record(&self, registry: &FleetRegistry) -> Result<()> {
        self.require_roots()?;
        ensure!(
            registry.load_agent(&self.record.manifest.agent_id)? == self.record,
            "registered identity or stopped generation changed during external recovery preparation"
        );
        Ok(())
    }

    pub(super) fn observe(&self, registry: &FleetRegistry) -> Result<Option<RecoveryHandoff>> {
        self.require_stopped_record(registry)?;
        let frontier = self.paths.frontier.read_published(FRONTIER_BOUND)?;
        let trust = self.paths.trust.read_published(TRUST_BOUND)?;
        self.require_stopped_record(registry)?;
        match (frontier, trust) {
            (Some(frontier), Some(trust)) => Ok(Some(RecoveryHandoff { frontier, trust })),
            _ => Ok(None),
        }
    }
}

type Identity = (u64, u64, u64, i64, i64, i64, i64, u32);

struct PublishedFile {
    path: PathBuf,
    parent: File,
    file: File,
    identity: Identity,
    digest: String,
}

impl PublishedFile {
    fn require_current(&self) -> Result<()> {
        require_directory(
            &self.parent,
            self.path.parent().context("recovery parent missing")?,
        )?;
        let opened = self.file.metadata()?;
        let named = std::fs::symlink_metadata(&self.path)?;
        ensure!(
            opened.is_file()
                && named.is_file()
                && opened.nlink() == 1
                && named.nlink() == 1
                && opened.uid() == rustix::process::geteuid().as_raw()
                && named.uid() == opened.uid()
                && file_identity(&opened) == self.identity
                && file_identity(&named) == self.identity,
            "published recovery input changed before Agentd readiness"
        );
        Ok(())
    }
}

pub(super) struct RecoveryHandoff {
    frontier: PublishedFile,
    trust: PublishedFile,
}

impl RecoveryHandoff {
    pub(super) fn append_arguments(&self, arguments: &mut Vec<OsString>) {
        arguments.extend([
            "--evidence-recovery-frontier-file".into(),
            self.frontier.path.as_os_str().to_owned(),
            "--evidence-recovery-frontier-trust-file".into(),
            self.trust.path.as_os_str().to_owned(),
        ]);
    }

    pub(super) fn require_current(&self) -> Result<()> {
        self.frontier.require_current()?;
        self.trust.require_current()
    }

    pub(super) fn receipt(&self) -> Value {
        json!({
            "frontier_file": self.frontier.path,
            "frontier_sha256": self.frontier.digest,
            "signer_trust_file": self.trust.path,
            "signer_trust_sha256": self.trust.digest,
            "file_observation_is_startup_authority": false,
        })
    }
}

pub(super) async fn wait_for_publication(
    prepared: &Prepared,
    deadline: Instant,
    terminate: &mut tokio::signal::unix::Signal,
    interrupt: &mut tokio::signal::unix::Signal,
) -> Result<RecoveryHandoff> {
    loop {
        ensure!(
            Instant::now() < deadline,
            "external evidence image preparation and recovery authorization did not complete before the startup deadline"
        );
        if let Some(handoff) = prepared.recovery.observe(&prepared.registry)? {
            return Ok(handoff);
        }
        tokio::select! {
            _ = terminate.recv() => anyhow::bail!("launcher interrupted while awaiting external recovery authorization"),
            _ = interrupt.recv() => anyhow::bail!("launcher interrupted while awaiting external recovery authorization"),
            _ = tokio::time::sleep(TICK_INTERVAL.min(deadline.saturating_duration_since(Instant::now()))) => {}
        }
    }
}

fn retain_directory(path: &Path) -> Result<File> {
    validate_directory(path, /*private*/ true)?;
    let file = OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_NOFOLLOW | libc::O_DIRECTORY | libc::O_CLOEXEC)
        .open(path)?;
    require_directory(&file, path)?;
    Ok(file)
}

fn require_directory(file: &File, path: &Path) -> Result<()> {
    validate_directory(path, /*private*/ true)?;
    let opened = file.metadata()?;
    let named = std::fs::symlink_metadata(path)?;
    ensure!(
        opened.is_dir()
            && opened.nlink() > 0
            && (opened.dev(), opened.ino()) == (named.dev(), named.ino()),
        "retained recovery directory was replaced"
    );
    Ok(())
}

#[cfg(test)]
#[path = "operator_launch_recovery_tests.rs"]
mod tests;
