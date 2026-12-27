//! Independent read-only access to the original Artifact owner's physical
//! CURRENT and withdrawal frontier. A retained signed snapshot is only a floor.

use std::os::unix::fs::MetadataExt;
use std::sync::Mutex;

use crate::owner_service::DurableWithdrawalFloor;
use crate::owner_service::WITHDRAWAL_FLOOR_RECORD_BYTES;

use super::*;

#[path = "owner_selection_files.rs"]
mod selection_files;

const DURABLE_WITHDRAWAL_FLOOR_DIRECTORY: &str = "writer/withdrawal-floor-v1";

#[derive(Clone, Debug, Eq, PartialEq)]
struct DirectoryPin {
    relative: &'static str,
    device: u64,
    inode: u64,
    uid: u32,
    mode: u32,
}

struct ReadState {
    floor: SignedCurrentArtifactHeadV1,
    withdrawal: Option<(Digest32, DatasetWithdrawalRegistry)>,
    withdrawal_floor_directory: Option<DirectoryPin>,
    observed_at: u64,
    fenced: bool,
}

/// This type neither opens the original writer fence nor supplies publication,
/// selection, signing or activation rights. Every use rereads original files.
pub struct LearningArtifactReadViewV1 {
    root: PathBuf,
    consumer_uid: u32,
    directories: Vec<DirectoryPin>,
    verifier: ArtifactOwnerVerifierV1,
    state: Mutex<ReadState>,
}

impl LearningArtifactReadViewV1 {
    pub fn open_original(
        root: PathBuf,
        consumer_uid: u32,
        trust: ArtifactOwnerTrustV1,
        retained_floor: SignedCurrentArtifactHeadV1,
        now: u64,
    ) -> Result<Self, ArtifactOwnerHostError> {
        if !root.is_absolute() || fs::canonicalize(&root)? != root {
            return Err(ArtifactOwnerHostError::PathBoundary);
        }
        let directories = ["", "heads", "transactions", "registries", "writer"]
            .into_iter()
            .map(|relative| directory(&root, relative, consumer_uid))
            .collect::<Result<Vec<_>, _>>()?;
        let withdrawal_floor_directory =
            match directory(&root, DURABLE_WITHDRAWAL_FLOOR_DIRECTORY, consumer_uid) {
                Ok(pin) => Some(pin),
                Err(ArtifactOwnerHostError::Io(std::io::ErrorKind::NotFound)) => None,
                Err(error) => return Err(error),
            };
        let reader = Self {
            root,
            consumer_uid,
            directories,
            verifier: ArtifactOwnerVerifierV1::new(trust)?,
            state: Mutex::new(ReadState {
                floor: retained_floor,
                withdrawal: None,
                withdrawal_floor_directory,
                observed_at: now,
                fenced: false,
            }),
        };
        reader.read_original_registry(now)?;
        Ok(reader)
    }

    pub fn consumer_uid(&self) -> u32 {
        self.consumer_uid
    }

    pub fn trust_digest(&self) -> Digest32 {
        self.verifier.trust_digest()
    }

    /// Supply an independently retained floor, then read the actual durable
    /// frontier published by the same original writer. Missing is an error.
    pub fn with_original_withdrawal_floor(
        self,
        binding: Digest32,
        floor: DatasetWithdrawalRegistry,
    ) -> Result<Self, ArtifactOwnerHostError> {
        if binding.is_zero()
            || floor.scope_digest() != Some(self.verifier.trust.withdrawal_scope_digest)
        {
            return Err(ArtifactOwnerHostError::CurrentHeadContext);
        }
        {
            let mut state = self
                .state
                .try_lock()
                .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
            if state.fenced || state.withdrawal.is_some() {
                return Err(ArtifactOwnerHostError::Indeterminate);
            }
            state.withdrawal = Some((binding, floor));
        }
        self.read_original_withdrawals()?;
        Ok(self)
    }

    pub fn read_original_registry(
        &self,
        now: u64,
    ) -> Result<VerifiedCurrentRegistryViewV1, ArtifactOwnerHostError> {
        let mut state = self
            .state
            .try_lock()
            .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
        if state.fenced || now < state.observed_at {
            return Err(ArtifactOwnerHostError::Indeterminate);
        }
        state.fenced = true;
        self.require_directories()?;
        let view = current_reader::ArtifactOwnerStoreReader {
            root: &self.root,
            verifier: &self.verifier,
            required_current_head: Some(&state.floor),
            maximum_directory_entries: MAX_HEAD_RECORDS,
        };
        if !recovery_view::recovery_required_operations(&self.root, MAX_HEAD_RECORDS)?.is_empty() {
            return Err(ArtifactOwnerHostError::Indeterminate);
        }
        let (registry, before) = view.current_registry_view(now)?;
        let after = view
            .discover_current_head(now)?
            .ok_or(ArtifactOwnerHostError::CurrentHeadContext)?;
        if before.signed != after.signed
            || !recovery_view::recovery_required_operations(&self.root, MAX_HEAD_RECORDS)?
                .is_empty()
        {
            return Err(ArtifactOwnerHostError::Indeterminate);
        }
        self.require_directories()?;
        state.floor = after.signed;
        state.observed_at = now;
        state.fenced = false;
        Ok(registry)
    }

