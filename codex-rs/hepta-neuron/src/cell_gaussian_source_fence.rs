//! A source-only Gaussian lifecycle record. These public values are claims and
//! observations, never a target-genesis, worker, selection or routing capability.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellExecutionError;
use crate::CellScopeV1;
use crate::JournalAnchor;

/// Exact current source identity observed through its original live journal.
/// The checkpoint digest binds the complete model, numeric state and clock.
/// Revision counts owner events; it is not the numeric cursor or sequence.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellGaussianSourceFenceBindingV1 {
    pub journal_header_digest: Digest32,
    pub observed_anchor: JournalAnchor,
    pub definition_digest: Digest32,
    pub source_frontier: Digest32,
    pub writer_epoch: u64,
    pub revision: u64,
    pub checkpoint_digest: Digest32,
}

/// The host supplies the original committed operation and a stable migration
/// identity. The owner rechecks every source field before writing. The proposal
/// digest binds opaque future intent; this slice does not validate that intent.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellGaussianSourceFenceRequestV1 {
    pub scope: CellScopeV1,
    pub source_operation_id: StableId,
    pub source_semantic_digest: Digest32,
    pub migration_operation_id: StableId,
    pub expected_source: CellGaussianSourceFenceBindingV1,
    pub proposal_digest: Digest32,
}

/// Original acknowledged source-fence data. A consumer must re-enter the live
/// original owner; copying this observation provides no continuing authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellGaussianSourceFenceReceiptV1 {
    pub request: CellGaussianSourceFenceRequestV1,
    pub fence_frame_anchor: JournalAnchor,
}

impl CellGaussianSourceFenceReceiptV1 {
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

impl CellGaussianSourceFenceRequestV1 {
    pub(crate) fn validate(&self) -> Result<(), CellExecutionError> {
        let source = &self.expected_source;
        if self.source_operation_id.as_str().len() > 1024
            || self.migration_operation_id.as_str().len() > 1024
            || [
                self.scope.digest(),
                self.source_semantic_digest,
                self.proposal_digest,
                source.journal_header_digest,
                source.observed_anchor.checkpoint_digest,
                source.definition_digest,
                source.source_frontier,
                source.checkpoint_digest,
            ]
            .into_iter()
            .any(codex_hepta_types::Digest32::is_zero)
            || source.observed_anchor.sequence == 0
            || source.writer_epoch == 0
            || source.revision == 0
        {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(())
    }
}
