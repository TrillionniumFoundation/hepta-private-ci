use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::io;
use std::io::Read;
use std::io::Write;
use std::path::Path;

use codex_hepta_learning_artifacts::CellParameterBundleOwnerV1;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;
use tempfile::NamedTempFile;

use super::CellSplitCheckpointV1;
use super::CellSplitChildStateV1;
use super::CellSplitCommittedStateV1;
use super::CellSplitInFlightMessageV1;
use super::CellSplitMigrationError;
use super::CellSplitParentStateV1;
use super::CellSplitPhaseV1;

pub(super) const JOURNAL_VERSION: u64 = 2;
pub(super) const SNAPSHOT_VERSION: u64 = 1;

#[derive(Clone, Debug)]
pub(super) struct JournalState {
    pub(super) sequence: u64,
    pub(super) head: Digest32,
    pub(super) witness: Digest32,
}

/// The directory chain is established on create/reopen. Later replacements
/// change only the immediate parent's entry while that namespace stays stable.
#[derive(Clone, Copy, Debug)]
pub(super) enum JournalDirectorySync {
    Parent,
    Ancestry,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub(super) struct PersistedEnvelope {
    pub(super) version: u64,
    pub(super) sequence: u64,
    pub(super) phase: String,
    pub(super) writer_fence: u64,
    pub(super) head: String,
    // Defaults permit an old header to report its unsupported version. They
    // never authorize an unbound journal: V2 requires both parsed identities.
    #[serde(default)]
    pub(super) plan_digest: String,
    #[serde(default)]
    pub(super) handoff_plan_digest: String,
    pub(super) state: PersistedCommittedState,
    pub(super) witness: String,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub(super) struct PersistedCommittedState {
    pub(super) parent: PersistedParentState,
    pub(super) children: Vec<PersistedChildState>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub(super) parameter_bundle_owner: Option<Vec<u8>>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub(super) struct PersistedParentState {
    pub(super) checkpoint_generation: u64,
    pub(super) checkpoint_digest: String,
    pub(super) checkpoint_committed: bool,
    pub(super) selected_weights: String,
    pub(super) recurrent_state: Vec<u8>,
    pub(super) eligibility_state: Vec<u8>,
    pub(super) optimizer_state: Vec<u8>,
    pub(super) cache: Vec<u8>,
    pub(super) cache_generation: u64,
    pub(super) in_flight: Vec<PersistedMessage>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub(super) struct PersistedMessage {
    pub(super) message_id: String,
    pub(super) source_generation: u64,
    pub(super) payload: Vec<u8>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub(super) struct PersistedChildState {
    pub(super) child_id: String,
    pub(super) candidate_weights: String,
    pub(super) selected_weights: String,
    pub(super) recurrent_state: Vec<u8>,
    pub(super) eligibility_state: Vec<u8>,
    pub(super) optimizer_state: Vec<u8>,
    pub(super) cache: Vec<u8>,
    pub(super) cache_generation: u64,
    pub(super) message_fence: String,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub(super) struct PersistedSnapshot {
    pub(super) version: u64,
    pub(super) plan_digest: String,
    pub(super) predecessor_generation: u64,
    pub(super) candidate_generation: u64,
    pub(super) state: PersistedCommittedState,
}

pub(super) fn phase_name(phase: CellSplitPhaseV1) -> &'static str {
    match phase {
        CellSplitPhaseV1::Empty => "empty",
        CellSplitPhaseV1::Prepared => "prepared",
        CellSplitPhaseV1::Migrating => "migrating",
        CellSplitPhaseV1::Committed => "committed",
        CellSplitPhaseV1::RolledBack => "rolled_back",
        CellSplitPhaseV1::Quarantined => "quarantined",
    }
}

pub(super) fn decode_phase(value: &str) -> Result<CellSplitPhaseV1, CellSplitMigrationError> {
    match value {
        "empty" => Ok(CellSplitPhaseV1::Empty),
        "prepared" => Ok(CellSplitPhaseV1::Prepared),
        "migrating" => Ok(CellSplitPhaseV1::Migrating),
        "committed" => Ok(CellSplitPhaseV1::Committed),
        "rolled_back" => Ok(CellSplitPhaseV1::RolledBack),
        "quarantined" => Ok(CellSplitPhaseV1::Quarantined),
        _ => Err(CellSplitMigrationError::JournalCorrupt),
    }
}

pub(super) fn parse_digest(value: &str) -> Result<Digest32, CellSplitMigrationError> {
    value
        .parse()
        .map_err(|_| CellSplitMigrationError::JournalCorrupt)
}

pub(super) fn validate_envelope(
    envelope: &PersistedEnvelope,
) -> Result<(), CellSplitMigrationError> {
    if envelope.version != JOURNAL_VERSION {
        return Err(CellSplitMigrationError::UnsupportedJournalVersion {
            version: envelope.version,
        });
    }
    let witness = envelope.witness.clone();
    let mut unsigned = envelope.clone();
    unsigned.witness.clear();
    let expected = Digest32::of_bytes(
        &serde_json::to_vec(&unsigned).map_err(|_| CellSplitMigrationError::JournalCorrupt)?,
    );
    if witness != expected.to_string() {
        return Err(CellSplitMigrationError::JournalCorrupt);
    }
    parse_digest(&envelope.head)?;
    parse_digest(&envelope.witness)?;
    parse_digest(&envelope.plan_digest)?;
    parse_digest(&envelope.handoff_plan_digest)?;
    decode_phase(&envelope.phase)?;
    Ok(())
}

pub(super) fn lock_journal(path: &Path) -> Result<File, CellSplitMigrationError> {
    let mut name = path
        .file_name()
        .ok_or(CellSplitMigrationError::JournalIo)?
        .to_os_string();
    name.push(".lock");
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent).map_err(|_| CellSplitMigrationError::JournalIo)?;
    }
    let mut options = File::options();
    options.read(true).write(true).create(true).truncate(false);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;

        options.mode(0o600);
    }
    let lock = open_journal_entry(&mut options, &path.with_file_name(name))
        .map_err(|_| CellSplitMigrationError::JournalIo)?;
    lock.lock()
        .map_err(|_| CellSplitMigrationError::JournalIo)?;
    Ok(lock)
}

/// Open the final directory entry without redirecting an owner to a different
/// file. Check the opened handle before any read or advisory lock.
fn open_journal_entry(options: &mut OpenOptions, path: &Path) -> io::Result<File> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;

        options.custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK);
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;

