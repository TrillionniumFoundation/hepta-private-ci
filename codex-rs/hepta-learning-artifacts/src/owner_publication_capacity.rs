//! Shared operation accounting for the existing artifact owner.
//! Registry events retain their original charge. Only an exact publication
//! Register event and its checkpoint/history operation share the same slot.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::fs;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::ArtifactOwnerHostError as Error;
use super::ArtifactOwnerPublicationCheckpointV1;
use super::LearningArtifactOwnerHost;
use super::MAX_HEAD_RECORDS;
use super::MAX_SMALL_RECORD_BYTES;
use super::decode_checkpoint;
use super::publication_history::operation_digest;
use super::read_small_record;
use crate::ArtifactEvent;
use crate::ArtifactRegistry;
use crate::MAX_DURABLE_ARTIFACT_RECORDS;

pub(super) struct PublicationInventory {
    pub(super) checkpoints: Vec<ArtifactOwnerPublicationCheckpointV1>,
    reserved_operations: BTreeSet<Digest32>,
}

impl LearningArtifactOwnerHost {
    /// The original recovery enumeration, before its terminal-phase filter.
    /// History reservations augment accounting, never transaction state.
    pub(super) fn publication_inventory(&self) -> Result<PublicationInventory, Error> {
        let mut operations = BTreeSet::new();
        let mut reserved_operations = BTreeSet::new();
        let entries = fs::read_dir(self.root.join("transactions"))?
            .take(MAX_HEAD_RECORDS * 5 + 1)
            .collect::<Result<Vec<_>, _>>()?;
        if entries.len() > MAX_HEAD_RECORDS * 5 {
            return Err(Error::Capacity);
        }
        for entry in entries {
            let path = entry.path();
            let metadata = fs::symlink_metadata(&path)?;
            if metadata.file_type().is_symlink() || !metadata.is_file() {
                return Err(Error::CheckpointMismatch);
            }
            if matches!(
                path.extension().and_then(|value| value.to_str()),
                Some(
                    "pft-contract-v1"
                        | "retired"
                        | "current-closed"
                        | "current-withdrawn"
                        | "retiring"
                )
            ) {
                let stem = path
                    .file_stem()
                    .and_then(|value| value.to_str())
                    .ok_or(Error::PathBoundary)?;
                let operation = super::parse_digest(stem)?;
                if operation.to_string() != stem {
                    return Err(Error::CheckpointMismatch);
                }
                // Auxiliary records reserve their canonical operation slot.
                // Their producing path still validates their full contract;
                // inventory recognition never grants publication authority.
                reserved_operations.insert(operation);
                if reserved_operations.len() > MAX_DURABLE_ARTIFACT_RECORDS {
                    return Err(Error::Capacity);
                }
                continue;
            }
            if path.extension().and_then(|value| value.to_str()) != Some("checkpoint") {
                return Err(Error::CheckpointMismatch);
            }
            let checkpoint = decode_checkpoint(&read_small_record(&path, MAX_SMALL_RECORD_BYTES)?)?;
            if path != self.checkpoint_path(&checkpoint.operation_id, checkpoint.phase) {
                return Err(Error::CheckpointMismatch);
            }
            operations.insert(checkpoint.operation_id);
            if operations.len() > MAX_DURABLE_ARTIFACT_RECORDS {
                return Err(Error::Capacity);
            }
        }
        let mut checkpoints = Vec::with_capacity(operations.len());
        for operation in operations {
            checkpoints.push(
                self.recover_publication(&operation)?
                    .ok_or(Error::CheckpointMissing)?
                    .checkpoint,
            );
        }
        reserved_operations.extend(self.history_reservations()?.into_keys());
        Ok(PublicationInventory {
            checkpoints,
            reserved_operations,
        })
    }

    /// Check the union before creating an operation directory or a checkpoint,
    /// under this host's one exclusive writer fence. A retry adds no new slot.
    pub(crate) fn require_publication_capacity(
        &self,
        registry: &ArtifactRegistry,
        incoming: Option<&StableId>,
    ) -> Result<(), Error> {
        let inventory = self.publication_inventory()?;
        let mut operations = inventory.reserved_operations;
        let mut publication_events = BTreeMap::new();
        for checkpoint in inventory.checkpoints {
            let operation = operation_digest(&checkpoint.operation_id);
            operations.insert(operation);
            let event = format!("artifact-publication:{}", checkpoint.intent_digest);
            if let Some(previous) = publication_events.insert(event, operation)
                && previous != operation
            {
                return Err(Error::IdentityConflict);
            }
        }
        if let Some(operation) = incoming {
            operations.insert(operation_digest(operation));
        }
        let mut matched = BTreeSet::new();
        for record in registry.records() {
            if let ArtifactEvent::Register { event_id, .. } = &record.event
                && let Some(operation) = publication_events.get(event_id.as_str())
                && !matched.insert(*operation)
            {
                return Err(Error::IdentityConflict);
            }
        }
        let occupied = registry
            .records()
            .len()
            .checked_add(operations.len())
            .and_then(|count| count.checked_sub(matched.len()))
            .ok_or(Error::Capacity)?;
        if occupied > MAX_DURABLE_ARTIFACT_RECORDS {
            return Err(Error::Capacity);
        }
        Ok(())
    }
}
