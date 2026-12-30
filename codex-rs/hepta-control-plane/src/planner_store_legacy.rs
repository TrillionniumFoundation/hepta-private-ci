//! Explicit import of old planner.state files into the signed planner store.

use std::collections::BTreeMap;
use std::path::Path;

use codex_hepta_types::Digest32;

use crate::PlannerCheckpointV1;
use crate::PlannerDecisionEnvelopeV1;
use crate::PlannerJournalKindV1;
use crate::PlannerJournalV1;
use crate::SignedPlannerCheckpointV1;
#[cfg(unix)]
use crate::planner_legacy_state::LegacyPlannerStateError;
#[cfg(unix)]
use crate::planner_legacy_state::LegacyPlannerStateSchema;
#[cfg(unix)]
use crate::planner_legacy_state::lock_legacy_state;
#[cfg(unix)]
use crate::planner_legacy_state::open_legacy_directory;
#[cfg(unix)]
use crate::planner_legacy_state::read_legacy_state;

use super::PlannerStoreError;
use super::PlannerStoreV1;
use super::RecordKind;
use super::codec;
use super::replay;

/// Import observation: the signed checkpoint authenticates the destination
/// journal, while the source fields identify the unchanged legacy input bytes.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PlannerLegacyImportReceiptV1 {
    pub source_schema_version: u8,
    pub source_digest: Digest32,
    pub journal_digest: Digest32,
    pub checkpoint: SignedPlannerCheckpointV1,
}

impl PlannerStoreV1 {
    /// Import only the explicitly selected old planner.state under its existing
    /// writer lock. The old files remain unchanged on success and on failure.
    /// Existing identical imports are observations, never a replay of selection.
    #[cfg(unix)]
    pub fn migrate_legacy_state(
        &mut self,
        source_directory: &Path,
        recovery_floor: &[Digest32],
        bodies: &BTreeMap<Digest32, PlannerDecisionEnvelopeV1>,
    ) -> Result<PlannerLegacyImportReceiptV1, PlannerStoreError> {
        self.ensure_current()?;
        let directory = open_legacy_directory(source_directory).map_err(import_error)?;
        let _legacy_lock = lock_legacy_state(&directory).map_err(import_error)?;
        let legacy = read_legacy_state(&directory, recovery_floor).map_err(import_error)?;
        self.ensure_current()?;
        let journal_bytes = legacy.journal.export_bytes();
        let journal_digest = Digest32::of_bytes(&journal_bytes);
        let already_imported = self.entries.first().is_some_and(|entry| {
            entry.kind == RecordKind::LegacySourceArchive
                && entry.target == journal_digest
                && entry.body == journal_bytes
        });
        let checkpoint = if already_imported {
            self.checkpoint.clone()
        } else {
            self.migrate_reference_journal(&legacy.journal, bodies)?
        };
        Ok(PlannerLegacyImportReceiptV1 {
            source_schema_version: match legacy.schema {
                LegacyPlannerStateSchema::V1 => 1,
                LegacyPlannerStateSchema::V2 => 2,
            },
            source_digest: Digest32::of_bytes(&legacy.original_bytes),
            journal_digest,
            checkpoint,
        })
    }

    /// Legacy file import is unavailable without the Unix owner-private reader.
    /// Preserve the current-owner check before refusing any source access.
    #[cfg(not(unix))]
    pub fn migrate_legacy_state(
        &mut self,
        _source_directory: &Path,
        _recovery_floor: &[Digest32],
        _bodies: &BTreeMap<Digest32, PlannerDecisionEnvelopeV1>,
    ) -> Result<PlannerLegacyImportReceiptV1, PlannerStoreError> {
        self.ensure_current()?;
        Err(PlannerStoreError::UnsafePermissions)
    }

