//! Host-owned canonical intelligence invocation at the existing ObjectiveStart boundary.
//!
//! The daemon wire carries the authenticated objective. It never carries the
//! seven owners' internal profiles, model state, current artifacts, trust
//! material, policy evidence, or ledger predecessor. A composition owner derives
//! those inputs from the already-durable RunStart record and the current owner
//! generation.

use codex_hepta_intelligence::CanonicalIntelligenceError;
use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_intelligence::IntuitionQualificationEvidenceV2;
use codex_hepta_intelligence::build_legal_candidates;
use codex_hepta_intuition::AssignmentCommitmentV2;
use codex_hepta_intuition::CanonicalPolicyProfileV1;
use codex_hepta_intuition::ScoringCommitmentV2;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceOwnerInputsV1;

#[path = "intelligence_ingress_authoritative.rs"]
mod authoritative;
#[path = "intelligence_ingress_evaluation_profile.rs"]
mod evaluation_profile;
pub use evaluation_profile::AgentdSource16dEvaluationInvocationProviderV1;
pub use evaluation_profile::AgentdSource16dEvaluationInvocationV1;
pub(crate) use evaluation_profile::RegisteredIntelligenceInvocationProviderV1;
pub(crate) use evaluation_profile::CellInvocationMaterialV1;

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
    /// The ObjectiveStart Generator signs the original Decision payload using
    /// agentd_intelligence_decision_snapshot_digest_v1(record, request.snapshot.digest()).
    /// A canonical-only or different RunStart signature is refused, never rewritten.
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
}

