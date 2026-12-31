//! Source-owned exact readout-transfer material. No public state import path.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::CellJournalPartitionV1;
use crate::CellParentFenceReceiptV1;
use crate::CellScopeV1;
use crate::CellWitnessedCheckpointV1;
use crate::HcsnLeasedCheckpointV1;
use crate::HcsnReadoutKernelV1;
use crate::JournalAnchor;
use crate::cell_journal_codec::MAX_FRAME_BYTES;
use crate::cell_journal_codec::Reader;
use crate::cell_journal_codec::put_digest;
use crate::cell_journal_codec::put_id;
use crate::cell_journal_codec::put_u64;
use crate::hcsn_readout_transfer::validate_readout_definitions;

type Spec<K> = CellJournalPartitionV1<K>;
const DOMAIN: &[u8] = b"\x07HPTAHG01";

/// Read-only material prepared by the actual current source owner. This alone
/// cannot bootstrap a target. The source remains writable until it is fenced.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHcsnReadoutPlanV1<K: HcsnReadoutKernelV1> {
    pub(crate) source: Spec<K>,
    pub(crate) target: Spec<K>,
    pub(crate) payload: Vec<u8>,
}

/// Only a successful witnessed source fence constructs this installable value.
/// Host version selection and calibration acceptance are separate obligations.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHcsnReadoutGenesisV1<K: HcsnReadoutKernelV1> {
    pub(crate) plan: CellHcsnReadoutPlanV1<K>,
    pub(crate) fence: CellParentFenceReceiptV1,
}

/// Explicit selection and compare-and-swap identity for one successor lease.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHcsnReadoutFenceRequestV1<K: HcsnReadoutKernelV1> {
    pub scope: CellScopeV1,
    pub source_operation_id: StableId,
    pub source_request_digest: Digest32,
    pub migration_operation_id: StableId,
    pub target: Spec<K>,
    pub expected_genesis_digest: Digest32,
}

/// A state-transfer receipt, distinct from a temporal split, model inference,
/// decision or authority grant. The full carried state is in the genesis frame.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHcsnReadoutReceiptV1 {
    pub genesis_digest: Digest32,
    pub operation_id: StableId,
    pub source_checkpoint_digest: Digest32,
    pub source_definition_digest: Digest32,
    pub target_definition_digest: Digest32,
    pub parent_fence: CellParentFenceReceiptV1,
    pub genesis_frame_anchor: JournalAnchor,
    pub target_checkpoint_digest: Digest32,
    pub numeric_sequence: u64,
    pub monotonic_micros: u64,
    pub origin_micros: u64,
}

pub(crate) struct DecodedReadoutGenesis {
    pub(crate) operation_id: StableId,
    pub(crate) source_operation_id: StableId,
    pub(crate) source_request_digest: Digest32,
    pub(crate) source_header_digest: Digest32,
    pub(crate) source_anchor: JournalAnchor,
    pub(crate) frontier: Digest32,
    pub(crate) epoch: u64,
    pub(crate) revision: u64,
    pub(crate) parent: HcsnLeasedCheckpointV1,
    pub(crate) carried: HcsnLeasedCheckpointV1,
}

impl<K: HcsnReadoutKernelV1> CellHcsnReadoutPlanV1<K> {
    pub fn identity(&self) -> Digest32 { Digest32::of_bytes(&self.payload) }

    pub(crate) fn prepare(
        source: Spec<K>,
        observed: CellWitnessedCheckpointV1<K>,
        operation_id: StableId,
        target: Spec<K>,
    ) -> Result<Self, CellExecutionError> {
        let snapshot = &observed.partition_snapshot;
        let parent = snapshot.checkpoint.as_ref().ok_or(CellExecutionError::CommitConflict)?;
        parent.validate_readout_source(&source)?;
        validate_readout_definitions(&source, &target)?;
        if operation_id.as_str().len() > 1024
            || observed.receipt.operation_id.as_str().len() > 1024
            || snapshot.scope != source.scope
            || snapshot.definition_digest != source.definition.semantic_digest()?
            || observed.receipt.checkpoint_after != parent.digest()
            || observed.receipt.scope != snapshot.scope
            || observed.receipt.source_frontier != snapshot.source_frontier
            || observed.receipt.bundle_digest != source.definition.bundle_digest
        {
            return Err(CellExecutionError::CommitConflict);
        }
        let size = DOMAIN.len() + 16 + operation_id.as_str().len()
            + observed.receipt.operation_id.as_str().len() + 10 * 32 + 6 * 8
            + parent.bounded_encoded_bytes();
        if size > MAX_FRAME_BYTES { return Err(CellExecutionError::CapacityExceeded); }
        let mut payload = Vec::with_capacity(size);
        payload.extend_from_slice(DOMAIN);
        put_id(&mut payload, &operation_id);
        put_id(&mut payload, &observed.receipt.operation_id);
        put_digest(&mut payload, observed.receipt.semantic_request_digest);
        put_digest(&mut payload, observed.journal_header_digest);
        put_u64(&mut payload, observed.shared_frame_anchor.sequence);
        put_digest(&mut payload, observed.shared_frame_anchor.checkpoint_digest);
        for digest in [source.scope.digest(), source.definition.semantic_digest()?, source.source_frontier] {
            put_digest(&mut payload, digest);
        }
        put_u64(&mut payload, source.writer_epoch);
        put_digest(&mut payload, snapshot.source_frontier);
        put_u64(&mut payload, snapshot.writer_epoch);
        put_u64(&mut payload, snapshot.revision);
        put_u64(&mut payload, parent.bounded_encoded_bytes() as u64);
        payload.extend_from_slice(&parent.encode());
        for digest in [target.scope.digest(), target.definition.semantic_digest()?, target.source_frontier] {
            put_digest(&mut payload, digest);
        }
        put_u64(&mut payload, target.writer_epoch);
        if payload.len() != size { return Err(CellExecutionError::InvalidInput); }
        let plan = Self { source, target, payload };
        plan.validate()?;
        Ok(plan)
    }

