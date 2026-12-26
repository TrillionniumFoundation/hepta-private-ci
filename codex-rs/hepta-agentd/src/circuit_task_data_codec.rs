//! Complete data-only Cell input encoding. This is not a dispatch capability.

use codex_hepta_neuron::CellCandidateMaskV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::CellStepInputV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use crate::CircuitTaskErrorV1 as Error;

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct InputWire {
    operation_id: String,
    agent_id: String,
    cell_id: String,
    run_id: String,
    principal: [u8; 32],
    source: [u8; 32],
    objective: [u8; 32],
    ndu: [u8; 32],
    requested_at: u64,
    deadline: u64,
    observation: Vec<u8>,
    candidates: Vec<(String, bool)>,
}

impl From<&CellStepInputV1> for InputWire {
    fn from(input: &CellStepInputV1) -> Self {
        Self {
            operation_id: input.operation_id.to_string(),
            agent_id: input.scope.agent_id.to_string(),
            cell_id: input.scope.cell_id.to_string(),
            run_id: input.scope.run_id.to_string(),
            principal: input.scope.principal_digest.into_array(),
            source: input.source_frontier.into_array(),
            objective: input.objective_digest.into_array(),
            ndu: input.ndu_snapshot_digest.into_array(),
            requested_at: input.monotonic_micros,
            deadline: input.deadline_micros,
            observation: input.observation.clone(),
            candidates: input
                .candidates
                .iter()
                .map(|mask| (mask.candidate_id.to_string(), mask.allowed))
                .collect(),
        }
    }
}

impl TryFrom<InputWire> for CellStepInputV1 {
    type Error = Error;

    fn try_from(value: InputWire) -> Result<Self, Error> {
        if value.observation.len() > 65_536
            || !(1..=256).contains(&value.candidates.len())
            || value.deadline <= value.requested_at
            || [value.principal, value.source, value.objective, value.ndu].contains(&[0; 32])
        {
            return Err(Error::InvalidBinding);
        }
        let id = |text: String| StableId::new(text).map_err(|_| Error::InvalidBinding);
        Ok(Self {
            operation_id: id(value.operation_id)?,
            scope: CellScopeV1 {
                agent_id: id(value.agent_id)?,
                cell_id: id(value.cell_id)?,
                run_id: id(value.run_id)?,
                principal_digest: Digest32::from_array(value.principal),
            },
            source_frontier: Digest32::from_array(value.source),
            objective_digest: Digest32::from_array(value.objective),
            ndu_snapshot_digest: Digest32::from_array(value.ndu),
            monotonic_micros: value.requested_at,
            deadline_micros: value.deadline,
            observation: value.observation,
            candidates: value
                .candidates
                .into_iter()
                .map(|(candidate, allowed)| {
                    Ok(CellCandidateMaskV1 {
                        candidate_id: id(candidate)?,
                        allowed,
                    })
                })
                .collect::<Result<_, Error>>()?,
        })
    }
}
