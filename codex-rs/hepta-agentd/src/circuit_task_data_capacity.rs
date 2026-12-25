//! Logical storage allowances for the existing V1 decision and V1/V2 ports.
//! These bounds reserve bytes, never computation, physical free disk or utility.

use codex_hepta_automation::CircuitDispatchV2;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellStepInputV1;

use crate::CircuitTaskErrorV1 as Error;

pub(super) const WITHDRAWAL_BODY_BYTES: usize = 1024;
pub(super) const TERMINAL_BODY_BYTES: usize = 2048;

/// Both original encoders use length-prefixed bounded IDs and the full policy.
/// JSON byte arrays need at most four characters per byte; signed i64 arrays
/// need at most 21 per element. The additional 4096 bytes cover the result key,
/// fixed completion fields, timestamps and the empty future-reservation map.
pub(super) fn result_body_bytes(
    cell: &CellDefinitionV1,
    input: &CellStepInputV1,
    dispatch: &CircuitDispatchV2,
) -> Result<usize, Error> {
    crate::circuit_task_input_archive::validate_dispatch_size(dispatch)?;
    let width = cell.runtime.state_width;
    if !(1..=256).contains(&width) || !(1..=256).contains(&cell.candidates.len()) {
        return Err(Error::InvalidBinding);
    }
    let selected = cell
        .candidates
        .iter()
        .map(|c| c.candidate_id.as_str().len())
        .max()
        .ok_or(Error::InvalidBinding)?;
    let policy = cell
        .candidates
        .iter()
        .map(|c| 9 + c.candidate_id.as_str().len())
        .sum::<usize>();
    let ids = [
        input.operation_id.as_str(),
        input.scope.agent_id.as_str(),
        input.scope.cell_id.as_str(),
        input.scope.run_id.as_str(),
    ]
    .iter()
    .map(|id| 4 + id.len())
    .sum::<usize>()
        + 4
        + selected;
    let decision = b"hepta.circuit.committed-cell-decision.v1\0".len()
        + ids
        + 8 * 32
        + 2 * 4
        + 1
        + 7 * 8
        + 4
        + policy
        + 1;
    let action = 4 + selected + 2 * 4 + 1 + 4 + policy;
    let v1 = b"hepta.circuit.cell-policy-output.v1\0".len() + 2 * 32 + action;
    let v2 = b"hepta.circuit.cell-ports.v2\0".len() + 4 * 32 + 4 + 16 * width + action;
    // Selected edges are a subset of this original, validated dispatch list.
    // Serializing the actual strings includes quotation/backslash expansion.
    let edges = serde_json::to_vec(&dispatch.candidate_edges)
        .map_err(|_| Error::InvalidBinding)?
        .len();
    Ok(4 * (decision + v1.max(v2)) + 2 + 2 * (21 * width + 1) + edges + 4096)
}

#[cfg(test)]
#[path = "circuit_task_data_capacity_tests.rs"]
mod tests;