    pub(crate) fn validate(&self) -> Result<DecodedReadoutGenesis, CellExecutionError> {
        let source = &self.source;
        let target = &self.target;
        validate_readout_definitions(source, target)?;
        if source.source_frontier.is_zero() || source.writer_epoch == 0
            || self.payload.len() > MAX_FRAME_BYTES || !self.payload.starts_with(DOMAIN)
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut read = Reader(&self.payload[DOMAIN.len()..]);
        let operation_id = read.id()?;
        let source_operation_id = read.id()?;
        let source_request_digest = read.digest()?;
        let source_header_digest = read.digest()?;
        let source_anchor = JournalAnchor { sequence: read.u64()?, checkpoint_digest: read.digest()? };
        if read.digest()? != source.scope.digest()
            || read.digest()? != source.definition.semantic_digest()?
            || read.digest()? != source.source_frontier
            || read.u64()? != source.writer_epoch
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        let frontier = read.digest()?;
        let epoch = read.u64()?;
        let revision = read.u64()?;
        if source_request_digest.is_zero() || source_header_digest.is_zero()
            || source_anchor.checkpoint_digest.is_zero() || source_anchor.sequence < revision
            || frontier.is_zero() || epoch < source.writer_epoch || revision == 0
        {
            return Err(CellExecutionError::JournalCorrupt);
        }
        let count = read.count(MAX_FRAME_BYTES)?;
        if count > read.0.len() { return Err(CellExecutionError::JournalCorrupt); }
        let (state, tail) = read.0.split_at(count);
        read.0 = tail;
        let parent = HcsnLeasedCheckpointV1::decode(state, source.definition.native.leased_config())?;
        parent.validate_readout_source(source)?;
        if read.digest()? != target.scope.digest()
            || read.digest()? != target.definition.semantic_digest()?
            || read.digest()? != target.source_frontier
            || read.u64()? != target.writer_epoch
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        read.finish()?;
        if target.source_frontier != frontier
            || epoch.checked_add(1) != Some(target.writer_epoch)
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        let sequence = parent.sequence().checked_add(1).ok_or(CellExecutionError::CapacityExceeded)?;
        let calibration = &target.definition.runtime.calibration;
        if sequence < calibration.valid_from_sequence || sequence > calibration.expires_after_sequence {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        let carried = parent.carry_readout_state(source, target, self.identity())?;
        Ok(DecodedReadoutGenesis {
            operation_id, source_operation_id, source_request_digest, source_header_digest,
            source_anchor, frontier, epoch, revision, parent, carried,
        })
    }
}

impl<K: HcsnReadoutKernelV1> CellHcsnReadoutGenesisV1<K> {
    pub fn identity(&self) -> Digest32 { self.plan.identity() }
    pub fn parent_fence(&self) -> &CellParentFenceReceiptV1 { &self.fence }
    pub fn target(&self) -> &Spec<K> { &self.plan.target }

    pub(crate) fn validate(&self) -> Result<DecodedReadoutGenesis, CellExecutionError> {
        let decoded = self.plan.validate()?;
        let fence = &self.fence;
        if fence.scope != self.plan.source.scope
            || fence.migration_operation_id != decoded.operation_id
            || fence.source_operation_id != decoded.source_operation_id
            || fence.source_request_digest != decoded.source_request_digest
            || fence.source_journal_header_digest != decoded.source_header_digest
            || fence.source_observed_anchor != decoded.source_anchor
            || fence.source_definition_digest != self.plan.source.definition.semantic_digest()?
            || fence.source_frontier != decoded.frontier
            || fence.source_writer_epoch != decoded.epoch
            || fence.source_revision != decoded.revision
            || fence.source_checkpoint_digest != decoded.parent.digest()
            || fence.genesis_digest != self.identity()
            || decoded.source_anchor.sequence.checked_add(1) != Some(fence.fence_frame_anchor.sequence)
            || fence.fence_frame_anchor.checkpoint_digest.is_zero()
        {
            return Err(CellExecutionError::CommitConflict);
        }
        Ok(decoded)
    }
}
