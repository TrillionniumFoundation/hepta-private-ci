//! Host-owned canonical intelligence invocation at the existing ObjectiveStart boundary.
//!
//! The daemon wire carries the authenticated objective. It never carries the
//! seven owners' internal profiles, model state, current artifacts, trust
//! material, policy evidence, or ledger predecessor. A composition owner derives
//! those inputs from the already-durable RunStart record and the current owner
//! generation.

use std::sync::Arc;

use codex_hepta_context_compiler::CompilationRequest;
use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_intelligence::IntuitionQualificationEvidenceV2;
use codex_hepta_intelligence_eval::EvaluationRequest;
use codex_hepta_intuition::AssignmentCommitmentV2;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::CanonicalPolicyProfileV1;
use codex_hepta_intuition::ScoringCommitmentV2;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_ndu::ContributionSet;
use codex_hepta_ndu::EvaluationPolicyV1;
use codex_hepta_ndu::ScalarizationProfile;
use codex_hepta_ndu::UtilityProfile;
use codex_hepta_neuron::SparseCheckpoint;
use codex_hepta_neuron::SparseConfig;
use codex_hepta_neuron::SparseTick;
use codex_hepta_objective::ObjectiveAdmissionContextV1;
use codex_hepta_objective::ObjectiveAdmissionProfileV1;
use codex_hepta_objective::ObjectiveSourceEnvelopeV1;
use codex_hepta_prompt_optimizer::OptimizationRequest;
use codex_hepta_types::Digest32;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceMemoryInputsV1;
use crate::AgentdIntelligenceMemoryInputsV2;
use crate::AgentdIntelligenceOwnerInputsV1;
use crate::intelligence_product::AgentdIntelligenceOwnerInputsV2;
use crate::AgentdSignedEvaluationV1;

#[path = "intelligence_ingress_authoritative.rs"]
mod authoritative;

type RequestOwnerV1 = dyn Fn(&AgentdIdentity, &RunStartRecordV1) -> Result<CanonicalIntelligenceRunRequestV1, AgentdError>
    + Send
    + Sync;
type ObjectiveOwnerV1 = dyn Fn(
        &AgentdIdentity,
        &RunStartRecordV1,
    ) -> Result<
        (
            ObjectiveSourceEnvelopeV1,
            ObjectiveAdmissionProfileV1,
            ObjectiveAdmissionContextV1,
        ),
        AgentdError,
    > + Send
    + Sync;
type UtilityOwnerV1 = dyn Fn(
        &AgentdIdentity,
        &RunStartRecordV1,
    ) -> Result<
        (
            ContributionSet,
            UtilityProfile,
            Option<ScalarizationProfile>,
            EvaluationPolicyV1,
        ),
        AgentdError,
    > + Send
    + Sync;
type NeuronOwnerV1 = dyn Fn(
        &AgentdIdentity,
        &RunStartRecordV1,
    ) -> Result<(SparseConfig, SparseTick, Option<SparseCheckpoint>), AgentdError>
    + Send
    + Sync;
type PromptOwnerV1 = dyn Fn(&AgentdIdentity, &RunStartRecordV1) -> Result<OptimizationRequest, AgentdError>
    + Send
    + Sync;
type IntuitionOwnerV1 = dyn Fn(&AgentdIdentity, &RunStartRecordV1) -> Result<CalibratedDecisionRequestV1, AgentdError>
    + Send
    + Sync;
type ContextOwnerV1 = dyn Fn(&AgentdIdentity, &RunStartRecordV1) -> Result<CompilationRequest, AgentdError>
    + Send
    + Sync;
