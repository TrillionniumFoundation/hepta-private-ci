//! Conditional action-only affine objective bound, not a task-quality certificate.

use super::CellHeadActionOnlyStatisticsV1;
use super::super::certificate::residual_gap_bound;
use crate::CellHeadArtifactV1;
use crate::CellHeadRidgeError;
use crate::CellHeadRidgeGapUpperBoundV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::time::Instant;

pub const CELL_HEAD_ACTION_ONLY_CERTIFICATE_PROFILE_V1: &str =
    "cell-head-action-only-onehot-residual-i128-u128-gap-v1";

/// Recompute against trusted ActionOnly statistics; public fields are data,
/// never wire admission. The bound concerns real affine SUM-ridge predictions,
/// not integer inference truncation, independent generalization or useful work.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadActionOnlyCertificateV1 {
    pub profile: &'static str,
    pub context_digest: Digest32,
    pub parent_head_digest: Digest32,
    pub candidate_head_digest: Digest32,
    pub statistics_digest: Digest32,
    /// Exact objective coefficient lambda = ridge_q24 / 2^24, specified by this
    /// call; it need not equal an arbitrary floating-point fitter plan.
    pub ridge_q24: u64,
    pub training_rows: usize,
    pub trained_outputs: usize,
    pub gap_upper_bound: CellHeadRidgeGapUpperBoundV1,
    pub residual_product_count: u64,
    pub bound_square_count: u64,
    /// This certificate operation only, including validation/hash/allocation.
    pub certificate_elapsed_nanos: u128,
    pub authority: AuthorityPosture,
}

impl CellHeadActionOnlyStatisticsV1 {
    /// Bound action-only J(Wq)-min J at explicit 1 <= L <= 1e6*Q.
    /// The adjacent-generation candidate must preserve every value/uncertainty
    /// coefficient and the abstain threshold. No value target enters the bound.
    /// Checked integer residuals and upward rounding use the legacy numerical
    /// kernel under a distinct typed profile, context and a-row objective.
    pub fn certify_affine_gap(
        &self,
        candidate: &CellHeadArtifactV1,
        ridge_q24: u64,
    ) -> Result<CellHeadActionOnlyCertificateV1, CellHeadRidgeError> {
        let started = Instant::now();
        let result = residual_gap_bound(self.moments(), candidate, ridge_q24)?;
        let statistics_digest = self.digest();
        Ok(CellHeadActionOnlyCertificateV1 {
            profile: CELL_HEAD_ACTION_ONLY_CERTIFICATE_PROFILE_V1,
            context_digest: self.context_digest,
            parent_head_digest: self.parent.head_digest(),
            candidate_head_digest: candidate.head().head_digest(),
            statistics_digest,
            ridge_q24,
            training_rows: self.rows.len(),
            trained_outputs: result.trained_outputs,
            gap_upper_bound: result.gap_upper_bound,
            residual_product_count: result.residual_product_count,
            bound_square_count: result.bound_square_count,
            certificate_elapsed_nanos: started.elapsed().as_nanos(),
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}
