//! One bounded dual action-head proposal from actual owner batches.
//! Descriptive source groups are not grants. The enclosing host must authorize
//! preprocessing and use the separate original strict journal for durable use.
use crate::CellExecutionError as E;
use crate::CellHeadArtifactV1;
use crate::CellHeadUpdateDatasetV1;
use crate::CellHeadUpdatePlanV1;
use crate::CellUpdateBudgetV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::time::Instant;

#[path = "cell_head_dual_update_binding.rs"]
mod binding;
pub use binding::CELL_HEAD_DUAL_FEATURE_BINDING_PROFILE_V1;
pub use binding::CELL_HEAD_DUAL_FEATURE_INPUT_RECIPE_V1;
pub use binding::CellHeadDualFeatureBindingV1;
pub use binding::CellHeadDualFeatureSpecV1;
#[path = "cell_head_dual_update_data.rs"]
mod data;
#[path = "cell_head_dual_update_material.rs"]
pub(crate) mod material;
#[path = "cell_head_dual_update_request.rs"]
pub(crate) mod request;
#[path = "cell_head_dual_update_retention.rs"]
mod retention;

pub use data::CellHeadDualSourceGroupV1;
pub use request::CellHeadDualActionMaskV1;
pub use request::CellHeadDualUpdateRequestV1;

