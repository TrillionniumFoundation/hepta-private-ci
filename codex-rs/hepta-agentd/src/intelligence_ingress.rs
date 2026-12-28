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
use crate::AgentdProductEvaluationV1;
use crate::AgentdPublishedRunStartV1;

#[path = "intelligence_ingress_authoritative.rs"]
mod authoritative;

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

/// In-process product material required by the configured ObjectiveStart path.
///
/// The provider carries an already-published ProductRunner qualification and a
/// fresh evaluator use-attestation. This object has no wire deserializer and
/// cannot construct a private receipt seal or grant FinalUse authority.
pub struct AgentdProductQualifiedInvocationV1 {
    pub invocation: AgentdIntelligenceInvocationV1,
    pub evaluation: AgentdProductEvaluationV1,
}

/// Product evidence and the same owner-prepared bytes for an explicit physical route.
/// Ordinary configured providers retain their existing qualified interface.
pub struct AgentdPhysicalProductQualifiedInvocationV1 {
    pub qualified: AgentdProductQualifiedInvocationV1,
    pub prompt: crate::AgentdIntelligencePromptDeliveryV1,
}

/// Qualified result carried by the original bounded invocation context.
/// Existing providers use the explicit non-semantic constructor.
pub struct AgentdContextualQualifiedInvocationV1 {
    pub(crate) qualified: AgentdProductQualifiedInvocationV1,
    pub(crate) prediction: Option<crate::SoftwarePredictionObservationV1>,
}

impl AgentdContextualQualifiedInvocationV1 {
    pub fn without_semantics(qualified: AgentdProductQualifiedInvocationV1) -> Self {
        Self {
            qualified,
            prediction: None,
        }
    }

    #[cfg(unix)]
    pub(crate) fn with_prediction(
        qualified: AgentdProductQualifiedInvocationV1,
        prediction: crate::SoftwarePredictionObservationV1,
    ) -> Self {
        Self {
            qualified,
            prediction: Some(prediction),
        }
    }
}

pub struct AgentdContextualPhysicalInvocationV1 {
    pub(crate) qualified: AgentdContextualQualifiedInvocationV1,
    pub(crate) prompt: crate::AgentdIntelligencePromptDeliveryV1,
}

impl AgentdContextualPhysicalInvocationV1 {
    pub fn without_semantics(value: AgentdPhysicalProductQualifiedInvocationV1) -> Self {
        Self {
            qualified: AgentdContextualQualifiedInvocationV1::without_semantics(value.qualified),
            prompt: value.prompt,
        }
    }
}

