//! Bounded shared-forward contracts. Content bindings are not source authority.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellActionHeadBindingV1;
use crate::CellActionHeadErrorV1;
use crate::CellActionHeadFeaturesV1;
use crate::CellActionHeadSpecV1;
use crate::CellHeadError;
use crate::CellHeadOutputV1;
use crate::CellScopeV1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::canonical_shared_encoder_input_digest_v1;

pub const CELL_ACTION_HEAD_BATCH_PROFILE_V1: &str = "cell-action-head-shared-forward-q24-v1";
pub const MAX_CELL_ACTION_HEAD_BATCH_HEADS_V1: usize = 32;
pub const MAX_CELL_ACTION_HEAD_BATCH_BYTES_V1: usize = 4 * 1_048_576;

/// One frozen source context for every member of a group. The host authenticates
/// the actual observation and its projection before admitting execution.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellActionHeadBatchSourceV1 {
    pub scope: CellScopeV1,
    pub source_frontier: Digest32,
    pub projection_recipe_digest: Digest32,
}

impl CellActionHeadBatchSourceV1 {
    pub(super) fn digest(&self) -> Result<Digest32, CellActionHeadErrorV1> {
        if self.scope.principal_digest.is_zero()
            || self.source_frontier.is_zero()
            || self.projection_recipe_digest.is_zero()
        {
            return Err(CellActionHeadErrorV1::Binding);
        }
        let bytes = serde_json::to_vec(&(
            CELL_ACTION_HEAD_BATCH_PROFILE_V1,
            "source",
            self.scope.digest().into_array(),
            self.source_frontier.into_array(),
            self.projection_recipe_digest.into_array(),
        ))
        .map_err(|_| CellActionHeadErrorV1::Encoding)?;
        Ok(Digest32::of_bytes(&bytes))
    }
}

/// Bounds sum(d * (a + 2)) across all heads. This includes value/uncertainty
/// readout and is an arithmetic upper bound, not an executed-operation count.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellActionHeadBatchBudgetV1 {
    pub max_head_products: u64,
}

pub struct CellActionHeadBatchEntryV1<'a> {
    pub artifact_bytes: &'a [u8],
    pub spec: &'a CellActionHeadSpecV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellActionHeadBatchBindingV1 {
    pub source: CellActionHeadBatchSourceV1,
    /// Canonical, actual-artifact bindings in execution order, including each
    /// member's ordered action interpretation. The common context is shared.
    pub heads: Vec<CellActionHeadBindingV1>,
    pub budget: CellActionHeadBatchBudgetV1,
    pub binding_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellActionHeadBatchRequestV1 {
    pub request_id: StableId,
    pub binding_digest: Digest32,
    pub source: CellActionHeadBatchSourceV1,
    pub source_evidence_digest: Digest32,
    pub input_digest: Digest32,
    pub input_q24: Vec<i64>,
}

impl CellActionHeadBatchRequestV1 {
    /// Validate borrowed input before cloning it or entering the Encoder owner.
    pub fn digest_for(
        &self,
        binding: &CellActionHeadBatchBindingV1,
    ) -> Result<Digest32, CellActionHeadErrorV1> {
        let first = binding
            .heads
            .first()
            .ok_or(CellActionHeadErrorV1::Binding)?;
        if self.binding_digest.is_zero()
            || self.binding_digest != binding.binding_digest
            || self.source != binding.source
            || self.source_evidence_digest.is_zero()
            || !(5..=256).contains(&self.input_q24.len())
            || self.input_q24.len() != first.spec.source_input_width
            || self
                .input_q24
                .iter()
                .any(|v| !(0..=MAX_CELL_HEAD_Q24_V1).contains(v))
            || self.input_digest != canonical_shared_encoder_input_digest_v1(&self.input_q24)
        {
            return Err(CellActionHeadErrorV1::Request);
        }
        let bytes = serde_json::to_vec(&(
            CELL_ACTION_HEAD_BATCH_PROFILE_V1,
            "request",
            self.request_id.as_str(),
            self.binding_digest.into_array(),
            self.source_evidence_digest.into_array(),
            self.input_digest.into_array(),
        ))
        .map_err(|_| CellActionHeadErrorV1::Encoding)?;
        Ok(Digest32::of_bytes(&bytes))
    }
}

#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct CellActionHeadBatchCostV1 {
    /// One shared owner entry, never one charge per member. A driver's own
    /// physical-forward protocol determines any lower-level call count.
    pub encoder_owner_attempts: u64,
    pub head_attempts: u64,
    /// Bounds the attempted heads; early refusals may execute fewer products.
    pub head_products_bound: u64,
    /// Original execute window, including validation. Excludes cold load.
    pub elapsed_nanos: u128,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellActionHeadBatchResultV1 {
    pub binding_digest: Digest32,
    /// The full group request digest owns the one shared Encoder cost. Do not
    /// duplicate that cost when attributing this member's marginal readout.
    pub shared_work_digest: Digest32,
    pub outcome: Result<CellHeadOutputV1, CellHeadError>,
    pub head_attempts: u64,
    pub head_products_bound: u64,
    pub elapsed_nanos: u128,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellActionHeadBatchAttemptV1 {
    pub profile: &'static str,
    pub binding_digest: Digest32,
    pub request_id: StableId,
    pub request_digest: Option<Digest32>,
    /// One retained Arc from the real private batch, not an Encoder capability.
    pub features: Option<CellActionHeadFeaturesV1>,
    pub outcome: Result<Vec<CellActionHeadBatchResultV1>, CellActionHeadErrorV1>,
    /// A retained original receipt; reading/replaying it is not another charge.
    pub cost: CellActionHeadBatchCostV1,
    pub authority: AuthorityPosture,
}