        const FILE_FLAG_OPEN_REPARSE_POINT: u32 = 0x0020_0000;
        options.custom_flags(FILE_FLAG_OPEN_REPARSE_POINT);
    }
    let file = options.open(path)?;
    let metadata = file.metadata()?;
    if !metadata.is_file() {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "cell split journal entry must be an ordinary file",
        ));
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;

        const FILE_ATTRIBUTE_REPARSE_POINT: u32 = 0x0400;
        if metadata.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0 {
            return Err(io::Error::new(
                io::ErrorKind::InvalidData,
                "cell split journal entry must not be a reparse point",
            ));
        }
    }
    Ok(file)
}

pub(super) fn read_journal(path: &Path) -> io::Result<Vec<u8>> {
    let mut file = open_journal_entry(File::options().read(true), path)?;
    let mut bytes = Vec::new();
    file.read_to_end(&mut bytes)?;
    Ok(bytes)
}

pub(super) fn write_atomic(
    path: &Path,
    envelope: &PersistedEnvelope,
    directory_sync: JournalDirectorySync,
) -> Result<(), CellSplitMigrationError> {
    let parent = path
        .parent()
        .filter(|parent| !parent.as_os_str().is_empty())
        .unwrap_or_else(|| Path::new("."));
    let bytes =
        serde_json::to_vec(envelope).map_err(|_| CellSplitMigrationError::JournalCorrupt)?;
    let mut file = NamedTempFile::new_in(parent).map_err(|_| CellSplitMigrationError::JournalIo)?;
    file.write_all(&bytes)
        .and_then(|()| file.as_file().sync_all())
        .map_err(|_| CellSplitMigrationError::JournalIo)?;
    file.persist(path)
        .map_err(|_| CellSplitMigrationError::JournalIo)?;
    sync_journal_directory(path, directory_sync)?;
    Ok(())
}

/// On Unix, synchronize the directory entries required by this owner state.
/// Failure is indeterminate: the new envelope may already be visible.
pub(super) fn sync_journal_directory(
    path: &Path,
    directory_sync: JournalDirectorySync,
) -> Result<(), CellSplitMigrationError> {
    #[cfg(unix)]
    {
        let parent = path
            .parent()
            .filter(|parent| !parent.as_os_str().is_empty())
            .unwrap_or_else(|| Path::new("."));
        let parent = fs::canonicalize(parent)
            .map_err(|_| CellSplitMigrationError::JournalDurabilityUnknown)?;
        let limit = match directory_sync {
            JournalDirectorySync::Parent => 1,
            JournalDirectorySync::Ancestry => usize::MAX,
        };
        for directory in parent.ancestors().take(limit) {
            File::open(directory)
                .and_then(|directory| directory.sync_all())
                .map_err(|_| CellSplitMigrationError::JournalDurabilityUnknown)?;
        }
    }
    #[cfg(not(unix))]
    let _ = (path, directory_sync);
    Ok(())
}

