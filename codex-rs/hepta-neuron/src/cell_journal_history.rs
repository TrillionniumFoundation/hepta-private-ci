//! Bounded historical reads from the original locked Cell journal.
//! Replay verifies existing numerical transitions without invoking a model or
//! repairing the journal. Historical state is not current training permission.

use std::collections::BTreeMap;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::CellOwnerJournalV1;
use super::HEADER_BYTES;
use super::MAX_JOURNAL_BYTES;
use super::initial_owner;
use super::next_anchor;
use crate::AnchorWitnessStore;
use crate::CellDecisionReceiptV1;
use crate::CellExecutionError;
use crate::CellInferenceAdmissionV1;
use crate::CellOwnerSnapshotV1;
use crate::CellScopeV1;
use crate::CellStateOwnerV1;
use crate::JournalAnchor;
use crate::cell_journal_codec::MAX_FRAME_BYTES;
use crate::cell_journal_codec::apply_record;
use crate::cell_journal_codec::encode_admission;

const MAX_QUERIES: usize = 64;
// Sum of commit payloads, requested admission bytes and checkpoint encodings.
// This is a source-material limit, not a measurement of heap or wire bytes.
const MAX_OUTPUT_MATERIAL_BYTES: usize = 1024 * 1024;

enum ReadFailure {
    Storage(CellExecutionError),
    Query(CellExecutionError),
}

impl From<CellExecutionError> for ReadFailure {
    fn from(error: CellExecutionError) -> Self {
        Self::Storage(error)
    }
}

/// Exact commit identity retained by the originating host. A later shared head
/// from another partition is not a substitute for this operation's frame anchor.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHistoricalCheckpointQueryV1 {
    pub commit_frame_anchor: JournalAnchor,
    pub scope: CellScopeV1,
    pub operation_id: StableId,
    pub semantic_request_digest: Digest32,
}

/// Original committed numerical state, including its historical frontier/epoch.
/// Public values are observations, not signatures or source-use capabilities.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHistoricalCheckpointV1 {
    pub commit_frame_anchor: JournalAnchor,
    pub partition_snapshot: CellOwnerSnapshotV1,
    pub receipt: CellDecisionReceiptV1,
}

impl CellHistoricalCheckpointV1 {
    /// Read historical numerical values; this authenticates no caller-held copy.
    pub fn activation_q24(&self) -> Option<&[i64]> {
        self.partition_snapshot
            .checkpoint
            .as_ref()
            .map(crate::SparseCheckpoint::activation_q24)
    }
}

/// The historical commit anchors and current witness observation are distinct.
/// Checkpoints follow query order; later pending work or reset does not make an
/// old checkpoint current. The witness may advance immediately after this read.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellWitnessedHistoryV1 {
    pub journal_header_digest: Digest32,
    pub observed_current_head: JournalAnchor,
    pub checkpoints: Vec<CellHistoricalCheckpointV1>,
}

/// Original frozen model request paired with the commit that consumed it.
/// The queue observation is the last persisted value before that commit;
/// historical unknown measurements remain None. This can contain sensitive
/// features and historical state. It is neither a training nor a replay grant.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHistoricalAdmissionV1 {
    pub checkpoint: CellHistoricalCheckpointV1,
    pub admission_at_commit: CellInferenceAdmissionV1,
}

/// Exact requested admissions, in query order, under one current witness read.
/// These are source observations, not authenticated caller-held training rows.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellWitnessedAdmissionHistoryV1 {
    pub journal_header_digest: Digest32,
    pub observed_current_head: JournalAnchor,
    pub admissions: Vec<CellHistoricalAdmissionV1>,
}

#[derive(Clone, Copy)]
enum HistoryMaterial {
    Checkpoints,
    Admissions,
}

