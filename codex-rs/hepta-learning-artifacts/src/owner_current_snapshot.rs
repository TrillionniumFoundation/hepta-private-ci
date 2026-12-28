//! Read-only transfer of the exact file verified against an existing CURRENT.
//! This capability neither owns the writer fence nor keeps authorization live.

use std::fmt;
use std::fs::File;
use std::io::Seek;

use crate::LearningArtifactOwnerHost;
use crate::VerifiedCurrentRegistryViewV1;
use crate::read_registry_snapshot;

use super::ArtifactOwnerCurrentReaderV1;
use super::ArtifactOwnerHostError;
use super::ArtifactOwnerStoreReader;
use super::open_owner_file;

/// The current view and the same opened file used to verify its exact snapshot.
///
/// Only an existing owner or independently anchored reader can construct this
/// value. It is a point-in-time observation, not a writer lease, Replay grant,
/// adoption token or a lock across later asynchronous work. The ordinary loader
/// must still obtain CURRENT and Replay permission at its own use boundary.
pub struct VerifiedCurrentRegistrySnapshotV1 {
    view: VerifiedCurrentRegistryViewV1,
    snapshot: File,
}

impl VerifiedCurrentRegistrySnapshotV1 {
    pub fn view(&self) -> &VerifiedCurrentRegistryViewV1 {
        &self.view
    }

    /// Transfer the original read-only file without reopening its pathname.
    /// The file is rewound; its content is checked again by the ordinary loader.
    pub fn into_parts(self) -> (VerifiedCurrentRegistryViewV1, File) {
        (self.view, self.snapshot)
    }
}

impl fmt::Debug for VerifiedCurrentRegistrySnapshotV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("VerifiedCurrentRegistrySnapshotV1")
            .field("view", &self.view)
            .finish_non_exhaustive()
    }
}

impl ArtifactOwnerCurrentReaderV1 {
    /// Read an exact snapshot under this reader's independent current-head floor.
    /// No files are created and no writer fence or writer lease is acquired.
    pub fn current_registry_snapshot(
        &self,
        now: u64,
    ) -> Result<VerifiedCurrentRegistrySnapshotV1, ArtifactOwnerHostError> {
        read_current_snapshot(&self.store_reader(), now)
    }
}

impl LearningArtifactOwnerHost {
    /// Read the existing owner's exact snapshot while retaining its writer fence.
    /// The returned file does not retain or transfer that fence after owner drop.
    pub fn current_registry_snapshot(
        &self,
        now: u64,
    ) -> Result<VerifiedCurrentRegistrySnapshotV1, ArtifactOwnerHostError> {
        read_current_snapshot(&self.store_reader(), now)
    }
}

fn read_current_snapshot(
    store: &ArtifactOwnerStoreReader<'_>,
    now: u64,
) -> Result<VerifiedCurrentRegistrySnapshotV1, ArtifactOwnerHostError> {
    for _ in 0..2 {
        let current = store
            .discover_current_head(now)?
            .ok_or(ArtifactOwnerHostError::CurrentHeadContext)?;
        let receipt = store.current_registry_receipt(&current)?;
        let path = store.registry_snapshot_path(receipt);
        let mut snapshot = open_owner_file(&path)?;
        // The clone shares this open file description, not another path lookup.
        // The ordinary reader retains its existing length, digest and lock checks.
        let registry = read_registry_snapshot(snapshot.try_clone()?, receipt)?;
        if registry.snapshot().head_digest != current.signed.witness.head_digest {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict);
        }
        snapshot.rewind()?;
        super::super::verify_owner_file(&snapshot, &path)?;
        if store.discover_current_head(now)?.as_ref() != Some(&current) {
            continue;
        }
        let view = VerifiedCurrentRegistryViewV1::new(
            receipt,
            registry,
            current.witness_digest,
            current.trust_digest,
            current.signed,
        );
        return Ok(VerifiedCurrentRegistrySnapshotV1 { view, snapshot });
    }
    Err(ArtifactOwnerHostError::CurrentHeadConflict)
}