impl AgentdIntelligenceInvocationV1 {
    pub(crate) fn validate(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<(), AgentdError> {
        validate_request_identity(&self.request, identity, record)?;
        let snapshot = &record.snapshot;

        if let Some(product) = &self.intuition_product {
            let request = &self.inputs.intuition_request;
            if request.objective_digest != snapshot.objective_digest
                || product.profile.policy_digest != request.policy_digest
                || product.scoring.policy_digest != request.policy_digest
                || product.profile.objective_class_digest != request.objective_class_digest
                || product.profile.generation != request.policy_generation
                || product.scoring.policy_generation.get() != request.policy_generation
                || product.profile.calibration_artifact_digest
                    != request.calibration.artifact_digest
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
        Ok(())
    }
}

fn validate_request_identity(
    request: &CanonicalIntelligenceRunRequestV1,
    identity: &AgentdIdentity,
    record: &RunStartRecordV1,
) -> Result<(), AgentdError> {
    let snapshot = &record.snapshot;
    if request.run_id != snapshot.run_id
        || request.snapshot.objective_digest() != snapshot.objective_digest
        || request.snapshot.authority_epoch() != snapshot.authority_epoch
        || request.snapshot.body_generation().get() != snapshot.generation
        || request.legal_candidates.state_digest != snapshot.objective_digest
        || identity.spawn_generation.checked_add(1) != Some(snapshot.generation)
        || snapshot.fence_digest.to_string()
            != crate::state::objective_run_fence(identity, snapshot.generation)
    {
        return Err(AgentdError::Invalid(
            "canonical intelligence invocation does not match the durable RunStart identity"
                .to_string(),
        ));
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
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        Err(AgentdError::Invalid(
            "canonical intelligence provider requires published RunStart facts".to_string(),
        ))
    }

    /// Receive the original authenticated publication, including its replay receipt.
    /// Existing identity/record providers retain their build implementation.
    /// A publication-aware provider overrides this method; direct legacy calls
    /// then refuse unless that provider also explicitly implements build.
    fn build_published(
        &self,
        published: &crate::AgentdPublishedRunStartV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.build(published.identity(), published.record())
    }

    /// Open the original run's Cell journal/witness and authenticated control,
    /// readback and scoring owners. Missing deployment bindings cannot fall back
    /// to caller drive vectors or precomputed policy scores.
    fn cell_stage(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<Box<dyn crate::AgentdCellStageV1>, AgentdError> {
        Err(AgentdError::Invalid(
            "agentd.intelligence.committed_cell_owner_required".to_string(),
        ))
    }

    /// Select one typed committed state for the canonical neural stage. The
    /// default preserves existing Sparse providers without changing their API.
    /// MEM hosts must install their original result, journal, clock and scorer.
    fn canonical_cell_stage(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<crate::AgentdCanonicalCellStageV2, AgentdError> {
        self.cell_stage(identity, record)
            .map(crate::AgentdCanonicalCellStageV2::Sparse)
    }

    /// Explicit outer version for a fixed two-state readset. Existing providers
    /// keep their V2 behavior; no default combined owner/scorer is installed.
    fn canonical_cell_stage_v3(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<crate::AgentdCanonicalCellStageV3, AgentdError> {
        self.canonical_cell_stage(identity, record)
            .map(crate::AgentdCanonicalCellStageV3::Single)
    }

    /// Supply the selected candidate's independently signed evaluation after
    /// context compilation. `None` preserves prebuilt evaluation compatibility;
    /// an installed port's failure never falls back to another candidate.
    fn selected_evaluation(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<Option<Box<dyn crate::AgentdSelectedEvaluationPortV1>>, AgentdError> {
        Ok(None)
    }
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use super::*;

    #[test]
    fn repository_supplies_separated_authoritative_provider_composition() {
        let provider = AgentdIntelligenceInvocationV1::authoritative_provider(
            |_, _| {
                Err(AgentdError::Invalid(
                    "request owner unavailable".to_string(),
                ))
            },
            |_, _| {
                Err(AgentdError::Invalid(
                    "objective owner unavailable".to_string(),
                ))
            },
            |_, _| {
                Err(AgentdError::Invalid(
                    "utility owner unavailable".to_string(),
                ))
            },
            |_, _| Err(AgentdError::Invalid("neuron owner unavailable".to_string())),
            |_, _| Err(AgentdError::Invalid("prompt owner unavailable".to_string())),
            |_, _| {
                Err(AgentdError::Invalid(
                    "intuition owner unavailable".to_string(),
                ))
            },
            |_, _| {
                Err(AgentdError::Invalid(
                    "context owner unavailable".to_string(),
                ))
            },
            |_, _| {
                Err(AgentdError::Invalid(
                    "evaluation owner unavailable".to_string(),
                ))
            },
        );
        let _: Arc<dyn AgentdIntelligenceInvocationProviderV1> = provider;
    }
}

/// Commit to the exact owner request without granting admission or effect authority.
/// Candidate order is canonicalized by the existing bounded legal-set validator.
pub(crate) fn canonical_intelligence_request_digest_v1(
    request: &CanonicalIntelligenceRunRequestV1,
) -> Result<Digest32, CanonicalIntelligenceError> {
    let legal = build_legal_candidates(request.legal_candidates.clone())?;
    let run_id = request.run_id.as_str().as_bytes();
    let run_id_len =
        u32::try_from(run_id.len()).map_err(|_| CanonicalIntelligenceError::Arithmetic)?;
    let mut bytes = b"hepta.agentd.canonical-intelligence-request.v1\0".to_vec();
    bytes.extend_from_slice(&run_id_len.to_be_bytes());
    bytes.extend_from_slice(run_id);
    bytes.extend_from_slice(request.snapshot.digest().as_array());
    bytes.extend_from_slice(legal.candidate_set_digest.as_array());
    for value in [
        request.budget.total_micros,
        request.budget.objective_micros,
        request.budget.utility_micros,
        request.budget.neural_micros,
        request.budget.prompt_micros,
        request.budget.intuition_micros,
        request.budget.context_micros,
        request.budget.evaluation_micros,
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    Ok(Digest32::of_bytes(&bytes))
}
