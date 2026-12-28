//! Trusted startup-only pins for the explicit Linux closed-owner profile.

use std::fs;
use std::io;
use std::io::Read;
use std::os::fd::AsRawFd;
use std::os::unix::fs::MetadataExt;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use std::sync::Arc;
use std::time::Duration;

use codex_hepta_agent_protocol::MAX_PON_CLOSED_LOCAL_CONTROL_FRAME_BYTES;
use codex_hepta_agent_protocol::MAX_PON_CLOSED_LOCAL_PACKET_BYTES;
use codex_hepta_contracts::Sha256Digest;
use rustix::fs::FlockOperation;
use rustix::fs::Mode;
use rustix::fs::OFlags;
use serde::Deserialize;
use serde::Serialize;
use sha2::Digest;
use sha2::Sha256;
use tokio::sync::Semaphore;

use super::observation::hex;
use crate::AgentdError;

const MAX_EXECUTABLE_BYTES: u64 = 512 * 1024 * 1024;

// The first profile is the native default development context with genesis
// time 1, not a caller-defined chain. The ordinary CLI checks this context
// against the existing namespace's STORAGE_CONTEXT before native admission
// or observation. Its real status output is covered by CLI qualification.
pub(crate) const DEVELOPMENT_NETWORK: &str =
    "a567a600cd8730adc5dba6c29846aa6f16cbdf8e986999a7a528b3c29c8580b2";
pub(crate) const DEVELOPMENT_PARAMETERS: &str =
    "55550d1449accdacacbcdde75db1982de6448fff3f864bcf6b61aa9a7e5d4095";