    pub fn read_original_withdrawals(
        &self,
    ) -> Result<DatasetWithdrawalRegistry, ArtifactOwnerHostError> {
        let mut state = self
            .state
            .try_lock()
            .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
        if state.fenced {
            return Err(ArtifactOwnerHostError::Indeterminate);
        }
        state.fenced = true;
        self.require_directories()?;
        let (binding, floor) = state
            .withdrawal
            .as_ref()
            .ok_or(ArtifactOwnerHostError::CurrentHeadContext)?;
        let current = withdrawal_frontier::read_original(&self.root, *binding)?;
        withdrawal_frontier::require_extension(floor, &current)?;
        // The current owner uses an append-only floor. Compatibility stores
        // may have none; an observed floor cannot later disappear or change
        // identity and silently become compatibility mode.
        let floor_directory = match directory(
            &self.root,
            DURABLE_WITHDRAWAL_FLOOR_DIRECTORY,
            self.consumer_uid,
        ) {
            Ok(pin) => Some(pin),
            Err(ArtifactOwnerHostError::Io(std::io::ErrorKind::NotFound)) => None,
            Err(error) => return Err(error),
        };
        if let Some(retained) = &state.withdrawal_floor_directory
            && floor_directory.as_ref() != Some(retained)
        {
            return Err(ArtifactOwnerHostError::PathBoundary);
        }
        if let Some(pin) = &floor_directory {
            let expected = DurableWithdrawalFloor::new(
                &self.root,
                &self.verifier.trust.registry_id,
                self.verifier.trust.withdrawal_scope_digest,
                *binding,
            )
            .expected(&current)?;
            let path = self.root.join(DURABLE_WITHDRAWAL_FLOOR_DIRECTORY);
            let mut names = fs::read_dir(&path)?
                .take(expected.len().saturating_add(/*rhs*/ 1))
                .map(|entry| entry.map(|entry| entry.file_name()))
                .collect::<std::io::Result<Vec<_>>>()?;
            names.sort();
            if names.len() != expected.len() {
                return Err(ArtifactOwnerHostError::CurrentHeadRollback);
            }
            let limit = WITHDRAWAL_FLOOR_RECORD_BYTES
                .try_into()
                .map_err(|_| ArtifactOwnerHostError::Capacity)?;
            for (sequence, (name, bytes)) in names.iter().zip(&expected).enumerate() {
                if name != &std::ffi::OsString::from(format!("{sequence:04}.v1"))
                    || read_small_record(&path.join(name), limit)?.as_slice() != bytes.as_slice()
                {
                    return Err(ArtifactOwnerHostError::CurrentHeadRollback);
                }
            }
            if directory(
                &self.root,
                DURABLE_WITHDRAWAL_FLOOR_DIRECTORY,
                self.consumer_uid,
            )? != *pin
            {
                return Err(ArtifactOwnerHostError::PathBoundary);
            }
            // The writer fences before advancing the floor. Recheck its actual
            // publication after reading the independent complete floor.
            if withdrawal_frontier::read_original(&self.root, *binding)?.snapshot()
                != current.snapshot()
            {
                return Err(ArtifactOwnerHostError::Indeterminate);
            }
        }
        self.require_directories()?;
        state.withdrawal = Some((*binding, current.clone()));
        state.withdrawal_floor_directory = floor_directory;
        state.fenced = false;
        Ok(current)
    }

    fn require_directories(&self) -> Result<(), ArtifactOwnerHostError> {
        for pin in &self.directories {
            if &directory(&self.root, pin.relative, self.consumer_uid)? != pin {
                return Err(ArtifactOwnerHostError::PathBoundary);
            }
        }
        Ok(())
    }
}

fn directory(
    root: &Path,
    relative: &'static str,
    consumer_uid: u32,
) -> Result<DirectoryPin, ArtifactOwnerHostError> {
    let metadata = fs::symlink_metadata(root.join(relative))?;
    if !metadata.is_dir()
        || metadata.file_type().is_symlink()
        || metadata.uid() != consumer_uid
        || metadata.mode() & 0o022 != 0
    {
        return Err(ArtifactOwnerHostError::PathBoundary);
    }
    Ok(DirectoryPin {
        relative,
        device: metadata.dev(),
        inode: metadata.ino(),
        uid: metadata.uid(),
        mode: metadata.mode(),
    })
}
