//! Private source claims and historical observations, never adoption rights.

use crate::CellExecutionError;
use crate::CellGaussianSourceFenceBindingV1;
use crate::CellScopeV1;
use crate::JournalAnchor;
use crate::cell_owner::RetainedGaussianLineageV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

pub(super) const MAX_LINEAGE_BYTES: usize = 1217;

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct GaussianLineageFenceRequestV2 {
    pub(super) scope: CellScopeV1,
    pub(super) migration_operation_id: StableId,
    pub(super) expected_source: CellGaussianSourceFenceBindingV1,
    pub(super) proposal_digest: Digest32,
    pub(super) lineage: RetainedGaussianLineageV1,
}

impl GaussianLineageFenceRequestV2 {
    pub(super) fn capture(
        scope: CellScopeV1,
        migration_operation_id: StableId,
        expected_source: CellGaussianSourceFenceBindingV1,
        proposal_digest: Digest32,
        lineage: RetainedGaussianLineageV1,
    ) -> Result<Self, CellExecutionError> {
        let request = Self {
            scope,
            migration_operation_id,
            expected_source,
            proposal_digest,
            lineage,
        };
        request.validate()?;
        Ok(request)
    }

    pub(crate) fn scope(&self) -> &CellScopeV1 {
        &self.scope
    }
    pub(crate) fn expected_source(&self) -> &CellGaussianSourceFenceBindingV1 {
        &self.expected_source
    }
    pub(crate) fn lineage(&self) -> &RetainedGaussianLineageV1 {
        &self.lineage
    }

    pub(crate) fn validate(&self) -> Result<(), CellExecutionError> {
        let source = &self.expected_source;
        if self.migration_operation_id.as_str().len() > 1024
            || [
                self.scope.digest(),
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
        if self.lineage.binding_bytes()?.len() > MAX_LINEAGE_BYTES {
            return Err(CellExecutionError::CapacityExceeded);
        }
        // This is a representational prefix check, not permission to perform
        // a migration or evidence of any native/selection/clock issuer.
        self.lineage.checked_next_edits()?;
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct GaussianLineageFenceReceiptV2 {
    request: GaussianLineageFenceRequestV2,
    fence_frame_anchor: JournalAnchor,
}

impl GaussianLineageFenceReceiptV2 {
    /// Called only after the original owner's complete transition check.
    pub(crate) fn from_original_install(
        request: GaussianLineageFenceRequestV2,
        fence_frame_anchor: JournalAnchor,
    ) -> Self {
        Self {
            request,
            fence_frame_anchor,
        }
    }

    pub(crate) fn request(&self) -> &GaussianLineageFenceRequestV2 {
        &self.request
    }
    pub(crate) fn fence_frame_anchor(&self) -> JournalAnchor {
        self.fence_frame_anchor
    }
    pub(crate) fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}
