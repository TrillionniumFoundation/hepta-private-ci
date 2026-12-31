//! A distinct, identity-bound journal bootstrap; legacy CJ03 stays byte-identical.

use super::*;
use crate::CellCheckpointV1;
use crate::CellTemporalSplitChildV1;
use crate::CellTemporalSplitGenesisV1;
use crate::CellTemporalSplitReceiptV1;
use crate::TemporalTraceConfigV2;

const GENESIS_MAGIC: &[u8; 8] = b"HPTACG01";

pub(super) struct JournalGenesis<K: CellKernelV1> {
    pub(super) payload: Vec<u8>,
    pub(super) checkpoints: Vec<K::Checkpoint>,
    pub(super) receipt: CellTemporalSplitReceiptV1,
    pub(super) projection_source_model: Digest32,
    pub(super) projection_source_width: usize,
    pub(super) target_projections: Vec<Vec<usize>>,
}

pub(super) fn header<K: CellKernelV1>(
    specs: &[CellJournalPartitionV1<K>],
    identity: Digest32,
) -> Result<Vec<u8>, CellExecutionError> {
    if identity.is_zero() {
        return Err(CellExecutionError::InvalidInput);
    }
    let mut header = super::header(specs)?;
    header[..8].copy_from_slice(GENESIS_MAGIC);
    header.extend_from_slice(identity.as_array());
    Ok(header)
}

