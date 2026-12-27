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

type OpenPublishedRun = dyn Fn(
        &AgentdIdentity,
        &RunStartRecordV1,
        &crate::AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Result<AgentdCommittedRunV1, AgentdError>
    + Send
    + Sync;

#[derive(Clone)]
pub(crate) enum InvocationSource {
    Provider(Arc<dyn AgentdIntelligenceInvocationProviderV1>),
    Committed(Arc<OpenRun>),
    PublishedCommitted(Arc<OpenPublishedRun>),
}

impl InvocationSource {
    #[cfg(test)]
    pub(crate) fn build(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<(AgentdIntelligenceInvocationV1, RunPorts), AgentdError> {
        self.open(identity, record, None)
    }

    pub(crate) fn open(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        objective: Option<&crate::AgentdCanonicalObjectiveMaterialV1<'_>>,
    ) -> Result<(AgentdIntelligenceInvocationV1, RunPorts), AgentdError> {
        let run = match self {
            Self::Provider(provider) => {
                let invocation = match objective {
                    Some(objective) => provider.build_published(identity, record, objective)?,
                    None => provider.build(identity, record)?,
                };
                return Ok((invocation, RunPorts::Provider(Arc::clone(provider))));
            }
            Self::Committed(open) => open(identity, record)?,
            Self::PublishedCommitted(open) => {
                let material = objective.ok_or_else(|| {
                    AgentdError::Invalid(
                        "agentd.intelligence.published_material_required".to_string(),
                    )
                })?;
                material.require_record(record)?;
                let run = open(identity, record, material)?;
                material.require_inputs(
                    &run.inputs.objective_envelope,
                    &run.inputs.objective_profile,
                    &run.inputs.objective_context,
                )?;
                run
            }
        };
        let AgentdCommittedRunV1 {
            request,
            mut inputs,
            cell,
            evaluation,
        } = run;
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

pub(crate) enum RunPorts {
    Provider(Arc<dyn AgentdIntelligenceInvocationProviderV1>),
    Committed(
        AgentdCanonicalCellStageV3,
        Box<dyn AgentdSelectedEvaluationPortV1>,
    ),
}

type OpenedCell = (
    crate::AgentdCanonicalCellScopesV1,
    AgentdCanonicalCellStageV3,
    Box<dyn AgentdSelectedEvaluationPortV1>,
);

impl RunPorts {
    pub(crate) fn resolve(
        self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        principal: codex_hepta_types::Digest32,
        has_supplied_policy: bool,
    ) -> Result<Option<OpenedCell>, AgentdError> {
        if self.run_start_policy_source() == AgentdRunStartPolicySourceV1::Supplied {
            return Ok(None);
        }
        if has_supplied_policy {
            return Err(AgentdError::Invalid(
                "agentd.intelligence.ambiguous_policy_source".to_string(),
            ));
        }
        let (cell, evaluator) = self.open_stage(identity, record)?;
        let scopes = cell.scopes();
        let agent_id = identity.agent_id.to_string();
        if !scopes.compatible()
            || scopes.members().any(|scope| {
                scope.agent_id.as_str() != agent_id
                    || scope.run_id != record.snapshot.run_id
                    || scope.principal_digest != principal
            })
        {
            return Err(AgentdError::Invalid(
                "agentd.intelligence.cell_scope_mismatch".to_string(),
            ));
        }
        let evaluation = evaluator.selected_evaluation(identity, record)?;
        Ok(Some((scopes, cell, evaluation)))
    }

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
    ) -> Result<(AgentdCanonicalCellStageV3, EvaluationPort), AgentdError> {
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
pub(crate) enum EvaluationPort {
    Provider(Arc<dyn AgentdIntelligenceInvocationProviderV1>),
    Committed(Box<dyn AgentdSelectedEvaluationPortV1>),
}

impl EvaluationPort {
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
