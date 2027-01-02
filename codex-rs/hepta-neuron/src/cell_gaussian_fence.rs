//! Typed Gaussian source quiescence with an explicit fresh-seed target binding.
//! A fence neither transfers posterior state nor authorizes the target owner.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellExecutionError;
use crate::CellGaussianKernelV1;
use crate::CellJournalPartitionV1;
use crate::CellScopeV1;
use crate::JournalAnchor;
use crate::cell_journal_codec::put_digest;
use crate::cell_journal_codec::put_id;
use crate::cell_journal_codec::put_u64;

/// Complete target material retained by the authenticated host. The only
/// supported state policy is a fresh Seed through the original worker path.
/// No source posterior is installed, and the target is not opened here.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellGaussianFreshSeedTargetV1 {
    pub partition: CellJournalPartitionV1<CellGaussianKernelV1>,
    pub objective_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellGaussianSourceFenceRequestV1 {
    pub scope: CellScopeV1,
    pub source_operation_id: StableId,
    pub source_request_digest: Digest32,
    pub migration_operation_id: StableId,
    pub target: CellGaussianFreshSeedTargetV1,
    pub expected_plan_digest: Digest32,
}

/// Observed source identities. Public data is not continuing use permission.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellGaussianFenceSourceV1 {
    pub operation_id: StableId,
    pub request_digest: Digest32,
    pub journal_header_digest: Digest32,
    pub observed_anchor: JournalAnchor,
    pub scope_digest: Digest32,
    pub definition_digest: Digest32,
    pub source_frontier: Digest32,
    pub writer_epoch: u64,
    pub revision: u64,
    pub checkpoint_digest: Digest32,
    pub complete_model_digest: Digest32,
}

/// This binding names a proposed fresh target; it is not an installed state,
/// validated learning benefit, deletion proof, route or adoption capability.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellGaussianFreshSeedBindingV1 {
    pub scope_digest: Digest32,
    pub definition_digest: Digest32,
    pub complete_model_digest: Digest32,
    pub source_frontier: Digest32,
    pub writer_epoch: u64,
    pub objective_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellGaussianFreshSeedPlanV1 {
    pub(crate) record: GaussianSourceFenceRecordV1,
    pub(crate) target: CellGaussianFreshSeedTargetV1,
}

impl CellGaussianFreshSeedPlanV1 {
    pub fn identity(&self) -> Digest32 {
        self.record.identity()
    }

    pub fn target(&self) -> &CellGaussianFreshSeedTargetV1 {
        &self.target
    }
}

/// Original source-fence readback. The host must independently authenticate
/// target artifacts, the current withdrawal frontier and final use permission.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellGaussianSourceFenceReceiptV1 {
    pub scope: CellScopeV1,
    pub migration_operation_id: StableId,
    pub source: CellGaussianFenceSourceV1,
    pub target: CellGaussianFreshSeedBindingV1,
    pub plan_digest: Digest32,
    pub fence_frame_anchor: JournalAnchor,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct GaussianSourceFenceRecordV1 {
    pub(crate) migration_operation_id: StableId,
    pub(crate) source: CellGaussianFenceSourceV1,
    pub(crate) target: CellGaussianFreshSeedBindingV1,
}

impl GaussianSourceFenceRecordV1 {
    pub(crate) fn bounded_fields(&self) -> Result<Vec<u8>, CellExecutionError> {
        if self.migration_operation_id.as_str().len() > 1024
            || self.source.operation_id.as_str().len() > 1024
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let mut bytes = Vec::new();
        self.append_fields(&mut bytes);
        Ok(bytes)
    }

    fn append_fields(&self, bytes: &mut Vec<u8>) {
        put_id(bytes, &self.migration_operation_id);
        put_id(bytes, &self.source.operation_id);
        for digest in [
            self.source.request_digest,
            self.source.journal_header_digest,
        ] {
            put_digest(bytes, digest);
        }
        put_u64(bytes, self.source.observed_anchor.sequence);
        for digest in [
            self.source.observed_anchor.checkpoint_digest,
            self.source.scope_digest,
            self.source.definition_digest,
            self.source.source_frontier,
        ] {
            put_digest(bytes, digest);
        }
        put_u64(bytes, self.source.writer_epoch);
        put_u64(bytes, self.source.revision);
        put_digest(bytes, self.source.checkpoint_digest);
        put_digest(bytes, self.source.complete_model_digest);
        // Version 1 supports exactly FreshSeed, never posterior transplantation.
        bytes.push(1);
        for digest in [
            self.target.scope_digest,
            self.target.definition_digest,
            self.target.complete_model_digest,
            self.target.source_frontier,
        ] {
            put_digest(bytes, digest);
        }
        put_u64(bytes, self.target.writer_epoch);
        put_digest(bytes, self.target.objective_digest);
    }

    pub(crate) fn identity(&self) -> Digest32 {
        let mut bytes = b"hepta.cell.gaussian.fresh-seed-plan.v1".to_vec();
        self.append_fields(&mut bytes);
        Digest32::of_bytes(&bytes)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct RetainedGaussianSourceFenceV1 {
    pub(crate) record: GaussianSourceFenceRecordV1,
    pub(crate) frame_anchor: JournalAnchor,
}

impl RetainedGaussianSourceFenceV1 {
    pub(crate) fn receipt(&self, scope: &CellScopeV1) -> CellGaussianSourceFenceReceiptV1 {
        CellGaussianSourceFenceReceiptV1 {
            scope: scope.clone(),
            migration_operation_id: self.record.migration_operation_id.clone(),
            source: self.record.source.clone(),
            target: self.record.target.clone(),
            plan_digest: self.record.identity(),
            fence_frame_anchor: self.frame_anchor,
            authority: AuthorityPosture::DENY_ALL,
        }
    }
}
