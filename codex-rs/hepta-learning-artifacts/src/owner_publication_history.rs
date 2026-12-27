//! Original-owner publication history reservation namespace.
//! Empty operation directories and the sole interrupted temporary name remain
//! charged without becoming publication state or current authority.

use std::collections::BTreeMap;
use std::fs;
use std::path::PathBuf;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::ArtifactOwnerHostError as Error;
use super::LearningArtifactOwnerHost;
use super::parse_digest;

const MAX_PUBLICATION_HISTORY_BYTES_V1: usize = 16 * 1024 * 1024;
const HISTORY_DIRECTORY: &str = "publication-history";
const HISTORY_FILE: &str = "material.hrt";
const PENDING_FILE: &str = ".publication.pending";

pub(super) type HistoryReservation = (AgentId, Sha256Digest, PathBuf);

pub(super) fn operation_digest(operation: &StableId) -> Digest32 {
    Digest32::of_bytes(operation.as_str().as_bytes())
}

impl LearningArtifactOwnerHost {
    /// Every operation directory reserves a slot, including an empty directory
    /// or one containing only interrupted .pending files. No checkpoint is
    /// synthesized from a reservation and no pending file is lookup input.
    pub(super) fn history_reservations(
        &self,
    ) -> Result<BTreeMap<Digest32, HistoryReservation>, Error> {
        let root = self.root.join(HISTORY_DIRECTORY);
        match fs::symlink_metadata(&root) {
            Ok(metadata) if metadata.is_dir() && !metadata.file_type().is_symlink() => {}
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                return Ok(BTreeMap::new());
            }
            Ok(_) => return Err(Error::PathBoundary),
            Err(error) => return Err(error.into()),
        }
        let mut reservations = BTreeMap::new();
        for entry in fs::read_dir(root)? {
            let entry = entry?;
            let metadata = fs::symlink_metadata(entry.path())?;
            if !metadata.is_dir() || metadata.file_type().is_symlink() {
                return Err(Error::PathBoundary);
            }
            let name = entry.file_name();
            let fields = name.to_str().ok_or(Error::PathBoundary)?
                .split("--").collect::<Vec<_>>();
            if fields.len() != 3 {
                return Err(Error::PathBoundary);
            }
            let operation = parse_digest(fields[0])?;
            let agent_id = AgentId::parse(fields[1]).map_err(|_| Error::PathBoundary)?;
            let policy_id = Sha256Digest::parse(fields[2]).map_err(|_| Error::PathBoundary)?;
            if format!("{operation}--{}--{}", agent_id.as_str(), policy_id.as_str())
                != name.to_str().ok_or(Error::PathBoundary)?
            {
                return Err(Error::PathBoundary);
            }
            orphan_staging(&entry.path())?;
            if reservations.insert(operation, (agent_id, policy_id, entry.path())).is_some() {
                return Err(Error::IdentityConflict);
            }
            if reservations.len() > crate::MAX_DURABLE_ARTIFACT_RECORDS {
                return Err(Error::Capacity);
            }
        }
        Ok(reservations)
    }

}

fn orphan_staging(directory: &std::path::Path) -> Result<Option<PathBuf>, Error> {
    let mut pending = None;
    for entry in fs::read_dir(directory)? {
        let entry = entry?;
        let name = entry.file_name();
        let name = name.to_str().ok_or(Error::PathBoundary)?;
        let metadata = fs::symlink_metadata(entry.path())?;
        if !metadata.is_file() || metadata.file_type().is_symlink()
            || metadata.len() > MAX_PUBLICATION_HISTORY_BYTES_V1 as u64
        {
            return Err(Error::PathBoundary);
        }
        if name == HISTORY_FILE {
            if metadata.len() == 0 {
                return Err(Error::Capacity);
            }
        } else if name == PENDING_FILE {
            pending = Some(entry.path());
        } else {
            return Err(Error::PathBoundary);
        }
    }
    Ok(pending)
}

