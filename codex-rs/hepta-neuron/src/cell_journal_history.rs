//! Bounded historical reads from the original locked Cell journal.
//! Replay verifies existing numerical transitions without invoking a model or
//! repairing the journal. Historical state is not current training permission.

use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::CellOwnerJournalV1;
use super::MAX_JOURNAL_BYTES;
use super::next_anchor;
use crate::AnchorWitnessStore;
use crate::CellCheckpointV1;
use crate::CellDecisionReceiptV1;
use crate::CellExecutionError;
use crate::CellKernelV1;
use crate::CellOwnerSnapshotV1;
use crate::CellScopeV1;
use crate::CellStateOwnerV1;
use crate::JournalAnchor;
use crate::SparseConfig;
use crate::cell_journal_codec::MAX_FRAME_BYTES;
use crate::cell_mem_owner::CellMemStoreV1;

const MAX_QUERIES: usize = 64;
// Sum of original commit payloads and bounded numerical checkpoint encodings.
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

/// Locate the original commit by operation identity. The caller need not know
/// its frame anchor; a later shared-head observation never substitutes for it.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHistoricalOperationQueryV1 {
    pub scope: CellScopeV1,
    pub operation_id: StableId,
    pub semantic_request_digest: Digest32,
}

struct HistoryQuery<'a> {
    anchor: Option<JournalAnchor>,
    scope: &'a CellScopeV1,
    operation_id: &'a StableId,
    semantic_request_digest: Digest32,
}

/// Original committed numerical state, including its historical frontier/epoch.
/// Public values are observations, not signatures or source-use capabilities.
/// The checkpoint retains the kernel's concrete type without projection or conversion.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHistoricalCheckpointV1<K: CellKernelV1 = SparseConfig> {
    pub commit_frame_anchor: JournalAnchor,
    pub partition_snapshot: CellOwnerSnapshotV1<K>,
    pub receipt: CellDecisionReceiptV1,
}