pub const CELL_HEAD_DUAL_SOURCE_UPDATE_PROFILE_V1: &str =
    "cell-head-dual-action-only-source-retention-update-v1";

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadDualUpdateCandidateV1 {
    pub request_digest: Digest32,
    pub dataset_digest: Digest32,
    pub action_mask_digest: Digest32,
    pub candidate_generation: Generation,
    pub candidate_artifact_digest: Digest32,
    /// Exact increasing indices under the new dense mask, never old scalar IDs.
    pub changed_scalar_indices: Vec<u32>,
    pub executed_steps: u64,
    pub elapsed_micros: u64,
    pub internal_payload_bytes_bound: u64,
    pub authority: AuthorityPosture,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellHeadDualUpdateOutcomeV1 {
    NoUpdate,
    Candidate(Box<CellHeadDualUpdateCandidateV1>),
}

/// Direct observations of the original numerical API, not an interval proof.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadDualNumericalObservationV1 {
    pub training_digest: Digest32,
    pub plan_digest: Digest32,
    pub training_rows: usize,
    pub solver_payload_bytes_bound: u64,
    pub solver_multiply_adds: u64,
    pub fit_elapsed_nanos: u128,
    pub solver_elapsed_nanos: u128,
    pub freeze_elapsed_nanos: u128,
    pub condition_estimate_bits: u64,
    pub maximum_relative_residual_bits: u64,
    pub maximum_parameter_delta_q24: i64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadDualUpdateAttemptReceiptV1 {
    pub request_digest: Digest32,
    pub dataset_digest: Digest32,
    pub parent_head_digest: Digest32,
    pub fit_attempted: bool,
    /// Includes failed fitter calls; no numerical success is inferred from it.
    pub fitter_call_elapsed_nanos: u128,
    pub numerical: Option<CellHeadDualNumericalObservationV1>,
    /// A separate exact margin program; never a ridge fit receipt.
    pub program: Option<crate::CellHeadGatedProgramObservationV1>,
    pub parent_retention_evaluations_attempted: u32,
    pub candidate_retention_evaluations_attempted: u32,
    pub elapsed_nanos: u128,
    pub result: Result<CellHeadDualUpdateOutcomeV1, E>,
    pub authority: AuthorityPosture,
}
#[derive(Default)]
struct Calls {
    fit_attempted: bool,
    fitter_nanos: u128,
    numerical: Option<CellHeadDualNumericalObservationV1>,
    program: Option<crate::CellHeadGatedProgramObservationV1>,
    parent_retention: u32,
    candidate_retention: u32,
}

pub struct CellHeadDualUpdateLearnerV1<'a> {
    parent: &'a CellHeadArtifactV1,
    binding: &'a CellHeadDualFeatureBindingV1,
    data: &'a CellHeadUpdateDatasetV1,
    plan: &'a CellHeadUpdatePlanV1,
    material: material::Material,
    material_bytes: Vec<u8>,
    base: Digest32,
    dataset: Digest32,
    mask: CellHeadDualActionMaskV1,
    retention_groups: Vec<usize>,
    steps: u64,
    payload: u64,
    attempt: Option<CellHeadDualUpdateAttemptReceiptV1>,
    artifact: Option<CellHeadArtifactV1>,
}
impl CellHeadDualUpdateLearnerV1<'_> {
    pub fn dataset_digest(&self) -> Digest32 {
        self.dataset
    }
    pub fn dataset_bytes(&self) -> u64 {
        self.material_bytes.len() as u64
    }
    pub fn proposal_base_digest(&self) -> Digest32 {
        self.base
    }
    pub fn action_mask(&self) -> CellHeadDualActionMaskV1 {
        self.mask
    }
    pub fn steps_bound(&self) -> u64 {
        self.steps
    }
    /// Conservative owned payload components, not allocator overhead or RSS.
    /// Borrowed inputs and construction/canonicalization storage are host costs.
    pub fn internal_payload_bytes_bound(&self) -> u64 {
        self.payload
    }
    pub fn candidate_artifact(&self) -> Option<&CellHeadArtifactV1> {
        self.artifact.as_ref()
    }
    pub fn attempt_receipt(&self) -> Option<&CellHeadDualUpdateAttemptReceiptV1> {
        self.attempt.as_ref()
    }
    pub(crate) fn admission_parts(
        &self,
    ) -> (&CellHeadArtifactV1, &CellHeadDualFeatureBindingV1, &[u8]) {
        (self.parent, self.binding, &self.material_bytes)
    }

    pub fn request(
        &self,
        proposal_id: StableId,
        budget: CellUpdateBudgetV1,
    ) -> Result<CellHeadDualUpdateRequestV1, E> {
        let r = CellHeadDualUpdateRequestV1 {
            proposal_id,
            objective_profile: self.material.objective.clone(),
            scope: self.data.scope.clone(),
            base_binding_digest: self.base,
            source_frontier: self.data.source_frontier,
            dataset_digest: self.dataset,
            dataset_bytes: self.dataset_bytes(),
            credit_profile_digest: self.data.credit_profile_digest,
            action_mask: self.mask,
            from_generation: self.parent.head().generation(),
            candidate_generation: self
                .parent
                .head()
                .generation()
                .next()
                .map_err(|_| E::InvalidInput)?,
            budget,
        };
        self.check_request(&r)?;
        Ok(r)
    }
    pub(crate) fn check_request(&self, r: &CellHeadDualUpdateRequestV1) -> Result<(), E> {
        request::encode(r)?;
        if r.objective_profile != self.material.objective
            || r.scope != self.data.scope
            || r.base_binding_digest != self.base
            || r.source_frontier != self.data.source_frontier
            || r.dataset_digest != self.dataset
            || r.dataset_bytes != self.dataset_bytes()
            || r.credit_profile_digest != self.data.credit_profile_digest
            || r.action_mask != self.mask
            || r.from_generation != self.parent.head().generation()
            || r.budget.maximum_steps < self.steps
            || r.budget.maximum_working_bytes < self.payload
        {
            return Err(E::InvalidInput);
        }
        Ok(())
    }

    /// One original in-memory attempt; this never supplies a durable permit.
    pub fn propose(
        &mut self,
        r: &CellHeadDualUpdateRequestV1,
    ) -> Result<CellHeadDualUpdateOutcomeV1, E> {
        let start = Instant::now();
        let fingerprint = r.digest()?;
        if let Some(old) = &self.attempt {
            return if old.request_digest == fingerprint {
                old.result.clone()
            } else {
                Err(E::CommitConflict)
            };
        }
        self.check_request(r)?;
        let mut calls = Calls::default();
        let result = self.fit(r, start, &mut calls);
        let decision = match u64::try_from(start.elapsed().as_micros()) {
            Err(_) => Err(E::CapacityExceeded),
            Ok(elapsed) if elapsed > r.budget.maximum_elapsed_micros => Err(E::DeadlineExceeded),
            Ok(elapsed) => result.map(|(mut outcome, artifact)| {
                if let CellHeadDualUpdateOutcomeV1::Candidate(c) = &mut outcome {
                    c.elapsed_micros = elapsed;
                }
                self.artifact = artifact;
                outcome
            }),
        };
        self.attempt = Some(CellHeadDualUpdateAttemptReceiptV1 {
            request_digest: fingerprint,
            dataset_digest: self.dataset,
            parent_head_digest: self.parent.head().head_digest(),
            fit_attempted: calls.fit_attempted,
            fitter_call_elapsed_nanos: calls.fitter_nanos,
            numerical: calls.numerical,
            program: calls.program,
            parent_retention_evaluations_attempted: calls.parent_retention,
            candidate_retention_evaluations_attempted: calls.candidate_retention,
            elapsed_nanos: start.elapsed().as_nanos(),
            result: decision.clone(),
            authority: AuthorityPosture::DENY_ALL,
        });
        decision
    }
}
fn elapsed(start: Instant, maximum: u64) -> Result<(), E> {
    if start.elapsed().as_micros() > u128::from(maximum) {
        Err(E::DeadlineExceeded)
    } else {
        Ok(())
    }
}
#[cfg(test)]
#[path = "cell_head_dual_update_tests.rs"]
mod tests;
