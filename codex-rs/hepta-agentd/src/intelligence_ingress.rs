//! Host-owned canonical intelligence invocation at the existing ObjectiveStart boundary.
//!
//! The daemon wire carries the authenticated objective. It never carries the
//! seven owners' internal profiles, model state, current artifacts, trust
//! material, policy evidence, or ledger predecessor. A composition owner derives
//! those inputs from the already-durable RunStart, its host-admitted objective
//! material and the current owner generation.

use std::sync::Arc;
use std::time::Duration;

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

use crate::AgentdCanonicalObjectiveMaterialV1;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceOwnerInputsV1;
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

/// Bound the host-owned cooperative wait by the original signed RunStart.
/// The caller validates current trust/Fleet before entry and again after return.
async fn build_with_original_validity<T: AgentdIntelligenceInvocationProviderV1 + ?Sized>(
    provider: &T,
    identity: &AgentdIdentity,
    record: &RunStartRecordV1,
    objective: &AgentdCanonicalObjectiveMaterialV1<'_>,
) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
    let started = tokio::time::Instant::now();
    let now_ms = crate::authbus_ingress::now_ms()?;
    let valid_until_ms = record
        .authentication
        .expires_at_ms
        .min(record.admission.deadline_unix_micros.div_ceil(1_000));
    let remaining_ms = valid_until_ms
        .checked_sub(now_ms)
        .filter(|remaining| *remaining > 0)
        .ok_or(AgentdError::IntelligenceInvocationExpired)?;
    let wait_until = started
        .checked_add(Duration::from_millis(remaining_ms))
        .ok_or_else(|| {
            AgentdError::Invalid("canonical invocation validity bound overflow".into())
        })?;
    let invocation = tokio::time::timeout_at(
        wait_until,
        provider.build_published_async(identity, record, objective),
    )
    .await
    .map_err(|_| AgentdError::IntelligenceInvocationExpired)??;
    // Synchronous work cannot be preempted by the cooperative timer. Refuse a
    // late result before any canonical runner or policy-commit call.
    if crate::authbus_ingress::now_ms()? >= valid_until_ms {
        return Err(AgentdError::IntelligenceInvocationExpired);
    }
    Ok(invocation)
}

/// Composition seam for the seven canonical intelligence owners.
///
/// Implementations are host-owned and must derive current stage inputs from
/// their authoritative owners. Request/wire callers cannot provide this object
/// and therefore cannot substitute policy, model, artifact, trust, currentness,
/// signer evidence, or learning-ledger predecessor inputs.
/// The borrowed objective is supplied only by the real authenticated publication
/// path; implementations must preserve its three objective inputs exactly.
/// Build runs on a bounded blocking worker and may finish after caller timeout;
/// a late value is discarded. Building inputs grants no run or dispatch authority.
pub trait AgentdIntelligenceInvocationProviderV1: Send + Sync {
    /// Legacy synchronous owner. A publication-only provider cannot be invoked
    /// with a bare record.
    fn build(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        Err(AgentdError::Invalid(
            "canonical invocation requires published objective material".into(),
        ))
    }

    /// Called on the bounded blocking worker. The default bridges existing
    /// cooperative providers, including the shared model selection future.
    /// Publication-aware providers can instead consume the supplied material.
    /// Agentd checks every returned objective against the original publication.
    fn build_published(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        objective: &AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        objective.require_record(record)?;
        let handle = tokio::runtime::Handle::try_current().map_err(|_| {
            AgentdError::Invalid("canonical invocation requires the Agentd runtime".into())
        })?;
        handle.block_on(build_with_original_validity(
            self, identity, record, objective,
        ))
    }

    /// A cooperative owner can consume the exact admission inputs while
    /// waiting for model selection. Legacy owners remain subject to the same
    /// host comparison and timeout when they supply their own objective.
    fn build_published_async<'a>(
        &'a self,
        identity: &'a AgentdIdentity,
        record: &'a RunStartRecordV1,
        _objective: &'a AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> std::pin::Pin<
        Box<
            dyn std::future::Future<Output = Result<AgentdIntelligenceInvocationV1, AgentdError>>
                + Send
                + 'a,
        >,
    > {
        self.build_async(identity, record)
    }

    /// Native providers may await the actual shared model owner. Agentd bounds
    /// cooperative waits by the original authentication and durable run expiry.
    /// Synchronous implementations remain non-preemptible; late results are
    /// refused before entering the canonical runner.
    fn build_async<'a>(
        &'a self,
        identity: &'a AgentdIdentity,
        record: &'a RunStartRecordV1,
    ) -> std::pin::Pin<
        Box<
            dyn std::future::Future<Output = Result<AgentdIntelligenceInvocationV1, AgentdError>>
                + Send
                + 'a,
        >,
    > {
        Box::pin(async move { self.build(identity, record) })
    }
}

#[cfg(test)]
#[path = "intelligence_ingress_tests.rs"]
mod tests;