impl AgentdIntelligenceInvocationV1 {
    pub(crate) fn validate(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<(), AgentdError> {
        let snapshot = &record.snapshot;
        if self.request.run_id != snapshot.run_id
            || self.request.snapshot.objective_digest() != snapshot.objective_digest
            || self.request.snapshot.authority_epoch() != snapshot.authority_epoch
            || self.request.snapshot.body_generation().get() != snapshot.generation
            || self.request.legal_candidates.state_digest != snapshot.objective_digest
            || identity.spawn_generation.checked_add(1) != Some(snapshot.generation)
            || snapshot.fence_digest.to_string()
                != crate::state::objective_run_fence(identity, snapshot.generation)
        {
            return Err(AgentdError::Invalid(
                "canonical intelligence invocation does not match the durable RunStart identity"
                    .to_string(),
            ));
        }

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

/// Host-selected neural execution contract. Request data cannot select this profile.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AgentdCanonicalNeuralProfileV1 {
    /// Existing in-process Sparse inputs, validated by the canonical owner pipeline.
    SuppliedSparse,
    /// The original committed Cell journal and scoring owner are required.
    /// Missing owners, scope mismatches and stage failures never select another profile.
    CommittedCell,
}

/// Composition seam for the seven canonical intelligence owners.
///
/// Implementations are host-owned and must derive current stage inputs from
/// their authoritative owners. Request/wire callers cannot provide this object
/// and therefore cannot substitute policy, model, artifact, trust, currentness,
/// signer evidence, or learning-ledger predecessor inputs.
pub trait AgentdIntelligenceInvocationProviderV1: Send + Sync {
    /// Legacy composition interface. Configured ObjectiveStart does not call it.
    fn build(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError>;

    /// Borrow the actual immutable publication facts at a trusted host boundary.
    /// This compatibility builder alone does not satisfy product qualification.
    fn build_published(
        &self,
        published: &AgentdPublishedRunStartV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.build(published.identity(), published.record())
    }

    /// Existing product providers retain their declared Sparse contract. A host
    /// choosing CommittedCell must supply its original owner through the methods below.
    fn canonical_neural_profile(&self) -> AgentdCanonicalNeuralProfileV1 {
        AgentdCanonicalNeuralProfileV1::SuppliedSparse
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

    /// Supply published product evidence for this exact durable RunStart.
    ///
    /// The host call runs in the existing bounded provider worker. Implementations
    /// retrieve existing qualification material rather than execute or repeat
    /// holdout consumption here. The default rejects a provider that has not
    /// migrated; it never falls back to legacy supplied metric intervals.
    fn build_product_qualified(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdProductQualifiedInvocationV1, AgentdError> {
        Err(AgentdError::Invalid(
            "agentd.intelligence.product_qualification_required".to_string(),
        ))
    }

    /// Supply the original qualified invocation and authenticated prompt/context
    /// material for an explicitly installed physical host. No legacy fallback.
    fn build_physical_product_qualified(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdPhysicalProductQualifiedInvocationV1, AgentdError> {
        Err(AgentdError::Invalid(
            "agentd.intelligence.physical_prompt_required".to_string(),
        ))
    }

    /// The same qualified interface with the runner's retained RunStart cutoff.
    /// Ordinary existing providers retain their explicit non-semantic result.
    fn build_product_qualified_in_context(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        context: &crate::AgentdIntelligenceInvocationContextV1,
    ) -> Result<AgentdContextualQualifiedInvocationV1, AgentdError> {
        context.require_record(record)?;
        let value = self.build_product_qualified(identity, record)?;
        context.require_record(record)?;
        Ok(AgentdContextualQualifiedInvocationV1::without_semantics(
            value,
        ))
    }

    /// Receive the actual publication record and append receipt retained by the
    /// authenticated ObjectiveStart owner. The original context and product
    /// qualification remain mandatory; the default uses the existing qualified
    /// provider and never calls either legacy builder.
    fn build_published_product_qualified_in_context(
        &self,
        published: &AgentdPublishedRunStartV1<'_>,
        context: &crate::AgentdIntelligenceInvocationContextV1,
    ) -> Result<AgentdContextualQualifiedInvocationV1, AgentdError> {
        context.require_record(published.record())?;
        let value = self.build_product_qualified_in_context(
            published.identity(),
            published.record(),
            context,
        )?;
        context.require_record(published.record())?;
        Ok(value)
    }

    fn build_physical_product_qualified_in_context(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        context: &crate::AgentdIntelligenceInvocationContextV1,
    ) -> Result<AgentdContextualPhysicalInvocationV1, AgentdError> {
        context.require_record(record)?;
        let value = self.build_physical_product_qualified(identity, record)?;
        context.require_record(record)?;
        Ok(AgentdContextualPhysicalInvocationV1::without_semantics(
            value,
        ))
    }

    /// Carry the same immutable publication facts into a physical qualified
    /// provider. The runner retains the original writer and absolute cutoff;
    /// the returned prompt must still bind the exact qualified request.
    fn build_published_physical_product_qualified_in_context(
        &self,
        published: &AgentdPublishedRunStartV1<'_>,
        context: &crate::AgentdIntelligenceInvocationContextV1,
    ) -> Result<AgentdContextualPhysicalInvocationV1, AgentdError> {
        context.require_record(published.record())?;
        let value = self.build_physical_product_qualified_in_context(
            published.identity(),
            published.record(),
            context,
        )?;
        context.require_record(published.record())?;
        Ok(value)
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
