//! Receipt data supplied by an independent proposal qualification owner.
//! This module does not produce, qualify or publish proposals.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

/// Proposal-only candidate qualification receipt.  The four role-specific
/// observations make retention, forgetting, rollback and resource evidence
/// explicit instead of leaving them implicit in a single evaluation digest.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PlasticityCandidateQualificationReceiptV1 {
    pub schema: &'static str,
    pub candidate_id: StableId,
    pub cell_id: StableId,
    pub baseline_generation: Generation,
    pub candidate_generation: Generation,
    pub selected_snapshot_digest: Digest32,
    pub candidate_snapshot_digest: Digest32,
    pub candidate_artifact_receipt_digest: Digest32,
    pub trust_region_digest: Digest32,
    pub rollback_predecessor_digest: Digest32,
    pub no_change_baseline_digest: Digest32,
    pub retention_receipt_digest: Digest32,
    pub forgetting_receipt_digest: Digest32,
    pub rollback_receipt_digest: Digest32,
    pub resource_receipt_digest: Digest32,
    pub future_window_digest: Digest32,
    pub metric_profile_digest: Digest32,
    pub metric_receipt_digest: Digest32,
    pub proposer_id: StableId,
    pub evaluator_id: StableId,
    pub authority: AuthorityPosture,
    pub qualification_digest: Digest32,
}
