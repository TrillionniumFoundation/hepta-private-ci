//! Invocation assembly from one authenticated publication, without a second
//! objective source. The trusted host still owns all independent readers.

use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;

use super::AgentdIntelligenceInvocationProviderV1;
use super::AgentdIntelligenceInvocationV1;
use super::AuthoritativeInvocationProviderV1;
use super::BoundIntuitionOwnerInputs;
use super::CanonicalIntelligenceRunRequestV1;
use super::CompilationRequest;
use super::ContributionSet;
use super::EvaluationPolicyV1;
use super::EvaluationRequest;
use super::OptimizationRequest;
use super::RunStartRecordV1;
use super::ScalarizationProfile;
use super::SparseCheckpoint;
use super::SparseConfig;
use super::SparseTick;
use super::UtilityProfile;
use crate::AgentdCanonicalObjectiveMaterialV1;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdSignedEvaluationV1;

type PublishedReaderV1<T> = dyn Fn(
        &AgentdIdentity,
        &RunStartRecordV1,
        &AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Result<T, AgentdError>
    + Send
    + Sync;

struct PublishedOwnersV1 {
    request: Box<PublishedReaderV1<CanonicalIntelligenceRunRequestV1>>,
    prompt: Box<PublishedReaderV1<OptimizationRequest>>,
}

impl AgentdIntelligenceInvocationV1 {
    /// Construct a publication-only product provider. The daemon supplies
    /// the original Objective and retained Prompt owner on each invocation.
    /// The host provides the canonical request and the other six readers.
    /// No bare-record fallback, implicit installation or authority grant.
    pub fn published_provider_with_product<R, U, N, P, I, C, E>(
        request_owner: R,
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
                &AgentdCanonicalObjectiveMaterialV1<'_>,
            ) -> Result<CanonicalIntelligenceRunRequestV1, AgentdError>
            + Send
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
        P: Fn(
                &AgentdIdentity,
                &RunStartRecordV1,
                &AgentdCanonicalObjectiveMaterialV1<'_>,
            ) -> Result<OptimizationRequest, AgentdError>
            + Send
            + Sync
            + 'static,
        I: Fn(&AgentdIdentity, &RunStartRecordV1) -> Result<BoundIntuitionOwnerInputs, AgentdError>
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
            source: PublishedOwnersV1 {
                request: Box::new(request_owner),
                prompt: Box::new(prompt_owner),
            },
            utility_owner: Box::new(utility_owner),
            neuron_owner: Box::new(neuron_owner),
            intuition_owner: Box::new(intuition_owner),
            context_owner: Box::new(context_owner),
            evaluation_owner: Box::new(evaluation_owner),
        })
    }
}

fn require_current_prompt(
    objective: &AgentdCanonicalObjectiveMaterialV1<'_>,
) -> Result<(), AgentdError> {
    objective
        .current_prompt_registry()
        .map(|_| ())
        .map_err(|error| AgentdError::Invalid(error.to_string()))
}

impl AgentdIntelligenceInvocationProviderV1
    for AuthoritativeInvocationProviderV1<PublishedOwnersV1>
{
    // Inherit the signed deadline and bounded blocking worker from build_published.
    fn build_published_async<'a>(
        &'a self,
        identity: &'a AgentdIdentity,
        record: &'a RunStartRecordV1,
        objective: &'a AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Pin<
        Box<dyn Future<Output = Result<AgentdIntelligenceInvocationV1, AgentdError>> + Send + 'a>,
    > {
        Box::pin(async move {
            objective.require_record(record)?;
            require_current_prompt(objective)?;
            let request = (self.source.request)(identity, record, objective)?;
            let invocation = self.assemble(
                identity,
                record,
                request,
                || {
                    Ok((
                        objective.objective_envelope().clone(),
                        objective.objective_profile().clone(),
                        objective.objective_context().clone(),
                    ))
                },
                || (self.source.prompt)(identity, record, objective),
            )?;
            require_current_prompt(objective)?;
            Ok(invocation)
        })
    }
}
