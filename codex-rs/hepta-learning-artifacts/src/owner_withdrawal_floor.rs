//! Local, monotonic floors for host-authenticated source withdrawal frontiers.
//!
//! The owner retains immutable exact prefix heads and a durable current pointer.
//! It neither authenticates source notices nor reconstructs missing records.
//! The host supplies complete matching history on restart and independently
//! retains its source floor against coordinated rollback of local floor state.

use std::fs;
use std::io::ErrorKind;
use std::path::Path;

use codex_hepta_types::Digest32;

use super::ArtifactOwnerHostError;
use super::LearningArtifactOwnerHost;
use super::open_small_record;
use super::sync_owner_directory;
use super::verify_owner_file;
use super::write_create_only_or_exact;
use crate::DatasetWithdrawalRegistry;
use crate::DatasetWithdrawalRegistrySnapshotV1;
use crate::MAX_DURABLE_ARTIFACT_RECORDS;
use crate::storage::resolve_beneath_trusted_root;

const CURRENT: &str = "writer/WITHDRAWAL-FRONTIER.v1";
const FLOOR_PREFIX: &str = "withdrawal-frontier-v1-";
const PENDING_PREFIX: &str = ".withdrawal-frontier-current-v1-";
const MAX_FLOOR_BYTES: usize = 4096;

impl LearningArtifactOwnerHost {
    pub(crate) fn retain_withdrawal_frontier(
        &self,
        frontier: &DatasetWithdrawalRegistry,
        binding: Digest32,
    ) -> Result<(), ArtifactOwnerHostError> {
        if binding.is_zero()
            || frontier.scope_digest() != Some(self.verifier.trust.withdrawal_scope_digest)
        {
            return Err(ArtifactOwnerHostError::CurrentHeadContext);
        }
        let current_path = resolve_beneath_trusted_root(&self.root, Path::new(CURRENT))?;
        let writer = current_path
            .parent()
            .ok_or(ArtifactOwnerHostError::PathBoundary)?;
        let prefix = format!(
            "HEPTA-ARTIFACT-WITHDRAWAL-FRONTIER-V1\n{}\n{}\n{binding}\n",
            self.verifier.trust.registry_id, self.verifier.trust.withdrawal_scope_digest,
        );
        let current = match read_floor_record(&current_path) {
            Ok(bytes) => Some(bytes),
            Err(ArtifactOwnerHostError::Io(ErrorKind::NotFound)) => None,
            Err(error) => return Err(error),
        };
        // Replay all notices, sequence/predecessor fields and chain digests.
        // An equal record count or an opaque final digest is not sufficient.
        let replayed = DatasetWithdrawalRegistry::from_snapshot(frontier.snapshot())
            .map_err(|_| ArtifactOwnerHostError::IdentityConflict)?;
        let snapshot = replayed.snapshot();
        if snapshot.records().len() > MAX_DURABLE_ARTIFACT_RECORDS {
            return Err(ArtifactOwnerHostError::Capacity);
        }
        let genesis = DatasetWithdrawalRegistry::new_scoped(
            replayed
                .scope()
                .ok_or(ArtifactOwnerHostError::CurrentHeadContext)?
                .clone(),
        )
        .head_digest();
        let current_name = current
            .as_deref()
            .map(|bytes| {
                let (count, head) = checked_prefix_record(&prefix, bytes, &snapshot, genesis)?;
                Ok::<_, ArtifactOwnerHostError>(format!("{FLOOR_PREFIX}{count:08}-{head}.floor"))
            })
            .transpose()?;
        let mut referenced_floor_found = false;
        let mut observed = 0usize;
        let mut pending_record = None;
        for (index, entry) in fs::read_dir(writer)?.enumerate() {
            // At most one floor per logical source prefix, plus CURRENT, its
            // pending replacement, owner.lock and the existing drain record.
            if index >= MAX_DURABLE_ARTIFACT_RECORDS + 5 {
                return Err(ArtifactOwnerHostError::Capacity);
            }
            let entry = entry?;
            let file_name = entry.file_name();
            let name = file_name
                .to_str()
                .ok_or(ArtifactOwnerHostError::PathBoundary)?;
            if name.starts_with(PENDING_PREFIX) {
                let bytes = read_floor_record(&entry.path())?;
                let (count, head) = checked_prefix_record(&prefix, &bytes, &snapshot, genesis)?;
                if pending_record.is_some()
                    || count != snapshot.records().len()
                    || head != replayed.head_digest()
                    || name != format!("{PENDING_PREFIX}{head}.next")
                {
                    return Err(ArtifactOwnerHostError::IdentityConflict);
                }
                pending_record = Some(bytes);
                continue;
            }
            if !name.starts_with(FLOOR_PREFIX) {
                continue;
            }
            let bytes = read_floor_record(&entry.path())?;
            let (count, head) = checked_prefix_record(&prefix, &bytes, &snapshot, genesis)?;
            let expected_name = format!("{FLOOR_PREFIX}{count:08}-{head}.floor");
            if name != expected_name {
                return Err(ArtifactOwnerHostError::IdentityConflict);
            }
            referenced_floor_found |= current_name.as_deref() == Some(name);
            observed += 1;
        }
        // Preserve an interrupted bootstrap and any lost pointer or referenced
        // floor as uncertainty. Never rebuild them from a newly supplied prefix.
        if current.is_none() && observed != 0
            || current.is_some() && !referenced_floor_found
            || current.is_none() && pending_record.is_some()
        {
            return Err(ArtifactOwnerHostError::CheckpointMissing);
        }
        let count = snapshot.records().len();
        let head = replayed.head_digest();
        let relative = format!("writer/{FLOOR_PREFIX}{count:08}-{head}.floor");
        let path = resolve_beneath_trusted_root(&self.root, Path::new(&relative))?;
        let floor = format!("{prefix}{count}\n{head}\n");
        if floor.len() > MAX_FLOOR_BYTES {
            return Err(ArtifactOwnerHostError::Capacity);
        }
        if let Some(pending) = &pending_record
            && (pending.as_slice() != floor.as_bytes()
                || read_floor_record(&path)? != pending.as_slice())
        {
            return Err(ArtifactOwnerHostError::IdentityConflict);
        }
        write_create_only_or_exact(&path, floor.as_bytes())?;
        match current {
            None => write_create_only_or_exact(&current_path, floor.as_bytes()),
            Some(previous) if previous == floor.as_bytes() && pending_record.is_none() => {
                write_create_only_or_exact(&current_path, floor.as_bytes())
            }
            Some(previous) => {
                let pending = format!("writer/{PENDING_PREFIX}{head}.next");
                let pending = resolve_beneath_trusted_root(&self.root, Path::new(&pending))?;
                write_create_only_or_exact(&pending, floor.as_bytes())?;
                if read_floor_record(&current_path)? != previous {
                    return Err(ArtifactOwnerHostError::IdentityConflict);
                }
                fs::rename(&pending, &current_path)?;
                sync_owner_directory(writer)?;
                if read_floor_record(&current_path)? != floor.as_bytes() {
                    return Err(ArtifactOwnerHostError::IdentityConflict);
                }
                Ok(())
            }
        }
    }
}