struct HistoryRead {
    history: CellWitnessedHistoryV1,
    admissions: Vec<Option<CellInferenceAdmissionV1>>,
}

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W> {
    /// Reconstruct 1..=64 exact commits in one bounded scan of the owned file.
    /// All frames, including the suffix after the last requested commit, must
    /// validate through the current head. The final independent witness must
    /// equal that head. No truncate, sync, witness CAS, recovery or inference runs.
    ///
    /// Mutable borrowing serializes the file cursor; restoration is attempted on
    /// every scan exit. This API never clones the locked file description. Output
    /// is capped at 1 MiB of commit/checkpoint material, with bounded owner types.
    /// Storage/integrity/witness failures fence the in-memory owner until explicit
    /// recovery; malformed queries and output limits do not. Neither repairs files.
    pub fn witnessed_history(
        &mut self,
        queries: &[CellHistoricalCheckpointQueryV1],
    ) -> Result<CellWitnessedHistoryV1, CellExecutionError> {
        Ok(self
            .read_history(queries, HistoryMaterial::Checkpoints)?
            .history)
    }

    /// Read original model inputs only for 1..=64 explicitly identified commits.
    /// The host must already own this journal and enforce current source-use
    /// permission before sharing features or training. An old frontier or witness
    /// does not override later withdrawal, nor bind this operation to a Ledger
    /// decision or outcome. This method adds no remote access or training right.
    ///
    /// Uses the same complete read-only replay, final witness check and cursor
    /// restoration as `witnessed_history`. Its 1 MiB material limit also includes
    /// canonical admission bytes (all features) and the admission's checkpoint.
    /// No missing admission, queue measurement or model output is reconstructed
    /// by inference. Existing tag-2 admissions remain readable without migration.
    pub fn witnessed_admission_history(
        &mut self,
        queries: &[CellHistoricalCheckpointQueryV1],
    ) -> Result<CellWitnessedAdmissionHistoryV1, CellExecutionError> {
        let read = self.read_history(queries, HistoryMaterial::Admissions)?;
        let admissions = read
            .history
            .checkpoints
            .into_iter()
            .zip(read.admissions)
            .map(|(checkpoint, admission)| {
                Ok(CellHistoricalAdmissionV1 {
                    checkpoint,
                    admission_at_commit: admission
                        .ok_or(CellExecutionError::InferenceNotAdmitted)?,
                })
            })
            .collect::<Result<_, CellExecutionError>>()?;
        Ok(CellWitnessedAdmissionHistoryV1 {
            journal_header_digest: read.history.journal_header_digest,
            observed_current_head: read.history.observed_current_head,
            admissions,
        })
    }

    fn read_history(
        &mut self,
        queries: &[CellHistoricalCheckpointQueryV1],
        material: HistoryMaterial,
    ) -> Result<HistoryRead, CellExecutionError> {
        self.require_healthy()?;
        if !(1..=MAX_QUERIES).contains(&queries.len()) {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let expected_head = self.head.ok_or(CellExecutionError::OperationConflict)?;
        let mut requested = BTreeMap::new();
        for (index, query) in queries.iter().enumerate() {
            self.partition_index(&query.scope)?;
            if query.commit_frame_anchor.sequence == 0
                || query.commit_frame_anchor.sequence > expected_head.sequence
                || query.commit_frame_anchor.checkpoint_digest.is_zero()
                || query.semantic_request_digest.is_zero()
                || requested
                    .insert(query.commit_frame_anchor.sequence, (index, query))
                    .is_some()
            {
                return Err(CellExecutionError::OperationConflict);
            }
        }
        let position = match self.file.stream_position() {
            Ok(position) => position,
            Err(_) => {
                self.healthy = false;
                return Err(CellExecutionError::OwnerUnavailable);
            }
        };
        let replayed: Result<HistoryRead, ReadFailure> = (|| {
            let length = self
                .file
                .metadata()
                .map_err(|_| CellExecutionError::OwnerUnavailable)?
                .len();
            if length != self.length {
                return Err(CellExecutionError::CommitUncertain.into());
            }
            if !(HEADER_BYTES as u64..=MAX_JOURNAL_BYTES).contains(&length) {
                return Err(CellExecutionError::JournalCorrupt.into());
            }
            self.file
                .rewind()
                .map_err(|_| CellExecutionError::OwnerUnavailable)?;
            let mut bytes = vec![0; length as usize];
            self.file
                .read_exact(&mut bytes)
                .map_err(|_| CellExecutionError::OwnerUnavailable)?;
            if bytes[..HEADER_BYTES] != self.header {
                return Err(CellExecutionError::JournalCorrupt.into());
            }
            let mut owner = initial_owner(&self.specs)?;
            let mut offset = HEADER_BYTES;
            let mut head = None;
            let mut checkpoints = vec![None; queries.len()];
            let mut admissions = match material {
                HistoryMaterial::Checkpoints => Vec::new(),
                HistoryMaterial::Admissions => vec![None; queries.len()],
            };
            let mut output_material_bytes = 0_usize;
            while offset < bytes.len() {
                let size_bytes = bytes
                    .get(offset..offset + 4)
                    .ok_or(CellExecutionError::JournalCorrupt)?;
                let size = u32::from_be_bytes(
                    size_bytes
                        .try_into()
                        .map_err(|_| CellExecutionError::JournalCorrupt)?,
                ) as usize;
                if !(1..=MAX_FRAME_BYTES).contains(&size) {
                    return Err(CellExecutionError::JournalCorrupt.into());
                }
                let end = offset
                    .checked_add(4 + size + 32)
                    .filter(|end| *end <= bytes.len())
                    .ok_or(CellExecutionError::JournalCorrupt)?;
                let payload = &bytes[offset + 4..end - 32];
                let anchor = next_anchor(&self.header, head, payload)?;
                if anchor.sequence > self.max_records as u64 {
                    return Err(CellExecutionError::CapacityExceeded.into());
                }
                if anchor.checkpoint_digest.as_array() != &bytes[end - 32..end] {
                    return Err(CellExecutionError::JournalCorrupt.into());
                }
                let query = requested.get(&anchor.sequence);
                if let Some((_, query)) = query {
                    match owner.lookup(
                        &query.scope,
                        &query.operation_id,
                        query.semantic_request_digest,
                    ) {
                        Ok(None) | Err(CellExecutionError::InferencePending) => {}
                        Ok(Some(_)) => {
                            return Err(ReadFailure::Query(CellExecutionError::OperationConflict));
                        }
                        Err(error) => return Err(ReadFailure::Query(error)),
                    }
                }
                let before_revision = query
                    .map(|(_, query)| owner.snapshot(&query.scope).map(|s| s.revision))
                    .transpose()?;
                let admission = match (material, query) {
                    (HistoryMaterial::Admissions, Some((_, query))) => {
                        owner.pending_inference(&query.scope)?
                    }
                    (HistoryMaterial::Checkpoints, _) | (HistoryMaterial::Admissions, None) => None,
                };
                apply_record(payload, &self.specs, &mut owner)?;
                if let Some((index, query)) = query {
                    if anchor != query.commit_frame_anchor {
                        return Err(ReadFailure::Query(CellExecutionError::OperationConflict));
                    }
                    let snapshot = owner.snapshot(&query.scope)?;
                    if before_revision.and_then(|revision| revision.checked_add(1))
                        != Some(snapshot.revision)
                    {
                        return Err(ReadFailure::Query(CellExecutionError::CommitConflict));
                    }
                    let checkpoint = snapshot
                        .checkpoint
                        .as_ref()
                        .ok_or(ReadFailure::Query(CellExecutionError::CommitConflict))?;
                    let receipt = owner
                        .lookup(
                            &query.scope,
                            &query.operation_id,
                            query.semantic_request_digest,
                        )
                        .map_err(ReadFailure::Query)?
                        .ok_or(ReadFailure::Query(CellExecutionError::OperationConflict))?;
                    if receipt.checkpoint_after != checkpoint.digest()
                        || receipt.source_frontier != snapshot.source_frontier
                    {
                        return Err(ReadFailure::Query(CellExecutionError::CommitConflict));
                    }
                    output_material_bytes = output_material_bytes
                        .checked_add(payload.len() + checkpoint.bounded_encoded_bytes())
                        .filter(|total| *total <= MAX_OUTPUT_MATERIAL_BYTES)
                        .ok_or(ReadFailure::Query(CellExecutionError::CapacityExceeded))?;
                    if let HistoryMaterial::Admissions = material {
                        let admission = admission.ok_or(ReadFailure::Query(
                            CellExecutionError::InferenceNotAdmitted,
                        ))?;
                        // apply_record already checked the entire pending snapshot,
                        // deadline and tick against this original commit. Keep the
                        // exported model input and receipt identity explicit too.
                        if admission.operation_id != receipt.operation_id
                            || admission.semantic_request_digest != receipt.semantic_request_digest
                            || admission.model_request.input_digest != receipt.operation_digest
                        {
                            return Err(ReadFailure::Query(CellExecutionError::OperationConflict));
                        }
                        let partition = self.partition_index(&query.scope)?;
                        let prior_bytes = admission
                            .snapshot
                            .checkpoint
                            .as_ref()
                            .map_or(0, crate::SparseCheckpoint::bounded_encoded_bytes);
                        output_material_bytes = output_material_bytes
                            .checked_add(encode_admission(partition, &admission).len())
                            .and_then(|total| total.checked_add(prior_bytes))
                            .filter(|total| *total <= MAX_OUTPUT_MATERIAL_BYTES)
                            .ok_or(ReadFailure::Query(CellExecutionError::CapacityExceeded))?;
                        admissions[*index] = Some(admission);
                    }
                    checkpoints[*index] = Some(CellHistoricalCheckpointV1 {
                        commit_frame_anchor: anchor,
                        partition_snapshot: snapshot,
                        receipt,
                    });
                }
                head = Some(anchor);
                offset = end;
            }
            if head != Some(expected_head) {
                return Err(CellExecutionError::CommitUncertain.into());
            }
            let checkpoints = checkpoints
                .into_iter()
                .collect::<Option<Vec<_>>>()
                .ok_or(ReadFailure::Query(CellExecutionError::OperationConflict))?;
            Ok(HistoryRead {
                history: CellWitnessedHistoryV1 {
                    journal_header_digest: Digest32::of_bytes(&self.header),
                    observed_current_head: expected_head,
                    checkpoints,
                },
                admissions,
            })
        })();
        if self.file.seek(SeekFrom::Start(position)).is_err() {
            self.healthy = false;
            return Err(CellExecutionError::OwnerUnavailable);
        }
        let read = match replayed {
            Ok(read) => read,
            Err(ReadFailure::Query(error)) => return Err(error),
            Err(ReadFailure::Storage(error)) => {
                self.healthy = false;
                return Err(error);
            }
        };
        let current = (|| {
            if self
                .file
                .metadata()
                .map_err(|_| CellExecutionError::OwnerUnavailable)?
                .len()
                != self.length
                || self
                    .witness
                    .current()
                    .map_err(|_| CellExecutionError::OwnerUnavailable)?
                    != Some(expected_head)
            {
                return Err(CellExecutionError::CommitUncertain);
            }
            Ok(())
        })();
        if let Err(error) = current {
            self.healthy = false;
            return Err(error);
        }
        Ok(read)
    }
}
