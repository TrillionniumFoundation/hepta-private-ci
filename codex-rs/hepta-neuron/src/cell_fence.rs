//! A source-journal fence is retained state, never routing or effect authority.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellScopeV1;
use crate::CellTemporalSplitChildV1;
use crate::JournalAnchor;

/// Exact split selection to freeze through the original source journal.
/// The host authenticates the owner and retains the complete child definitions.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellTemporalSplitFenceRequestV1 {
    pub scope: CellScopeV1,
    pub source_operation_id: StableId,
    pub source_request_digest: Digest32,
    pub migration_operation_id: StableId,
    pub children: Vec<CellTemporalSplitChildV1>,
    pub expected_genesis_digest: Digest32,
}

/// Observation of one original durable source fence. Public fields can be
/// copied or fabricated; they grant no target readiness, route or effect rights.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellParentFenceReceiptV1 {
    pub scope: CellScopeV1,
    pub migration_operation_id: StableId,
    pub source_operation_id: StableId,
    pub source_request_digest: Digest32,
    pub source_journal_header_digest: Digest32,
    pub source_observed_anchor: JournalAnchor,
    pub source_definition_digest: Digest32,
    pub source_frontier: Digest32,
    pub source_writer_epoch: u64,
    pub source_revision: u64,
    pub source_checkpoint_digest: Digest32,
    pub genesis_digest: Digest32,
    pub fence_frame_anchor: JournalAnchor,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct ParentFenceRecordV1 {
    pub(crate) migration_operation_id: StableId,
    pub(crate) source_operation_id: StableId,
    pub(crate) source_request_digest: Digest32,
    pub(crate) source_header_digest: Digest32,
    pub(crate) source_observed_anchor: JournalAnchor,
    pub(crate) scope_digest: Digest32,
    pub(crate) definition_digest: Digest32,
    pub(crate) source_frontier: Digest32,
    pub(crate) writer_epoch: u64,
    pub(crate) revision: u64,
    pub(crate) checkpoint_digest: Digest32,
    pub(crate) genesis_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct RetainedParentFenceV1 {
    pub(crate) record: ParentFenceRecordV1,
    pub(crate) frame_anchor: JournalAnchor,
}

impl RetainedParentFenceV1 {
    pub(crate) fn receipt(&self, scope: &CellScopeV1) -> CellParentFenceReceiptV1 {
        let record = &self.record;
        CellParentFenceReceiptV1 {
            scope: scope.clone(),
            migration_operation_id: record.migration_operation_id.clone(),
            source_operation_id: record.source_operation_id.clone(),
            source_request_digest: record.source_request_digest,
            source_journal_header_digest: record.source_header_digest,
            source_observed_anchor: record.source_observed_anchor,
            source_definition_digest: record.definition_digest,
            source_frontier: record.source_frontier,
            source_writer_epoch: record.writer_epoch,
            source_revision: record.revision,
            source_checkpoint_digest: record.checkpoint_digest,
            genesis_digest: record.genesis_digest,
            fence_frame_anchor: self.frame_anchor,
        }
    }
}

/// One retained lifecycle fence per original partition, with disjoint record domains.
#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) enum RetainedSourceFenceV1 {
    Parent(RetainedParentFenceV1),
    Gaussian(crate::CellGaussianSourceFenceReceiptV1),
    GaussianLineage(Box<crate::cell_journal::GaussianLineageFenceReceiptV2>),
}