impl CellHistoricalCheckpointV1<SparseConfig> {
    /// Read historical Sparse activations; this authenticates no caller-held copy.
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
pub struct CellWitnessedHistoryV1<K: CellKernelV1 = SparseConfig> {
    pub journal_header_digest: Digest32,
    pub observed_current_head: JournalAnchor,
    pub checkpoints: Vec<CellHistoricalCheckpointV1<K>>,
}

impl<W: AnchorWitnessStore, K: CellKernelV1> CellOwnerJournalV1<W, K> {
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
    ) -> Result<CellWitnessedHistoryV1<K>, CellExecutionError> {
        self.require_healthy()?;
        if !(1..=MAX_QUERIES).contains(&queries.len()) {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let queries: Vec<_> = queries
            .iter()
            .map(|query| HistoryQuery {
                anchor: Some(query.commit_frame_anchor),
                scope: &query.scope,
                operation_id: &query.operation_id,
                semantic_request_digest: query.semantic_request_digest,
            })
            .collect();
        self.read_history(&queries)
    }

    /// Resolve original commit anchors in the same bounded replay used by
    /// `witnessed_history`. At most 64 queries are checked per frame. Later
    /// commits, resets and pending work never replace the original state.
    /// Historical observations grant no current source-use permission.
    pub fn witnessed_operation_history(
        &mut self,
        queries: &[CellHistoricalOperationQueryV1],
    ) -> Result<CellWitnessedHistoryV1<K>, CellExecutionError> {
        self.require_healthy()?;
        if !(1..=MAX_QUERIES).contains(&queries.len()) {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let queries: Vec<_> = queries
            .iter()
            .map(|query| HistoryQuery {
                anchor: None,
                scope: &query.scope,
                operation_id: &query.operation_id,
                semantic_request_digest: query.semantic_request_digest,
            })
            .collect();
        self.read_history(&queries)
    }

    fn read_history(
        &mut self,
        queries: &[HistoryQuery<'_>],
    ) -> Result<CellWitnessedHistoryV1<K>, CellExecutionError> {
        self.require_healthy()?;
        if !(1..=MAX_QUERIES).contains(&queries.len()) {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let expected_head = self.head.ok_or(CellExecutionError::OperationConflict)?;
        for (index, query) in queries.iter().enumerate() {
            self.partition_index(query.scope)?;
            if query.anchor.is_some_and(|anchor| {
                anchor.sequence == 0
                    || anchor.sequence > expected_head.sequence
                    || anchor.checkpoint_digest.is_zero()
            }) || query.semantic_request_digest.is_zero()
                || queries[..index]
                    .iter()
                    .any(|previous| match (previous.anchor, query.anchor) {
                        (Some(a), Some(b)) => a.sequence == b.sequence,
                        _ => {
                            previous.scope == query.scope
                                && previous.operation_id == query.operation_id
                        }
                    })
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
        let replayed: Result<Vec<CellHistoricalCheckpointV1<K>>, ReadFailure> = (|| {
            let length = self
                .file
                .metadata()
                .map_err(|_| CellExecutionError::OwnerUnavailable)?
                .len();
            if length != self.length {
                return Err(CellExecutionError::CommitUncertain.into());
            }
            if !(self.header.len() as u64..=MAX_JOURNAL_BYTES).contains(&length) {
                return Err(CellExecutionError::JournalCorrupt.into());
            }
            self.file
                .rewind()
                .map_err(|_| CellExecutionError::OwnerUnavailable)?;
            let mut bytes = vec![0; length as usize];
            self.file
                .read_exact(&mut bytes)
                .map_err(|_| CellExecutionError::OwnerUnavailable)?;
            if bytes[..self.header.len()] != self.header {
                return Err(CellExecutionError::JournalCorrupt.into());
            }
            let mut split = self
                .split
                .as_ref()
                .map(|state| super::split::State::new(state.descriptor.clone()));
            let mut owner = (self.replay.initialize)(&self.specs, split.as_ref())?;
            let mut mem_owner = CellMemStoreV1::new(&self.mem_specs)?;
            let mut offset = self.header.len();
            let mut head = None;
            let mut checkpoints = vec![None; queries.len()];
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
                let mut before_revisions = vec![None; queries.len()];
                for (index, query) in queries.iter().enumerate() {
                    if checkpoints[index].is_some()
                        || query
                            .anchor
                            .is_some_and(|expected| expected.sequence != anchor.sequence)
                    {
                        continue;
                    }
                    match owner.lookup(
                        query.scope,
                        query.operation_id,
                        query.semantic_request_digest,
                    ) {
                        Ok(None) | Err(CellExecutionError::InferencePending) => {}
                        Ok(Some(_)) => {
                            return Err(ReadFailure::Query(CellExecutionError::OperationConflict));
                        }
                        Err(error) => return Err(ReadFailure::Query(error)),
                    }
                    before_revisions[index] = Some(owner.snapshot(query.scope)?.revision);
                }
                (self.replay.apply)(
                    payload,
                    &self.header,
                    &self.specs,
                    &self.mem_specs,
                    &mut owner,
                    &mut mem_owner,
                    &mut split,
                    head,
                    anchor,
                )?;
                super::memory::check_replayed_capacity(
                    &self.header,
                    anchor.sequence,
                    end as u64,
                    self.max_records,
                    owner.pending_record_reservations() + mem_owner.reservations(),
                )?;
                for (index, query) in queries.iter().enumerate() {
                    let Some(before_revision) = before_revisions[index] else {
                        continue;
                    };
                    if query.anchor.is_some_and(|expected| anchor != expected) {
                        return Err(ReadFailure::Query(CellExecutionError::OperationConflict));
                    }
                    let snapshot = owner.snapshot(query.scope)?;
                    if query.anchor.is_none() {
                        match owner.lookup(
                            query.scope,
                            query.operation_id,
                            query.semantic_request_digest,
                        ) {
                            Ok(None) | Err(CellExecutionError::InferencePending) => continue,
                            Ok(Some(_)) => {}
                            Err(error) => return Err(ReadFailure::Query(error)),
                        }
                    }
                    if before_revision.checked_add(1) != Some(snapshot.revision) {
                        return Err(ReadFailure::Query(CellExecutionError::CommitConflict));
                    }
                    let checkpoint = snapshot
                        .checkpoint
                        .as_ref()
                        .ok_or(ReadFailure::Query(CellExecutionError::CommitConflict))?;
                    let receipt = owner
                        .lookup(
                            query.scope,
                            query.operation_id,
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
                    checkpoints[index] = Some(CellHistoricalCheckpointV1 {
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
            checkpoints
                .into_iter()
                .collect::<Option<Vec<_>>>()
                .ok_or(ReadFailure::Query(CellExecutionError::OperationConflict))
        })();
        if self.file.seek(SeekFrom::Start(position)).is_err() {
            self.healthy = false;
            return Err(CellExecutionError::OwnerUnavailable);
        }
        let checkpoints = match replayed {
            Ok(checkpoints) => checkpoints,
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
        Ok(CellWitnessedHistoryV1 {
            journal_header_digest: Digest32::of_bytes(&self.header),
            observed_current_head: expected_head,
            checkpoints,
        })
    }
}