    /// Import the old digest-only reference without fabricating missing bodies.
    /// Its original bytes are retained verbatim; every decision requires a
    /// supplied, previously validated complete envelope. Publication is one CAS.
    pub fn migrate_reference_journal(
        &mut self,
        journal: &PlannerJournalV1,
        bodies: &BTreeMap<Digest32, PlannerDecisionEnvelopeV1>,
    ) -> Result<SignedPlannerCheckpointV1, PlannerStoreError> {
        self.ensure_current()?;
        if !self.entries.is_empty() {
            return Err(PlannerStoreError::InvalidTransition);
        }
        let source = journal.export_bytes();
        PlannerJournalV1::reopen(&source).map_err(|_| PlannerStoreError::Corrupt)?;
        let source_digest = Digest32::of_bytes(&source);
        let mut records = vec![(
            RecordKind::LegacySourceArchive,
            source_digest,
            source_digest,
            source,
        )];
        for record in journal.entries() {
            match record.kind {
                PlannerJournalKindV1::Snapshot => (), // Retained inside the complete source archive.
                PlannerJournalKindV1::Decision => {
                    let body = bodies
                        .get(&record.payload_digest)
                        .ok_or(PlannerStoreError::MissingDecisionBody)?;
                    if body.receipt_digest() != record.payload_digest {
                        return Err(PlannerStoreError::IdentityConflict);
                    }
                    records.push((
                        RecordKind::Decision,
                        record.identity_digest,
                        record.payload_digest,
                        body.canonical_bytes().to_vec(),
                    ));
                }
                PlannerJournalKindV1::OperationResult => records.push((
                    RecordKind::OperationResult,
                    record.identity_digest,
                    record.payload_digest,
                    Vec::new(),
                )),
                PlannerJournalKindV1::SelectedPlan => records.push((
                    RecordKind::SelectedPlan,
                    record.identity_digest,
                    record.payload_digest,
                    Vec::new(),
                )),
                PlannerJournalKindV1::Revocation => records.push((
                    RecordKind::Revocation,
                    record.identity_digest,
                    record.payload_digest,
                    Vec::new(),
                )),
            }
        }
        if records.len() > self.options.maximum_records {
            return Err(PlannerStoreError::LimitExceeded);
        }
        let mut entries = Vec::new();
        let mut predecessor = self.checkpoint.checkpoint.head_digest;
        for (kind, identity, target, body) in records {
            let sequence = entries.len() as u64 + 1;
            let entry = codec::make_entry(
                self.checkpoint.checkpoint.store_id,
                sequence,
                kind,
                identity,
                target,
                predecessor,
                body,
            )?;
            predecessor = entry.digest;
            entries.push(entry);
        }
        if replay(&entries)?.selected != journal.selected_plan_digest() {
            return Err(PlannerStoreError::InvalidTransition);
        }
        let bytes = self.flat_bytes(&entries)?;
        self.files
            .check_capacity(&self.options, bytes.len(), /*new_segment*/ false)?;
        if let Err(error) = self.files.replace_active(&bytes) {
            self.poisoned = true;
            return Err(error);
        }
        let next = PlannerCheckpointV1 {
            store_id: self.checkpoint.checkpoint.store_id,
            sequence: entries.len() as u64,
            head_digest: predecessor,
            retired: false,
        };
        let signed = self.publish_checkpoint(next)?;
        self.entries = entries;
        self.checkpoint = signed.clone();
        Ok(signed)
    }
}

#[cfg(unix)]
fn import_error(error: LegacyPlannerStateError) -> PlannerStoreError {
    match error {
        LegacyPlannerStateError::Unavailable => {
            std::io::Error::other("legacy planner state unavailable").into()
        }
        LegacyPlannerStateError::UnsafeStateDirectory => PlannerStoreError::UnsafePermissions,
        LegacyPlannerStateError::MissingState => {
            std::io::Error::new(std::io::ErrorKind::NotFound, "legacy planner.state missing").into()
        }
        LegacyPlannerStateError::MissingLock => {
            std::io::Error::new(std::io::ErrorKind::NotFound, "legacy planner.lock missing").into()
        }
        LegacyPlannerStateError::StateLocked => PlannerStoreError::Locked,
        LegacyPlannerStateError::UnsupportedSchema => PlannerStoreError::UnsupportedSchema,
        LegacyPlannerStateError::LimitExceeded => PlannerStoreError::LimitExceeded,
        LegacyPlannerStateError::RevocationRegression => PlannerStoreError::Rollback,
        LegacyPlannerStateError::CorruptState
        | LegacyPlannerStateError::ChangedDuringRead
        | LegacyPlannerStateError::Journal(_) => PlannerStoreError::Corrupt,
    }
}
