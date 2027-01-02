//! Join an independently admitted selection to the original policy-byte plan.
//!
//! The generic selection carries candidate names and artifact digests. This
//! boundary additionally requires the private product artifact plan that was
//! frozen into the evaluated estimand. It creates no artifact registry entry,
//! task-use permission, worker receipt, Gaussian genesis or route transition.

use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;

use crate::EvaluationClaimScopeV1;
use crate::ProductArtifactEvaluationPlanV1;
use crate::ProductArtifactIdentityV1;
use crate::SelfEvolutionSelectionClockV1;

use super::SelfEvolutionSelectionError;
use super::VerifiedSelfEvolutionSelectionV1;

/// A current selection whose complete policy identities match its evaluated
/// product plan. Construction is restricted to the exact-plan join below.
/// Runtime/adapter identities retain the trusted execution owner's meaning;
/// this value does not prove that a supplied adapter executed those bytes.
#[derive(Clone, Debug)]
pub struct ArtifactBoundSelfEvolutionSelectionV1 {
    selection: VerifiedSelfEvolutionSelectionV1,
    candidate: ProductArtifactIdentityV1,
    baseline: ProductArtifactIdentityV1,
}

impl ArtifactBoundSelfEvolutionSelectionV1 {
    #[must_use]
    pub fn selection(&self) -> &VerifiedSelfEvolutionSelectionV1 {
        &self.selection
    }

    #[must_use]
    pub fn candidate_identity(&self) -> ProductArtifactIdentityV1 {
        self.candidate
    }

    #[must_use]
    pub fn baseline_identity(&self) -> ProductArtifactIdentityV1 {
        self.baseline
    }

    /// Use a fresh host sample and the original live trust before every later
    /// consumer. The clock projects Unix microseconds; it is not a Cell's
    /// CLOCK_BOOTTIME domain and cannot supply an observation-history delta.
    pub fn revalidate_current(
        &self,
        verifier: &LearningEvidenceVerifierV1,
        clock: SelfEvolutionSelectionClockV1,
    ) -> Result<(), SelfEvolutionSelectionError> {
        self.selection
            .revalidate_current(verifier, clock.evidence_unix_micros())
    }
}

/// Join an opaque original selection to the private artifact plan that bound
/// the evaluator's frozen estimand. Reject same-name/different-byte models,
/// generation drift, a different runtime/adapter plan and baseline substitution.
///
/// The generic admission has already checked longitudinal evidence, dataset
/// membership and independent roles. Its signed frozen-plan digest must equal
/// this exact product plan. No generic receipt or caller-supplied digest can
/// substitute for either opaque input. Artifact/current-use authorities and the
/// actual task owner must still admit the later load, seed and committed use.
pub fn bind_self_evolution_artifacts_v1(
    selection: VerifiedSelfEvolutionSelectionV1,
    plan: &ProductArtifactEvaluationPlanV1,
    verifier: &LearningEvidenceVerifierV1,
    clock: SelfEvolutionSelectionClockV1,
) -> Result<ArtifactBoundSelfEvolutionSelectionV1, SelfEvolutionSelectionError> {
    selection.revalidate_current(verifier, clock.evidence_unix_micros())?;
    let receipt = selection.receipt();
    let frozen = &plan.product_plan().frozen_plan;
    let candidate = plan.candidate_identity();
    let baseline = plan.baseline_identity();
    if frozen.claim_scope != EvaluationClaimScopeV1::SystemLongitudinal
        || receipt.frozen_plan_digest != frozen.plan_digest
        || receipt.objective_digest != frozen.objective_digest
        || receipt.dataset_digest != frozen.dataset_digest
        || receipt.candidate_id != frozen.candidate_id
        || receipt.predecessor_id != frozen.baseline_id
        || receipt.no_change_baseline_id != frozen.baseline_id
        || receipt.candidate_generation != candidate.generation
        || receipt.predecessor_generation != baseline.generation
        || receipt.candidate_artifact_digest != candidate.payload_digest
        || receipt.predecessor_artifact_digest != baseline.payload_digest
        || receipt.no_change_baseline_digest != baseline.payload_digest
    {
        return Err(SelfEvolutionSelectionError::BindingMismatch);
    }
    Ok(ArtifactBoundSelfEvolutionSelectionV1 {
        selection,
        candidate,
        baseline,
    })
}

#[cfg(test)]
#[path = "self_evolution_artifact_tests.rs"]
mod tests;
