//! Host-owned canonical intelligence invocation at the existing ObjectiveStart boundary.
//!
//! The daemon wire carries the authenticated objective. It never carries the
//! seven owners' internal profiles, model state, current artifacts, trust
//! material, policy evidence, or ledger predecessor. A composition owner derives
//! those inputs from the already-durable RunStart record and the current owner
//! generation.

use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_intelligence::IntuitionQualificationEvidenceV2;
use codex_hepta_intuition::AssignmentCommitmentV2;
use codex_hepta_intuition::CanonicalPolicyProfileV1;
use codex_hepta_intuition::ScoringCommitmentV2;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceOwnerInputsV1;

/// Host-owned authenticated product material for the intuition stage.
///
/// This value is built by the same trusted invocation provider that supplies the
/// seven canonical owner inputs. Request/wire callers cannot choose a policy
/// profile, signer evidence, assignment draw, or learning-ledger predecessor.
pub struct AgentdIntuitionProductInvocationV1 {
    pub profile: CanonicalPolicyProfileV1,
    pub scoring: ScoringCommitmentV2,
    pub assignment: AssignmentCommitmentV2,
    pub completeness_evidence: SignedLearningEvidenceV1,
    pub profile_qualification_evidence: SignedLearningEvidenceV1,
    pub runtime_evidence: SignedLearningEvidenceV1,
    pub expected_ledger_head: Digest32,
    pub decision_evidence: Option<SignedLearningEvidenceV1>,
}

impl AgentdIntuitionProductInvocationV1 {
    #[must_use]
    pub fn qualification(&self) -> IntuitionQualificationEvidenceV2<'_> {
        IntuitionQualificationEvidenceV2 {
            completeness: &self.completeness_evidence,
            profile_qualification: &self.profile_qualification_evidence,
            runtime: &self.runtime_evidence,
        }
    }
}

pub struct AgentdIntelligenceInvocationV1 {
    pub request: CanonicalIntelligenceRunRequestV1,
    pub inputs: AgentdIntelligenceOwnerInputsV1,
    /// `None` is explicit compatibility mode and is accepted only when no
    /// intuition product host is attached to Agentd.
    pub intuition_product: Option<AgentdIntuitionProductInvocationV1>,
    /// Actual original live producer result. It is captured beside the original
    /// policy input and carried across authenticated policy commit, never read
    /// from model-visible objective or outcome fields.
    pub semantic_prediction: Option<crate::SoftwarePredictionObservationV1>,
}

impl AgentdIntelligenceInvocationV1 {
    pub(crate) fn validate(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<(), AgentdError> {
        validate_invocation_parts(
            &self.request,
            &self.inputs.intuition_request,
            self.intuition_product.as_ref(),
            self.semantic_prediction.as_ref(),
            identity,
            record,
        )?;
        if let Some(readiness) = &self.inputs.bounded_execution_readiness {
            if self.intuition_product.is_none() || self.inputs.signed_evaluation.is_some() {
                return Err(AgentdError::Invalid(
                    "bounded execution purpose cannot substitute independent selection".into(),
                ));
            }
            readiness
                .binding
                .require_invocation(&self.request, &self.inputs.intuition_request)
                .map_err(|error| AgentdError::Invalid(error.to_string()))?;
            readiness
                .binding
                .require_prediction(self.semantic_prediction.as_ref().ok_or_else(|| {
                    AgentdError::Invalid(
                        "bounded readiness requires the actual live prediction".into(),
                    )
                })?)
                .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        }
        Ok(())
    }
}

pub(crate) fn validate_invocation_parts(
    canonical_request: &CanonicalIntelligenceRunRequestV1,
    intuition_request: &codex_hepta_intuition::CalibratedDecisionRequestV1,
    product: Option<&AgentdIntuitionProductInvocationV1>,
    prediction: Option<&crate::SoftwarePredictionObservationV1>,
    identity: &AgentdIdentity,
    record: &RunStartRecordV1,
) -> Result<(), AgentdError> {
    let snapshot = &record.snapshot;
    if canonical_request.run_id != snapshot.run_id
        || canonical_request.snapshot.objective_digest() != snapshot.objective_digest
        || canonical_request.snapshot.authority_epoch() != snapshot.authority_epoch
        || canonical_request.snapshot.body_generation().get() != snapshot.generation
        || canonical_request.legal_candidates.state_digest != snapshot.objective_digest
        || identity.spawn_generation.checked_add(1) != Some(snapshot.generation)
        || snapshot.fence_digest.to_string()
            != crate::state::objective_run_fence(identity, snapshot.generation)
    {
        return Err(AgentdError::Invalid(
            "canonical intelligence invocation does not match the durable RunStart identity"
                .to_string(),
        ));
    }

    if let Some(product) = product {
        let request = intuition_request;
        if request.objective_digest != snapshot.objective_digest
            || product.profile.policy_digest != request.policy_digest
            || product.scoring.policy_digest != request.policy_digest
            || product.profile.objective_class_digest != request.objective_class_digest
            || product.profile.generation != request.policy_generation
            || product.scoring.policy_generation.get() != request.policy_generation
            || product.profile.calibration_artifact_digest != request.calibration.artifact_digest
            || product.profile.ood_artifact_digest != request.ood.artifact_digest
        {
            return Err(AgentdError::Invalid(
                "intuition product material does not match the durable canonical invocation"
                    .to_string(),
            ));
        }
        for evidence in [
            &product.completeness_evidence,
            &product.profile_qualification_evidence,
            &product.runtime_evidence,
        ] {
            if evidence.objective_digest != request.objective_digest {
                return Err(AgentdError::Invalid(
                    "intuition qualification evidence does not match the durable objective"
                        .to_string(),
                ));
            }
        }
        if product
            .decision_evidence
            .as_ref()
            .is_some_and(|evidence| evidence.objective_digest != request.objective_digest)
        {
            return Err(AgentdError::Invalid(
                "intuition Decision evidence does not match the durable objective".to_string(),
            ));
        }
    }
    if let Some(prediction) = prediction {
        prediction
            .require_policy_input(intuition_request)
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
    }
    Ok(())
}

/// Composition seam for the seven canonical intelligence owners.
///
/// Implementations are host-owned and must derive current stage inputs from
/// their authoritative owners. Request/wire callers cannot provide this object
/// and therefore cannot substitute policy, model, artifact, trust, currentness,
/// signer evidence, or learning-ledger predecessor inputs.
pub trait AgentdIntelligenceInvocationProviderV1: Send + Sync {
    fn build(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError>;

    /// Ordinary ObjectiveStart dispatches this method. Existing providers keep
    /// the exact V1 path; staged providers override it without inventing future
    /// predecessor digests or selected candidate identities at ingress.
    fn build_plan(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<crate::AgentdIntelligenceInvocationPlanV1, AgentdError> {
        self.build(identity, record)
            .map(crate::AgentdIntelligenceInvocationPlanV1::Prepared)
    }
}
