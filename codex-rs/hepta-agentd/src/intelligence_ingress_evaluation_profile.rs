//! Explicit host selection of the retained Source16d evaluation protocol.
//!
//! The sealed receipt remains nominally separate from Current. This routing
//! value grants no trust or admission; both routes retain the same live owner,
//! durable RunStart, absolute worker budget and final admission checks.

use std::sync::Arc;

use codex_hepta_learning_ledger::RunStartRecordV1;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdIntelligenceProductRunnerV1;
use crate::intelligence_evaluation_source16d_v1::AgentdSignedEvaluationV1;

/// Original Source16d evaluation attached to the common, current host inputs.
/// There is no conversion from this receipt into the Current sealed type.
pub struct AgentdSource16dEvaluationInvocationV1 {
    invocation: AgentdIntelligenceInvocationV1,
    signed_evaluation: Box<AgentdSignedEvaluationV1>,
}

impl AgentdSource16dEvaluationInvocationV1 {
    /// Select Source16d explicitly and reject simultaneous Current evidence.
    pub fn new(
        invocation: AgentdIntelligenceInvocationV1,
        signed_evaluation: AgentdSignedEvaluationV1,
    ) -> Result<Self, AgentdError> {
        if invocation.inputs.signed_evaluation.is_some() {
            return Err(AgentdError::Invalid(
                "Source16d evaluation cannot contain Current signed evaluation".to_string(),
            ));
        }
        Ok(Self {
            invocation,
            signed_evaluation: Box::new(signed_evaluation),
        })
    }

    fn into_parts(
        self,
    ) -> (
        AgentdIntelligenceInvocationV1,
        Box<AgentdSignedEvaluationV1>,
    ) {
        (self.invocation, self.signed_evaluation)
    }
}

/// A host-owned provider for the retained Source16d evaluation protocol.
///
/// Configuration selects this trait explicitly. Request bytes cannot choose a
/// profile, install trust or convert a Source16d receipt into Current evidence.
pub trait AgentdSource16dEvaluationInvocationProviderV1: Send + Sync {
    fn build(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<AgentdSource16dEvaluationInvocationV1, AgentdError>;
}

#[derive(Clone)]
pub(crate) enum RegisteredIntelligenceInvocationProviderV1 {
    Current(Arc<dyn AgentdIntelligenceInvocationProviderV1>),
    Source16d(Arc<dyn AgentdSource16dEvaluationInvocationProviderV1>),
    Cell(Arc<dyn AgentdIntelligenceInvocationProviderV1>),
}

impl RegisteredIntelligenceInvocationProviderV1 {
    pub(crate) async fn build(
        &self,
        runner: &AgentdIntelligenceProductRunnerV1,
        identity: AgentdIdentity,
        record: RunStartRecordV1,
    ) -> Result<
        (
            AgentdIntelligenceInvocationV1,
            Option<Box<AgentdSignedEvaluationV1>>,
        ),
        AgentdError,
    > {
        match self {
            Self::Cell(_) => Err(AgentdError::Invalid(
                "Cell provider requires the explicit Cell build route".to_string(),
            )),
            Self::Current(provider) => runner
                .build_host_invocation(Arc::clone(provider), identity, record)
                .await
                .map(|invocation| (invocation, None)),
            Self::Source16d(provider) => {
                let invocation = runner
                    .build_source16d_evaluation_invocation(Arc::clone(provider), identity, record)
                    .await?;
                let (invocation, signed_evaluation) = invocation.into_parts();
                Ok((invocation, Some(signed_evaluation)))
            }
        }
    }

    pub(crate) async fn build_published(
        &self,
        runner: &AgentdIntelligenceProductRunnerV1,
        published: crate::objective_runtime::RetainedPublishedRunStartV1,
    ) -> Result<
        (
            AgentdIntelligenceInvocationV1,
            Option<Box<AgentdSignedEvaluationV1>>,
        ),
        AgentdError,
    > {
        match self {
            Self::Cell(_) => Err(AgentdError::Invalid(
                "Cell provider requires the explicit Cell build route".to_string(),
            )),
            Self::Current(provider) => runner
                .build_published_host_invocation(Arc::clone(provider), published)
                .await
                .map(|invocation| (invocation, None)),
            Self::Source16d(_) => {
                let view = published.view();
                self.build(runner, view.identity().clone(), view.record().clone())
                    .await
            }
        }
    }
}

pub(crate) struct CellInvocationMaterialV1 {
    pub(crate) scopes: crate::AgentdCanonicalCellScopesV1,
    pub(crate) stage: crate::AgentdCanonicalCellStageV3,
    pub(crate) selected_evaluation: Option<Box<dyn crate::AgentdSelectedEvaluationPortV1>>,
}