fn read_floor_record(path: &Path) -> Result<Vec<u8>, ArtifactOwnerHostError> {
    let (file, bytes) = open_small_record(path, MAX_FLOOR_BYTES)?;
    verify_owner_file(&file, path)?;
    Ok(bytes)
}

fn checked_prefix_record(
    prefix: &str,
    bytes: &[u8],
    snapshot: &DatasetWithdrawalRegistrySnapshotV1,
    genesis: Digest32,
) -> Result<(usize, Digest32), ArtifactOwnerHostError> {
    let tail = std::str::from_utf8(bytes)
        .ok()
        .and_then(|text| text.strip_prefix(prefix))
        .ok_or(ArtifactOwnerHostError::IdentityConflict)?;
    let (count, _) = tail
        .split_once('\n')
        .ok_or(ArtifactOwnerHostError::IdentityConflict)?;
    let count = count
        .parse::<usize>()
        .map_err(|_| ArtifactOwnerHostError::IdentityConflict)?;
    if count > snapshot.records().len() {
        return Err(ArtifactOwnerHostError::IdentityConflict);
    }
    let head = if count == 0 {
        genesis
    } else {
        snapshot.records()[count - 1].chain_digest
    };
    if bytes != format!("{prefix}{count}\n{head}\n").as_bytes() {
        return Err(ArtifactOwnerHostError::IdentityConflict);
    }
    Ok((count, head))
}