pub(super) fn encode_state(
    state: &CellSplitCommittedStateV1,
    parameter_bundle_owner: Option<&CellParameterBundleOwnerV1>,
) -> Result<PersistedCommittedState, CellSplitMigrationError> {
    Ok(PersistedCommittedState {
        parent: PersistedParentState {
            checkpoint_generation: state.parent.checkpoint.generation,
            checkpoint_digest: state.parent.checkpoint.digest.to_string(),
            checkpoint_committed: state.parent.checkpoint.committed,
            selected_weights: state.parent.selected_weights.to_string(),
            recurrent_state: state.parent.recurrent_state.clone(),
            eligibility_state: state.parent.eligibility_state.clone(),
            optimizer_state: state.parent.optimizer_state.clone(),
            cache: state.parent.cache.clone(),
            cache_generation: state.parent.cache_generation,
            in_flight: state
                .parent
                .in_flight
                .iter()
                .map(|message| PersistedMessage {
                    message_id: message.message_id.clone(),
                    source_generation: message.source_generation,
                    payload: message.payload.clone(),
                })
                .collect(),
        },
        children: state
            .children
            .iter()
            .map(|child| PersistedChildState {
                child_id: child.child_id.clone(),
                candidate_weights: child.candidate_weights.to_string(),
                selected_weights: child.selected_weights.to_string(),
                recurrent_state: child.recurrent_state.clone(),
                eligibility_state: child.eligibility_state.clone(),
                optimizer_state: child.optimizer_state.clone(),
                cache: child.cache.clone(),
                cache_generation: child.cache_generation,
                message_fence: child.message_fence.to_string(),
            })
            .collect(),
        parameter_bundle_owner: parameter_bundle_owner
            .map(CellParameterBundleOwnerV1::snapshot_wire)
            .transpose()
            .map_err(|_| CellSplitMigrationError::JournalCorrupt)?,
    })
}

pub(super) fn decode_state(
    state: &PersistedCommittedState,
) -> Result<
    (
        CellSplitCommittedStateV1,
        Option<CellParameterBundleOwnerV1>,
    ),
    CellSplitMigrationError,
> {
    let owner = state
        .parameter_bundle_owner
        .as_deref()
        .map(CellParameterBundleOwnerV1::reopen_wire)
        .transpose()
        .map_err(|_| CellSplitMigrationError::JournalCorrupt)?;
    Ok((
        CellSplitCommittedStateV1 {
            parent: CellSplitParentStateV1 {
                checkpoint: CellSplitCheckpointV1 {
                    generation: state.parent.checkpoint_generation,
                    digest: parse_digest(&state.parent.checkpoint_digest)?,
                    committed: state.parent.checkpoint_committed,
                },
                selected_weights: parse_digest(&state.parent.selected_weights)?,
                recurrent_state: state.parent.recurrent_state.clone(),
                eligibility_state: state.parent.eligibility_state.clone(),
                optimizer_state: state.parent.optimizer_state.clone(),
                cache: state.parent.cache.clone(),
                cache_generation: state.parent.cache_generation,
                in_flight: state
                    .parent
                    .in_flight
                    .iter()
                    .map(|message| CellSplitInFlightMessageV1 {
                        message_id: message.message_id.clone(),
                        source_generation: message.source_generation,
                        payload: message.payload.clone(),
                    })
                    .collect(),
            },
            children: state
                .children
                .iter()
                .map(|child| {
                    Ok(CellSplitChildStateV1 {
                        child_id: child.child_id.clone(),
                        candidate_weights: parse_digest(&child.candidate_weights)?,
                        selected_weights: parse_digest(&child.selected_weights)?,
                        recurrent_state: child.recurrent_state.clone(),
                        eligibility_state: child.eligibility_state.clone(),
                        optimizer_state: child.optimizer_state.clone(),
                        cache: child.cache.clone(),
                        cache_generation: child.cache_generation,
                        message_fence: parse_digest(&child.message_fence)?,
                    })
                })
                .collect::<Result<Vec<_>, CellSplitMigrationError>>()?,
        },
        owner,
    ))
}
