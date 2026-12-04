//! Exact existing request encoding, shared with durable attempt readback.

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::CellExecutionError;
use crate::CellScopeV1;
use crate::CellUpdateBudgetV1;
use crate::CellUpdateRequestV1;

pub(crate) fn encode(request: &CellUpdateRequestV1) -> Result<Vec<u8>, CellExecutionError> {
    // Bound request encoding even when called directly through the trait.
    if request.trainable_parameters.len() > 1024
        || request
            .trainable_parameters
            .iter()
            .any(|id| id.as_str().len() > 64)
    {
        return Err(CellExecutionError::InvalidInput);
    }
    let CellUpdateRequestV1 {
        proposal_id,
        scope:
            CellScopeV1 {
                agent_id,
                cell_id,
                run_id,
                principal_digest,
            },
        base_bundle_digest,
        source_frontier,
        dataset_digest,
        dataset_bytes,
        credit_profile_digest,
        trainable_mask_digest,
        trainable_parameters,
        from_generation,
        candidate_generation,
        budget:
            CellUpdateBudgetV1 {
                maximum_dataset_bytes,
                maximum_steps,
                maximum_elapsed_micros,
                maximum_working_bytes,
            },
    } = request;
    let bytes = serde_json::to_vec(&(
        "hepta.cell.dense-head.update-request.v1",
        [
            proposal_id.as_str(),
            agent_id.as_str(),
            cell_id.as_str(),
            run_id.as_str(),
        ],
        [
            principal_digest.as_array(),
            base_bundle_digest.as_array(),
            source_frontier.as_array(),
            dataset_digest.as_array(),
            credit_profile_digest.as_array(),
            trainable_mask_digest.as_array(),
        ],
        [
            *dataset_bytes,
            from_generation.get(),
            candidate_generation.get(),
            *maximum_dataset_bytes,
            *maximum_steps,
            *maximum_elapsed_micros,
            *maximum_working_bytes,
        ],
        trainable_parameters
            .iter()
            .map(StableId::as_str)
            .collect::<Vec<_>>(),
    ))
    .map_err(|_| CellExecutionError::InvalidInput)?;
    Ok(bytes)
}

pub(crate) fn decode(bytes: &[u8]) -> Result<CellUpdateRequestV1, CellExecutionError> {
    if bytes.len() > 131_072 {
        return Err(CellExecutionError::CapacityExceeded);
    }
    type Wire = (String, [String; 4], [[u8; 32]; 6], [u64; 7], Vec<String>);
    let (domain, ids, hashes, numbers, parameters): Wire =
        serde_json::from_slice(bytes).map_err(|_| CellExecutionError::InvalidInput)?;
    if domain != "hepta.cell.dense-head.update-request.v1" {
        return Err(CellExecutionError::InvalidInput);
    }
    let [proposal, agent, cell, run] = ids;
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
    let id = |s| StableId::new(s).map_err(|_| CellExecutionError::InvalidInput);
    let generation = |g| Generation::new(g).map_err(|_| CellExecutionError::InvalidInput);
    let request = CellUpdateRequestV1 {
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
    };
    if encode(&request)? != bytes {
        return Err(CellExecutionError::InvalidInput);
    }
    Ok(request)
}
