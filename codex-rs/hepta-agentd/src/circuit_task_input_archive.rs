//! Durable complete inputs for original Circuit task recovery. These bytes
//! carry no execution admission; the original Circuit and Cell owners must
//! still authorize and reconcile every operation.

use std::collections::BTreeMap;
use std::fs::File;

use codex_hepta_automation::CircuitDispatchV2;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellStepInputV1;
use codex_hepta_neuron::canonical_cell_step_request_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use serde_json::Value;
use serde_json::json;

use crate::CircuitCellErrorV1;
use crate::CircuitTaskErrorV1 as Error;
use crate::circuit_cell_operation_id_v1;
use crate::circuit_cell_scope_digest_v1;

#[path = "circuit_task_data_codec.rs"]
mod codec;
#[path = "circuit_task_data_journal.rs"]
mod journal;
use codec::InputWire;
use journal::TaskDataJournal;

/// A bounded input archive with an independently retained rollback witness.
/// Its profile pins the host's admitted source/definition configuration. A
/// profile digest is a data identity and does not grant source authority.
pub struct CircuitTaskInputArchiveV1 {
    pub(crate) journal: TaskDataJournal,
}

impl CircuitTaskInputArchiveV1 {
    /// Both files are owned by the embedding. It also owns directory durability
    /// and must retain the witness in an independent rollback domain.
    pub fn open(
        file: File,
        witness: File,
        profile: Digest32,
        generation: Generation,
    ) -> Result<Self, Error> {
        Ok(Self {
            journal: TaskDataJournal::open(file, witness, profile, generation)?,
        })
    }

    /// Acknowledge only after retaining the full input and witness. Conflicting
    /// repeats are rejected; an uncertain write fences the owner until reopen.
    pub fn retain(
        &mut self,
        cell: &CellDefinitionV1,
        dispatch: &CircuitDispatchV2,
        input: &CellStepInputV1,
    ) -> Result<(), Error> {
        let key = format!("input:{}:{}", dispatch.run_id, dispatch.activation_id);
        self.journal
            .retain(key, input_value(cell, dispatch, input)?)
    }

    /// The ordinary data owner retains its result allowance in the same frame
    /// as the input. A standalone input archive does not promise result space.
    pub(crate) fn retain_with_result_budget(
        &mut self,
        cell: &CellDefinitionV1,
        dispatch: &CircuitDispatchV2,
        input: &CellStepInputV1,
        maximum_result_body: usize,
    ) -> Result<(), Error> {
        self.journal.retain_reserving(
            format!("input:{}:{}", dispatch.run_id, dispatch.activation_id),
            input_value(cell, dispatch, input)?,
            BTreeMap::from([(
                format!("result:{}:{}", dispatch.run_id, dispatch.activation_id),
                maximum_result_body,
            )]),
        )
    }

    /// Return the exact original input, including its original monotonic clock
    /// and deadline. Missing data is never reconstructed from a fresh clock.
    pub fn read(
        &self,
        cell: &CellDefinitionV1,
        dispatch: &CircuitDispatchV2,
    ) -> Result<Option<CellStepInputV1>, Error> {
        let key = format!("input:{}:{}", dispatch.run_id, dispatch.activation_id);
        let Some(retained) = self.journal.get(&key)? else {
            return Ok(None);
        };
        let wire: InputWire =
            serde_json::from_value(retained["input"].clone()).map_err(|_| Error::InvalidBinding)?;
        let input = CellStepInputV1::try_from(wire)?;
        if retained != &input_value(cell, dispatch, &input)? {
            return Err(Error::InvalidBinding);
        }
        Ok(Some(input))
    }
}

fn input_value(
    cell: &CellDefinitionV1,
    dispatch: &CircuitDispatchV2,
    input: &CellStepInputV1,
) -> Result<Value, Error> {
    validate_dispatch_size(dispatch)?;
    if input.operation_id != circuit_cell_operation_id_v1(dispatch)?
        || input.scope.run_id.as_str() != dispatch.run_id
        || circuit_cell_scope_digest_v1(&input.scope)? != dispatch.scope_digest
        || Sha256Digest::for_bytes(&input.observation) != dispatch.input_digest
    {
        return Err(Error::InvalidBinding);
    }
    let digest =
        canonical_cell_step_request_digest_v1(cell, input).map_err(CircuitCellErrorV1::from)?;
    Ok(
        json!({"dispatch": dispatch, "semantic_request_digest": digest.to_string(), "input": InputWire::from(input)}),
    )
}

pub(crate) fn validate_dispatch_size(dispatch: &CircuitDispatchV2) -> Result<(), Error> {
    let valid = |id: &str| !id.is_empty() && id.len() <= 128 && !id.chars().any(char::is_control);
    if !valid(&dispatch.run_id)
        || !valid(&dispatch.program_id)
        || !valid(&dispatch.node_id)
        || dispatch.candidate_edges.len() > 256
        || dispatch.candidate_edges.iter().any(|edge| !valid(edge))
    {
        return Err(Error::InvalidBinding);
    }
    Ok(())
}

#[cfg(test)]
#[path = "circuit_task_input_archive_tests.rs"]
mod tests;
