use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;
use serde::de::DeserializeOwned;

use codex_hepta_neuron::CellHeadTrainingErrorV1 as E;

pub(crate) const MAX_FRAME: usize = 1_048_576;
pub(crate) fn encode<T: Serialize>(value: &T) -> Result<Vec<u8>, E> {
    let bytes = serde_json::to_vec(value).map_err(|_| E::InvalidInput)?;
    if bytes.len() > MAX_FRAME {
        return Err(E::CapacityExceeded);
    }
    Ok(bytes)
}
pub(crate) fn decode<T: DeserializeOwned + Serialize>(bytes: &[u8]) -> Result<T, E> {
    if bytes.is_empty() || bytes.len() > MAX_FRAME {
        return Err(E::CapacityExceeded);
    }
    let value = serde_json::from_slice(bytes).map_err(|_| E::InvalidInput)?;
    if encode(&value)? != bytes {
        return Err(E::InvalidInput);
    }
    Ok(value)
}

#[derive(Serialize, Deserialize)]
pub(crate) struct RequestWire([String; 4], [[u8; 32]; 6], [u64; 7], Vec<String>);

impl RequestWire {
    pub(crate) fn from_request(r: &CellUpdateRequestV1) -> Self {
        Self(
            [
                r.proposal_id.to_string(),
                r.scope.agent_id.to_string(),
                r.scope.cell_id.to_string(),
                r.scope.run_id.to_string(),
            ],
            [
                r.scope.principal_digest,
                r.base_bundle_digest,
                r.source_frontier,
                r.dataset_digest,
                r.credit_profile_digest,
                r.trainable_mask_digest,
            ]
            .map(Digest32::into_array),
            [
                r.dataset_bytes,
                r.from_generation.get(),
                r.candidate_generation.get(),
                r.budget.maximum_dataset_bytes,
                r.budget.maximum_steps,
                r.budget.maximum_elapsed_micros,
                r.budget.maximum_working_bytes,
            ],
            r.trainable_parameters
                .iter()
                .map(ToString::to_string)
                .collect(),
        )
    }
    pub(crate) fn into_request(self) -> Result<CellUpdateRequestV1, E> {
        let Self([proposal, agent, cell, run], hashes, numbers, parameters) = self;
        let [principal, base, frontier, dataset, credit, mask] = hashes.map(Digest32::from_array);
        let [
            dataset_bytes,
            from,
            next,
            maximum_dataset_bytes,
            maximum_steps,
            maximum_elapsed_micros,
            maximum_working_bytes,
        ] = numbers;
        if parameters.len() != 1 {
            return Err(E::InvalidInput);
        }
        Ok(CellUpdateRequestV1 {
            proposal_id: id(proposal)?,
            scope: CellScopeV1 {
                agent_id: id(agent)?,
                cell_id: id(cell)?,
                run_id: id(run)?,
                principal_digest: principal,
            },
            base_bundle_digest: base,
            source_frontier: frontier,
            dataset_digest: dataset,
            dataset_bytes,
            credit_profile_digest: credit,
            trainable_mask_digest: mask,
            trainable_parameters: parameters.into_iter().map(id).collect::<Result<_, _>>()?,
            from_generation: generation(from)?,
            candidate_generation: generation(next)?,
            budget: CellUpdateBudgetV1 {
                maximum_dataset_bytes,
                maximum_steps,
                maximum_elapsed_micros,
                maximum_working_bytes,
            },
        })
    }
}
pub(crate) fn id(value: String) -> Result<StableId, E> {
    StableId::new(value).map_err(|_| E::InvalidInput)
}
pub(crate) fn generation(value: u64) -> Result<Generation, E> {
    Generation::new(value).map_err(|_| E::InvalidInput)
}
