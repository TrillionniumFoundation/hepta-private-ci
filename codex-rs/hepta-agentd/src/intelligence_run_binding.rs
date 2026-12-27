//! Open the owner inputs and both execution handles for one authenticated run.
//! This type is host-only. No shared slot is needed between build and preparation.

use std::sync::Arc;

use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_learning_ledger::RunStartRecordV1;

use crate::AgentdCanonicalCellStageV3;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdIntelligenceOwnerInputsV1;
use crate::AgentdRunStartPolicySourceV1;
use crate::AgentdSelectedEvaluationPortV1;

/// One trusted host's resources for a single durable RunStart. Opening handles
/// must not itself commit a Cell or evaluate a candidate. Agentd checks the
/// invocation and every member scope before execution. Evaluation is always
/// requested for the actual selected candidate and compiled context.
pub struct AgentdCommittedRunV1 {
    pub request: CanonicalIntelligenceRunRequestV1,
    pub inputs: AgentdIntelligenceOwnerInputsV1,
    pub cell: AgentdCanonicalCellStageV3,
    pub evaluation: Box<dyn AgentdSelectedEvaluationPortV1>,
}

type OpenRun = dyn Fn(&AgentdIdentity, &RunStartRecordV1) -> Result<AgentdCommittedRunV1, AgentdError>
    + Send
    + Sync;

#[derive(Clone)]
pub(crate) enum InvocationSource {
    Provider(Arc<dyn AgentdIntelligenceInvocationProviderV1>),
    Committed(Arc<OpenRun>),
}

impl InvocationSource {
    pub(crate) fn build(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<(AgentdIntelligenceInvocationV1, RunPorts<'_>), AgentdError> {
        match self {
            Self::Provider(provider) => Ok((
                provider.build(identity, record)?,
                RunPorts::Provider(provider.as_ref()),
            )),
            Self::Committed(open) => {
                let AgentdCommittedRunV1 {
                    request,
                    mut inputs,
                    cell,
                    evaluation,
                } = open(identity, record)?;
                inputs.signed_evaluation = None;
                Ok((
                    AgentdIntelligenceInvocationV1 {
                        request,
                        inputs,
                        intuition_product: None,
                    },
                    RunPorts::Committed(cell, evaluation),
                ))
            }
        }
    }
}

pub(crate) enum RunPorts<'a> {
    Provider(&'a dyn AgentdIntelligenceInvocationProviderV1),
    Committed(
        AgentdCanonicalCellStageV3,
        Box<dyn AgentdSelectedEvaluationPortV1>,
    ),
}

impl<'a> RunPorts<'a> {
    pub(crate) fn run_start_policy_source(&self) -> AgentdRunStartPolicySourceV1 {
        match self {
            Self::Provider(provider) => provider.run_start_policy_source(),
            Self::Committed(..) => AgentdRunStartPolicySourceV1::CommittedCell,
        }
    }

    pub(crate) fn open_stage(
        self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<(AgentdCanonicalCellStageV3, EvaluationPort<'a>), AgentdError> {
        match self {
            Self::Provider(provider) => Ok((
                provider.canonical_cell_stage_v3(identity, record)?,
                EvaluationPort::Provider(provider),
            )),
            Self::Committed(cell, evaluation) => Ok((cell, EvaluationPort::Committed(evaluation))),
        }
    }
}

// Preserve lazy opening for existing providers until all scopes match.
pub(crate) enum EvaluationPort<'a> {
    Provider(&'a dyn AgentdIntelligenceInvocationProviderV1),
    Committed(Box<dyn AgentdSelectedEvaluationPortV1>),
}

impl EvaluationPort<'_> {
    pub(crate) fn selected_evaluation(
        self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<Box<dyn AgentdSelectedEvaluationPortV1>, AgentdError> {
        match self {
            Self::Provider(provider) => {
                provider
                    .selected_evaluation(identity, record)?
                    .ok_or_else(|| {
                        AgentdError::Invalid(
                            "agentd.intelligence.selected_evaluation_required".to_string(),
                        )
                    })
            }
            Self::Committed(evaluation) => Ok(evaluation),
        }
    }
}
