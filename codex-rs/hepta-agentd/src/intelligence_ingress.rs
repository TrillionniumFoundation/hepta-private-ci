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
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::CanonicalPolicyProfileV1;
use codex_hepta_intuition::ScoringCommitmentV2;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceMemoryInputsV1;
use crate::AgentdIntelligenceMemoryInputsV2;
use crate::AgentdIntelligenceOwnerInputsV1;
use crate::intelligence_product::AgentdIntelligenceOwnerInputsV2;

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
}

impl AgentdIntelligenceInvocationV1 {
    pub(crate) fn validate(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<(), AgentdError> {
        validate_invocation(
            identity,
            record,
            &self.request,
            &self.inputs.intuition_request,
            self.intuition_product.as_ref(),
        )
    }
}

/// Host-owned invocation with an explicit original or live local-model route.
/// The wire protocol and caller's Objective payload cannot construct its source.
pub enum AgentdIntelligenceInvocationV2 {
    Legacy(Box<AgentdIntelligenceInvocationV1>),
    CurrentMemory(Box<AgentdIntelligenceMemoryInvocationV1>),
    CurrentMemoryContext(Box<AgentdIntelligenceMemoryInvocationV2>),
}

pub struct AgentdIntelligenceMemoryInvocationV1 {
    pub request: CanonicalIntelligenceRunRequestV1,
    pub inputs: AgentdIntelligenceMemoryInputsV1,
    pub intuition_product: Option<AgentdIntuitionProductInvocationV1>,
}

/// Host-owned current Memory and Prompt/Context V2 invocation.
pub struct AgentdIntelligenceMemoryInvocationV2 {
    pub request: CanonicalIntelligenceRunRequestV1,
    pub inputs: AgentdIntelligenceMemoryInputsV2,
    pub intuition_product: Option<AgentdIntuitionProductInvocationV1>,
}

impl From<AgentdIntelligenceInvocationV1> for AgentdIntelligenceInvocationV2 {
    fn from(value: AgentdIntelligenceInvocationV1) -> Self {
        Self::Legacy(Box::new(value))
    }
}

impl AgentdIntelligenceInvocationV2 {
    pub(crate) fn require_memory_turn_plan(
        &self,
        objective: &crate::AgentdPublishedObjectiveInputV1<'_>,
    ) -> Result<(), AgentdError> {
        let Self::CurrentMemoryContext(value) = self else {
            return Err(AgentdError::Protocol(
                "canonical Memory turn requires its original current Prompt/Context source"
                    .to_owned(),
            ));
        };
        objective
            .require_memory_turn_prompt(&value.inputs.prompt_source)
            .map_err(|error| AgentdError::Protocol(format!("canonical turn request plan: {error}")))
    }

    pub(crate) fn validate(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<(), AgentdError> {
        match self {
            Self::Legacy(value) => value.validate(identity, record),
            Self::CurrentMemoryContext(value) => validate_invocation(
                identity,
                record,
                &value.request,
                &value.inputs.intuition_request,
                value.intuition_product.as_ref(),
            ),
            Self::CurrentMemory(value) => validate_invocation(
                identity,
                record,
                &value.request,
                &value.inputs.intuition_request,
                value.intuition_product.as_ref(),
            ),
        }
    }

    pub(crate) fn into_parts(
        self,
    ) -> (
        CanonicalIntelligenceRunRequestV1,
        AgentdIntelligenceOwnerInputsV2,
        Option<AgentdIntuitionProductInvocationV1>,
    ) {
        match self {
            Self::Legacy(value) => (
                value.request,
                AgentdIntelligenceOwnerInputsV2::Legacy(Box::new(value.inputs)),
                value.intuition_product,
            ),
            Self::CurrentMemoryContext(value) => (
                value.request,
                AgentdIntelligenceOwnerInputsV2::CurrentMemoryContext(Box::new(value.inputs)),
                value.intuition_product,
            ),
            Self::CurrentMemory(value) => (
                value.request,
                AgentdIntelligenceOwnerInputsV2::CurrentMemory(Box::new(value.inputs)),
                value.intuition_product,
            ),
        }
    }
}

fn validate_invocation(
    identity: &AgentdIdentity,
    record: &RunStartRecordV1,
    request: &CanonicalIntelligenceRunRequestV1,
    intuition_request: &CalibratedDecisionRequestV1,
    intuition_product: Option<&AgentdIntuitionProductInvocationV1>,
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

    if let Some(product) = intuition_product {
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

    /// Optional host-installed Cell resource for this exact durable RunStart.
    /// This supplies no authority: State revalidates the original signed run,
    /// while the resource consumes independently selected model bytes.
    fn memory_cells_for_run_start(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<Option<std::sync::Arc<crate::AgentdMemoryCellRunV1>>, AgentdError> {
        Ok(None)
    }

    /// Called by the signed ObjectiveStart route after publication and current
    /// trust revalidation. The source and selected profile come from that real
    /// owner, so implementations can derive their Objective stage without
    /// reconstructing either from a run ID or a later ContextPlan.
    ///
    /// Other stage inputs still require their own authoritative producers.
    /// This view supplies no legal action support, task utility, model state,
    /// Context profile or use authority. Existing providers retain their exact
    /// `build` behavior until they explicitly consume the published material.
    fn build_from_published_objective(
        &self,
        identity: &AgentdIdentity,
        objective: &crate::AgentdPublishedObjectiveInputV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.build(identity, objective.record())
    }

    /// Actual ObjectiveStart caller entry. A host with a live model owner may
    /// return CurrentMemory inputs without manufacturing legacy drive vectors.
    /// Existing providers keep their original published-input delegation and
    /// error order. Neither branch supplies missing utility or Context inputs.
    fn build_with_owner_sources(
        &self,
        identity: &AgentdIdentity,
        objective: &crate::AgentdPublishedObjectiveInputV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV2, AgentdError> {
        self.build_from_published_objective(identity, objective)
            .map(AgentdIntelligenceInvocationV2::from)
    }

    /// Confirm the host's retained request after the original final admission.
    /// Target thread, user input and retrieval query must come from this host's
    /// real request composition. The daemon derives none of them from a run ID,
    /// a Bellman target or a Context digest. This runs in the original bounded
    /// owner worker and grants no provider/content authority. The caller still
    /// resolves the actual App Server thread and constructs its original weak
    /// Memory source independently. The returned values must exactly equal the
    /// immutable plan bound to the original Prompt owner before preparation;
    /// this callback cannot introduce or replace a request after admission.
    fn memory_turn_input_from_admitted(
        &self,
        _identity: &AgentdIdentity,
        _objective: &crate::AgentdPublishedObjectiveInputV1<'_>,
        _prepared: &crate::PreparedAgentdIntelligenceRunV1,
    ) -> Result<crate::AgentdObjectiveMemoryTurnInputV1, AgentdError> {
        Err(AgentdError::Protocol(
            "canonical Objective Memory turn input producer is unavailable".to_owned(),
        ))
    }
}