pub(crate) const DEVELOPMENT_GENESIS: &str =
    "b903759c2b1e448772c891712526988294b524d93dbefe2ffa0e429310cb30b6";

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct PonHostFileV2 {
    pub(crate) schema_version: u32,
    pub(crate) provider_kind: String,
    pub(crate) final_use_scope_sha256: Sha256Digest,
    pub(crate) final_use_signer_id: String,
    pub(crate) final_use_verifying_key_hex: String,
    pub(crate) final_use_revocations_file: PathBuf,
    pub(crate) pon: PonProfileV1,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct PonProfileV1 {
    pub(crate) profile: String,
    pub(crate) executable: PathBuf,
    pub(crate) executable_sha256: Sha256Digest,
    pub(crate) namespace: PathBuf,
    pub(crate) observation_temp_root: PathBuf,
    pub(crate) network: Sha256Digest,
    pub(crate) parameters: Sha256Digest,
    pub(crate) genesis: Sha256Digest,
    pub(crate) genesis_time_ms: u64,
    pub(crate) state_backend: String,
    pub(crate) packet_max_bytes: usize,
    pub(crate) control_frame_max_bytes: u64,
    pub(crate) timeout_ms: u64,
    pub(crate) observation_snapshot_max_bytes: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
struct FileIdentity {
    device: u64,
    inode: u64,
}

impl FileIdentity {
    fn of(value: &fs::Metadata) -> Self {
        Self {
            device: value.dev(),
            inode: value.ino(),
        }
    }
}

#[derive(Debug)]
pub(crate) struct NativeProfile {
    pub(crate) configuration: PonProfileV1,
    pub(crate) contract_digest: Sha256Digest,
    pub(crate) destination_id: String,
    pub(crate) gate: Arc<Semaphore>,
    #[cfg(test)]
    pub(super) run_entries: std::sync::atomic::AtomicUsize,
    executable: fs::File,
    executable_metadata: fs::Metadata,
    directory: fs::File,
    directory_id: FileIdentity,
    temporary_directory: fs::File,
    temporary_directory_id: FileIdentity,
    database_id: FileIdentity,
    owner_id: FileIdentity,
}

impl NativeProfile {
    pub(crate) fn open(configuration: PonProfileV1) -> Result<Arc<Self>, AgentdError> {
        if configuration.profile != "closed-local-owner"
            || configuration.network.as_str() != DEVELOPMENT_NETWORK
            || configuration.parameters.as_str() != DEVELOPMENT_PARAMETERS
            || configuration.genesis.as_str() != DEVELOPMENT_GENESIS
            || configuration.genesis_time_ms != 1
            || !["legacy-v2", "authenticated-v1"].contains(&configuration.state_backend.as_str())
            || configuration.packet_max_bytes != MAX_PON_CLOSED_LOCAL_PACKET_BYTES
            || configuration.control_frame_max_bytes != MAX_PON_CLOSED_LOCAL_CONTROL_FRAME_BYTES
            || !(1_000..=30_000).contains(&configuration.timeout_ms)
            || !(1..=64 * 1024 * 1024).contains(&configuration.observation_snapshot_max_bytes)
        {
            return Err(invalid(
                "unsupported closed-local PoN profile or bounds; live owner is unavailable",
            ));
        }
        canonical(&configuration.executable)?;
        canonical(&configuration.namespace)?;
        canonical(&configuration.observation_temp_root)?;
        if configuration
            .observation_temp_root
            .starts_with(&configuration.namespace)
            || configuration
                .namespace
                .starts_with(&configuration.observation_temp_root)
        {
            return Err(invalid(
                "PoN observation temporary root must be separate from the original namespace",
            ));
        }
        let mut executable = open(&configuration.executable, OFlags::RDONLY)?;
        let executable_metadata = executable.metadata()?;
        if !executable_metadata.is_file()
            || executable_metadata.nlink() != 1
            || executable_metadata.mode() & 0o022 != 0
            || executable_metadata.mode() & 0o111 == 0
            || !(4..=MAX_EXECUTABLE_BYTES).contains(&executable_metadata.len())
        {
            return Err(invalid(
                "PoN executable must be a pinned regular ELF without shared writes",
            ));
        }
        let mut prefix = [0; 4];
        executable.read_exact(&mut prefix)?;
        if prefix != *b"\x7fELF" {
            return Err(invalid("PoN profile accepts a native ELF executable only"));
        }
        let mut digest = Sha256::new();
        digest.update(prefix);
        let mut bytes = [0; 64 * 1024];
        let mut observed = 4_u64;
        loop {
            let count = executable.read(&mut bytes)?;
            if count == 0 {
                break;
            }
            observed += count as u64;
            if observed > MAX_EXECUTABLE_BYTES {
                return Err(invalid("PoN executable grew beyond its bound"));
            }
            digest.update(&bytes[..count]);
        }
        if observed != executable_metadata.len()
            || hex(&digest.finalize()) != configuration.executable_sha256.as_str()
            || !same_executable(&executable_metadata, &executable.metadata()?)
        {
            return Err(invalid(
                "PoN executable changed or does not match its startup pin",
            ));
        }
        let directory = open(&configuration.namespace, OFlags::RDONLY | OFlags::DIRECTORY)?;
        let metadata = directory.metadata()?;
        if !metadata.is_dir() || metadata.mode() & 0o077 != 0 {
            return Err(invalid(
                "PoN namespace must be an existing private directory",
            ));
        }
        let directory_id = FileIdentity::of(&metadata);
        let temporary_directory = open(
            &configuration.observation_temp_root,
            OFlags::RDONLY | OFlags::DIRECTORY,
        )?;
        let temporary_metadata = temporary_directory.metadata()?;
        if !temporary_metadata.is_dir() || temporary_metadata.mode() & 0o077 != 0 {
            return Err(invalid(
                "PoN observation temporary root must be an existing private directory",
            ));
        }
        let temporary_directory_id = FileIdentity::of(&temporary_metadata);
        let database_id = private_regular_identity(&configuration.namespace.join("native.sqlite"))?;
        let owner_id = private_regular_identity(&configuration.namespace.join("owner.lock"))?;
        #[derive(Serialize)]
        struct Contract<'a> {
            schema: &'static str,
            configuration: &'a PonProfileV1,
            directory: FileIdentity,
            temporary_directory: FileIdentity,
            database: FileIdentity,
            owner: FileIdentity,
        }
        let mut encoded = b"hepta.agentd.pon-closed-local.contract.v1\0".to_vec();
        encoded.extend(serde_json::to_vec(&Contract {
            schema: "pon-closed-local-contract-v1",
            configuration: &configuration,
            directory: directory_id,
            temporary_directory: temporary_directory_id,
            database: database_id,
            owner: owner_id,
        })?);
        let contract_digest = Sha256Digest::for_bytes(&encoded);
        let destination_id = format!("pon-closed-local-v1:{}", contract_digest.as_str());
        let value = Arc::new(Self {
            configuration,
            contract_digest,
            destination_id,
            gate: Arc::new(Semaphore::new(1)),
            #[cfg(test)]
            run_entries: std::sync::atomic::AtomicUsize::new(0),
            executable,
            executable_metadata,
            directory,
            directory_id,
            database_id,
            owner_id,
            temporary_directory,
            temporary_directory_id,
        });
        value.check_closed()?;
        Ok(value)
    }

    /// Refuse a busy live owner before claiming FinalUse. The native owner still
    /// arbitrates races after this probe; a later busy outcome is indeterminate.
    pub(crate) fn check_closed(&self) -> Result<(), AgentdError> {
        self.check_identity()?;
        let owner = open(
            &self.configuration.namespace.join("owner.lock"),
            OFlags::RDWR,
        )?;
        if FileIdentity::of(&owner.metadata()?) != self.owner_id {
            return Err(invalid("PoN original owner lock changed"));
        }
        rustix::fs::flock(&owner, FlockOperation::NonBlockingLockExclusive)
            .map_err(|_| invalid("PoN closed-local profile cannot contact a live or busy owner"))?;
        rustix::fs::flock(&owner, FlockOperation::Unlock).map_err(io::Error::from)?;
        self.check_identity()
    }

    pub(crate) fn check_identity(&self) -> Result<(), AgentdError> {
        canonical(&self.configuration.executable)?;
        canonical(&self.configuration.namespace)?;
        canonical(&self.configuration.observation_temp_root)?;
        let metadata = fs::symlink_metadata(&self.configuration.namespace)?;
        let temporary_metadata = fs::symlink_metadata(&self.configuration.observation_temp_root)?;
        if !metadata.is_dir()
            || metadata.mode() & 0o077 != 0
            || FileIdentity::of(&metadata) != self.directory_id
            || FileIdentity::of(&self.directory.metadata()?) != self.directory_id
            || !temporary_metadata.is_dir()
            || temporary_metadata.mode() & 0o077 != 0
            || FileIdentity::of(&temporary_metadata) != self.temporary_directory_id
            || FileIdentity::of(&self.temporary_directory.metadata()?)
                != self.temporary_directory_id
            || private_regular_identity(&self.configuration.namespace.join("native.sqlite"))?
                != self.database_id
            || private_regular_identity(&self.configuration.namespace.join("owner.lock"))?
                != self.owner_id
            || !same_executable(&self.executable_metadata, &self.executable.metadata()?)
            || !same_executable(
                &self.executable_metadata,
                &fs::symlink_metadata(&self.configuration.executable)?,
            )
        {
            return Err(invalid(
                "PoN pinned executable or original namespace identity changed",
            ));
        }
        for marker in [
            "initializing.json",
            "authenticated-migration.pending",
            "owner-task-policy.required",
            "resource-owner-v1.journal",
            "native.sqlite-wal",
            "native.sqlite-shm",
            "native.sqlite-journal",
        ] {
            match fs::symlink_metadata(self.configuration.namespace.join(marker)) {
                Err(error) if error.kind() == io::ErrorKind::NotFound => {}
                Err(error) => return Err(error.into()),
                Ok(_) => {
                    return Err(invalid(
                        "PoN closed-local namespace requires another owner or recovery",
                    ));
                }
            }
        }
        Ok(())
    }

    pub(crate) fn command(&self, operation: &str, temporary_directory: &Path) -> Command {
        // Both descriptors are resolved by the child before exec closes them.
        // The working directory binds --store . to the already opened inode.
        let mut command = Command::new(format!("/proc/self/fd/{}", self.executable.as_raw_fd()));
        command.current_dir(format!("/proc/self/fd/{}", self.directory.as_raw_fd()));
        command
            .env_clear()
            .env("TMPDIR", temporary_directory)
            .args([
                operation,
                "--development",
                "--store",
                ".",
                "--state-backend",
                &self.configuration.state_backend,
                "--genesis-time",
                &self.configuration.genesis_time_ms.to_string(),
                "--workers",
                "1",
                "--packet-stdin",
            ]);
        if operation == "packet-status" {
            command
                .arg("--observation-temp-root")
                .arg(temporary_directory);
            command.args([
                "--observation-snapshot-bytes",
                &self
                    .configuration
                    .observation_snapshot_max_bytes
                    .to_string(),
                "--observation-cpu-seconds",
                "5",
                "--observation-wall-seconds",
                &self.configuration.timeout_ms.div_ceil(1000).to_string(),
            ]);
        }
        command
    }

    pub(crate) fn timeout(&self) -> Duration {
        Duration::from_millis(self.configuration.timeout_ms)
    }
}

fn canonical(path: &Path) -> Result<(), AgentdError> {
    if !path.is_absolute() || path.canonicalize()? != path {
        return Err(invalid(
            "PoN profile paths must be absolute, canonical and symlink-free",
        ));
    }
    Ok(())
}

fn open(path: &Path, flags: OFlags) -> io::Result<fs::File> {
    rustix::fs::open(
        path,
        flags | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC,
        Mode::empty(),
    )
    .map(fs::File::from)
    .map_err(io::Error::from)
}

fn private_regular_identity(path: &Path) -> Result<FileIdentity, AgentdError> {
    let file = open(path, OFlags::RDONLY)?;
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.nlink() != 1 || metadata.mode() & 0o077 != 0 {
        return Err(invalid(
            "PoN namespace files must be private regular files with one link",
        ));
    }
    Ok(FileIdentity::of(&metadata))
}

fn same_executable(a: &fs::Metadata, b: &fs::Metadata) -> bool {
    b.is_file()
        && a.dev() == b.dev()
        && a.ino() == b.ino()
        && a.len() == b.len()
        && a.mode() == b.mode()
        && a.nlink() == b.nlink()
        && a.ctime() == b.ctime()
        && a.ctime_nsec() == b.ctime_nsec()
        && a.mtime() == b.mtime()
        && a.mtime_nsec() == b.mtime_nsec()
}

fn invalid(message: &str) -> AgentdError {
    AgentdError::Invalid(message.to_string())
}