impl JournalGenesis<TemporalTraceConfigV2> {
    pub(super) fn validated(
        genesis: &CellTemporalSplitGenesisV1,
    ) -> Result<Self, CellExecutionError> {
        let decoded = genesis.validate()?;
        let genesis_digest = genesis.identity();
        let header = header(&genesis.targets, genesis_digest)?;
        let genesis_frame_anchor = next_anchor(&header, None, &genesis.payload)?;
        let receipt = CellTemporalSplitReceiptV1 {
            genesis_digest,
            operation_id: decoded.operation_id,
            source_operation_id: decoded.source_operation_id,
            source_request_digest: decoded.source_request_digest,
            source_journal_header_digest: decoded.source_header_digest,
            source_frame_anchor: decoded.source_anchor,
            source_checkpoint_digest: decoded.source_checkpoint,
            genesis_frame_anchor,
            child_checkpoint_digests: decoded
                .checkpoints
                .iter()
                .map(CellCheckpointV1::digest)
                .collect(),
        };
        Ok(Self {
            payload: genesis.payload.clone(),
            checkpoints: decoded.checkpoints,
            receipt,
            projection_source_model: genesis.source.definition.native.model_digest,
            projection_source_width: genesis.source.definition.native.width,
            target_projections: decoded.target_projections,
        })
    }
}

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W, TemporalTraceConfigV2> {
    /// Freeze this live owner's current committed source, refusing pending or
    /// superseded operations. Public observations cannot construct this material.
    /// This read grants no continuing freshness, quiescence or cutover authority.
    pub fn prepare_split_genesis(
        &self,
        scope: &CellScopeV1,
        source_operation: &StableId,
        source_request_digest: Digest32,
        migration_operation: StableId,
        children: Vec<CellTemporalSplitChildV1>,
    ) -> Result<CellTemporalSplitGenesisV1, CellExecutionError> {
        self.require_writable(scope)?;
        let observed = self.witnessed_checkpoint(scope, source_operation, source_request_digest)?;
        CellTemporalSplitGenesisV1::prepare(
            self.specs[self.partition_index(scope)?].clone(),
            observed,
            migration_operation,
            children,
        )
    }

    /// Atomically witness one bounded genesis frame for the entire fresh table.
    /// An exact retry replays the same log; a different identity/table fails
    /// without replacing a prior journal. The host preserves the original clock
    /// epoch: run identity and writer fencing are not an independent clock proof.
    pub fn open_with_split_genesis(
        file: File,
        witness: W,
        genesis: CellTemporalSplitGenesisV1,
        max_records: usize,
    ) -> Result<Self, CellExecutionError> {
        check_journal_limits(&genesis.targets, max_records)?;
        if max_records < 1 + 3 * genesis.targets.len() {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let bootstrap = JournalGenesis::validated(&genesis)?;
        Self::open_with_bootstrap(
            JournalFile::Unlocked(file),
            witness,
            genesis.targets,
            max_records,
            Some(bootstrap),
        )
    }

    /// Decode the retained full-Q61 first frame under the exclusive file lock.
    /// Requires original source/target definitions and the host-retained exact
    /// identity. This never creates fresh state from caller-supplied observations.
    pub fn reopen_with_split_genesis(
        file: File,
        witness: W,
        source: CellJournalPartitionV1<TemporalTraceConfigV2>,
        targets: Vec<CellJournalPartitionV1<TemporalTraceConfigV2>>,
        identity: Digest32,
        max_records: usize,
    ) -> Result<Self, CellExecutionError> {
        check_journal_limits(&targets, max_records)?;
        let mut file =
            LockedFile::acquire(file).map_err(|_| CellExecutionError::OwnerUnavailable)?;
        let genesis =
            read_retained_genesis(&mut file, &witness, source, targets, identity, max_records)?;
        let bootstrap = JournalGenesis::validated(&genesis)?;
        Self::open_with_bootstrap(
            JournalFile::Locked(file),
            witness,
            genesis.targets,
            max_records,
            Some(bootstrap),
        )
    }

    /// Compare a complete target and ordered projection against the original
    /// validated first frame, under this owner's current independent witness.
    /// This is a lineage observation, not current-use or effect authorization.
    pub(crate) fn check_split_projection(
        &self,
        target: &CellJournalPartitionV1<TemporalTraceConfigV2>,
        source_model: Digest32,
        source_width: usize,
        indices: &[usize],
    ) -> Result<Digest32, CellExecutionError> {
        if indices.is_empty() || indices.len() > 256 || !(1..=256).contains(&source_width) {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let receipt = self.split_genesis_receipt()?;
        let index = self.partition_index(&target.scope)?;
        let genesis = self.genesis.as_ref().ok_or(CellExecutionError::OperationConflict)?;
        if &self.specs[index] != target
            || genesis.projection_source_model != source_model
            || genesis.projection_source_width != source_width
            || genesis.target_projections.get(index).map(Vec::as_slice) != Some(indices)
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        Ok(receipt.genesis_digest)
    }

    /// Observe the original migration after checking the current independent
    /// witness. No decision receipt exists until a normal child step commits.
    pub fn split_genesis_receipt(&self) -> Result<CellTemporalSplitReceiptV1, CellExecutionError> {
        self.require_healthy()?;
        if self
            .witness
            .current()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            != self.head
        {
            return Err(CellExecutionError::CommitUncertain);
        }
        self.genesis
            .as_ref()
            .map(|g| g.receipt.clone())
            .ok_or(CellExecutionError::OperationConflict)
    }
}

/// Decode only the retained first frame. The caller holds its original shared
/// or exclusive lock; this routine never creates, repairs or acknowledges bytes.
pub(super) fn read_retained_genesis<W: AnchorWitnessStore>(
    file: &mut File,
    witness: &W,
    source: CellJournalPartitionV1<TemporalTraceConfigV2>,
    targets: Vec<CellJournalPartitionV1<TemporalTraceConfigV2>>,
    identity: Digest32,
    max_records: usize,
) -> Result<CellTemporalSplitGenesisV1, CellExecutionError> {
    check_journal_limits(&targets, max_records)?;
    if !(2..=crate::MAX_CELL_SPLIT_CHILDREN_V1).contains(&targets.len())
        || max_records < 1 + 3 * targets.len()
    {
        return Err(CellExecutionError::CapacityExceeded);
    }
    let expected_header = header(&targets, identity)?;
    let length = file
        .metadata()
        .map_err(|_| CellExecutionError::OwnerUnavailable)?
        .len();
    if length > MAX_JOURNAL_BYTES {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let incomplete = || -> Result<CellExecutionError, CellExecutionError> {
        Ok(
            if witness
                .current()
                .map_err(|_| CellExecutionError::OwnerUnavailable)?
                .is_some()
            {
                CellExecutionError::AcknowledgedHistoryMissing
            } else {
                CellExecutionError::CommitUncertain
            },
        )
    };
    if length < (HEADER_BYTES + 32 + 4) as u64 {
        return Err(incomplete()?);
    }
    file.rewind()
        .map_err(|_| CellExecutionError::OwnerUnavailable)?;
    let mut observed_header = vec![0; expected_header.len()];
    file.read_exact(&mut observed_header)
        .map_err(|_| CellExecutionError::OwnerUnavailable)?;
    if observed_header != expected_header {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let mut size = [0; 4];
    file.read_exact(&mut size)
        .map_err(|_| CellExecutionError::OwnerUnavailable)?;
    let size = u32::from_be_bytes(size) as usize;
    if !(1..=MAX_FRAME_BYTES).contains(&size) {
        return Err(CellExecutionError::JournalCorrupt);
    }
    if length < (expected_header.len() + size + 36) as u64 {
        return Err(incomplete()?);
    }
    let mut payload = vec![0; size];
    file.read_exact(&mut payload)
        .map_err(|_| CellExecutionError::OwnerUnavailable)?;
    let mut retained_anchor = [0; 32];
    file.read_exact(&mut retained_anchor)
        .map_err(|_| CellExecutionError::OwnerUnavailable)?;
    if Digest32::of_bytes(&payload) != identity
        || next_anchor(&expected_header, None, &payload)?
            .checkpoint_digest
            .as_array()
            != &retained_anchor
    {
        return Err(CellExecutionError::JournalCorrupt);
    }
    Ok(CellTemporalSplitGenesisV1 {
        source,
        targets,
        payload,
    })
}