type EvaluationOwnerV1 = dyn Fn(
        &AgentdIdentity,
        &RunStartRecordV1,
    ) -> Result<(EvaluationRequest, Option<AgentdSignedEvaluationV1>), AgentdError>
    + Send
    + Sync;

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
    /// Construct the normal product provider from seven independently owned
    /// input readers plus the immutable canonical request owner.
    ///
    /// The closures are installed by the trusted host at daemon composition
    /// time. Request bytes cannot replace them, and every ObjectiveStart causes
    /// all owners to be read again against the same durable RunStart record.
    /// This factory supplies the seven-owner compatibility invocation. A host
    /// with an intuition product uses a provider that also supplies its
    /// authenticated product material.
    #[allow(clippy::too_many_arguments)]
    pub fn authoritative_provider<R, O, U, N, P, I, C, E>(
        request_owner: R,
        objective_owner: O,
        utility_owner: U,
        neuron_owner: N,
        prompt_owner: P,
        intuition_owner: I,
        context_owner: C,
        evaluation_owner: E,
    ) -> Arc<dyn AgentdIntelligenceInvocationProviderV1>
    where
        R: Fn(
                &AgentdIdentity,
                &RunStartRecordV1,
            ) -> Result<CanonicalIntelligenceRunRequestV1, AgentdError>
            + Send
            + Sync
            + 'static,
        O: Fn(
                &AgentdIdentity,
                &RunStartRecordV1,
            ) -> Result<
                (
                    ObjectiveSourceEnvelopeV1,
                    ObjectiveAdmissionProfileV1,
                    ObjectiveAdmissionContextV1,
                ),
                AgentdError,
            > + Send
            + Sync
            + 'static,
        U: Fn(
                &AgentdIdentity,
                &RunStartRecordV1,
            ) -> Result<
                (
                    ContributionSet,
                    UtilityProfile,
                    Option<ScalarizationProfile>,
                    EvaluationPolicyV1,
                ),
                AgentdError,
            > + Send
            + Sync
            + 'static,
        N: Fn(
                &AgentdIdentity,
                &RunStartRecordV1,
            )
                -> Result<(SparseConfig, SparseTick, Option<SparseCheckpoint>), AgentdError>
            + Send
            + Sync
            + 'static,
        P: Fn(&AgentdIdentity, &RunStartRecordV1) -> Result<OptimizationRequest, AgentdError>
            + Send
            + Sync
            + 'static,
        I: Fn(
                &AgentdIdentity,
                &RunStartRecordV1,
            ) -> Result<CalibratedDecisionRequestV1, AgentdError>
            + Send
            + Sync
            + 'static,
        C: Fn(&AgentdIdentity, &RunStartRecordV1) -> Result<CompilationRequest, AgentdError>
            + Send
            + Sync
            + 'static,
        E: Fn(
                &AgentdIdentity,
                &RunStartRecordV1,
            )
                -> Result<(EvaluationRequest, Option<AgentdSignedEvaluationV1>), AgentdError>
            + Send
            + Sync
            + 'static,
    {
        Arc::new(AuthoritativeInvocationProviderV1 {
            request_owner: Arc::new(request_owner),
            objective_owner: Arc::new(objective_owner),
            utility_owner: Arc::new(utility_owner),
            neuron_owner: Arc::new(neuron_owner),
            prompt_owner: Arc::new(prompt_owner),
            intuition_owner: Arc::new(intuition_owner),
            context_owner: Arc::new(context_owner),
            evaluation_owner: Arc::new(evaluation_owner),
        })
    }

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
    validate_request_identity(request, identity, record)?;
    let snapshot = &record.snapshot;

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

struct AuthoritativeInvocationProviderV1 {
    request_owner: Arc<RequestOwnerV1>,
    objective_owner: Arc<ObjectiveOwnerV1>,
    utility_owner: Arc<UtilityOwnerV1>,
    neuron_owner: Arc<NeuronOwnerV1>,
    prompt_owner: Arc<PromptOwnerV1>,
    intuition_owner: Arc<IntuitionOwnerV1>,
    context_owner: Arc<ContextOwnerV1>,
    evaluation_owner: Arc<EvaluationOwnerV1>,
}

impl AgentdIntelligenceInvocationProviderV1 for AuthoritativeInvocationProviderV1 {
    fn build(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        let request = (self.request_owner)(identity, record)?;
        let (objective_envelope, objective_profile, objective_context) =
            (self.objective_owner)(identity, record)?;
        let (utility_contributions, utility_profile, utility_scalarization, utility_policy) =
            (self.utility_owner)(identity, record)?;
        let (neural_config, neural_tick, neural_previous) = (self.neuron_owner)(identity, record)?;
        let prompt_request = (self.prompt_owner)(identity, record)?;
        let intuition_request = (self.intuition_owner)(identity, record)?;
        let context_request = (self.context_owner)(identity, record)?;
        let (evaluation_request, signed_evaluation) = (self.evaluation_owner)(identity, record)?;
        let invocation = AgentdIntelligenceInvocationV1 {
            request,
            inputs: AgentdIntelligenceOwnerInputsV1 {
                objective_envelope,
                objective_profile,
                objective_context,
                utility_contributions,
                utility_profile,
                utility_scalarization,
                utility_policy,
                neural_config,
                neural_tick,
                neural_previous,
                prompt_request,
                intuition_request,
                context_request,
                evaluation_request,
                signed_evaluation,
            },
            intuition_product: None,
        };
        invocation.validate(identity, record)?;
        Ok(invocation)
    }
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

#[cfg(test)]
#[path = "intelligence_ingress_tests.rs"]
mod tests;
