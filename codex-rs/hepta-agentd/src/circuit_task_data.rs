//! A concrete, bounded host source for ordinary Circuit tasks. The embedding
//! supplies already admitted source snapshots and legal candidate masks. This
//! owner retains data and original result bytes; it never admits computation.

use std::collections::BTreeMap;
use std::fs::File;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_automation::CircuitDispatchV2;
use codex_hepta_automation::CircuitStartV2;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_neuron::CellStepInputV1;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;

use crate::AgentdIdentity;
use crate::CircuitCellExecutionV1;
use crate::CircuitCellTimeV1;
use crate::CircuitTaskErrorV1 as Error;
use crate::CircuitTaskInputArchiveV1;
use crate::CircuitTaskInputModeV1;
use crate::CircuitTaskInputProviderV1;
use crate::CircuitTaskRequestV1;
use crate::circuit_cell_operation_id_v1;
use crate::circuit_cell_output_schema_v2;
use crate::circuit_cell_scope_digest_v1;
use crate::decode_circuit_cell_ports_v2;

#[path = "circuit_task_data_capacity.rs"]
mod capacity;
#[path = "circuit_task_data_invocation.rs"]
mod invocation;
#[path = "circuit_task_data_observations.rs"]
mod observations;
#[path = "circuit_task_data_source.rs"]
mod source;
pub use source::CircuitTaskDataSourceV1;
pub use source::CircuitTaskNodeSourceV1;
pub use source::CircuitTaskRunSourceV1;

/// An immutable, bounded batch of registered runs and Cell definitions. New
/// batches require a distinct profile/archive; old runs retain their original
/// owner for readback. The same journal serves invocation/input/withdrawal views.
/// The injected clock must use the Cell owner's existing monotonic epoch, also
/// after process restart. It is sampled only when retaining a new exact input.
pub struct RetainedCircuitTaskDataV1<C> {
    inner: Arc<Mutex<Data<C>>>,
}

impl<C> Clone for RetainedCircuitTaskDataV1<C> {
    fn clone(&self) -> Self {
        Self {
            inner: Arc::clone(&self.inner),
        }
    }
}

struct Data<C> {
    identity: AgentdIdentity,
    runs: BTreeMap<StableId, CircuitTaskRunSourceV1>,
    nodes: BTreeMap<(String, String), CircuitTaskNodeSourceV1>,
    archive: CircuitTaskInputArchiveV1,
    clock: C,
}

impl<C> RetainedCircuitTaskDataV1<C> {
    /// Source registration is a host operation, not an external request API.
    /// The original signed ingress must still match each source's independent
    /// principal/scope mapping, objective and admitted source frontier.
    pub fn open(
        identity: AgentdIdentity,
        file: File,
        witness: File,
        runs: Vec<CircuitTaskRunSourceV1>,
        nodes: Vec<CircuitTaskNodeSourceV1>,
        clock: C,
    ) -> Result<Self, Error> {
        let (runs, nodes, pin) = source::validate_sources(&identity, runs, nodes)?;
        let generation =
            Generation::new(identity.spawn_generation).map_err(|_| Error::InvalidBinding)?;
        let mut archive = CircuitTaskInputArchiveV1::open(file, witness, pin, generation)?;
        // Every registered source can withdraw, even before binding its first
        // request and after unrelated completed work has used all spare space.
        for run in runs.values() {
            archive.journal.retain_reserving(
                format!("registered:{}", run.run_id),
                json!({"source_frontier": run.source_frontier.to_string()}),
                BTreeMap::from([(
                    format!("withdrawn:{}", run.run_id),
                    capacity::WITHDRAWAL_BODY_BYTES,
                )]),
            )?;
        }
        Ok(Self {
            inner: Arc::new(Mutex::new(Data {
                identity,
                runs,
                nodes,
                archive,
                clock,
            })),
        })
    }

    /// Bind an already admitted original RunStart to the registered source.
    /// This retains a request; it does not mint a Circuit computation admission.
    pub fn bind_run_start(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<CircuitTaskRequestV1, Error> {
        let mut data = self.inner.lock().map_err(|_| Error::Unavailable)?;
        let request = data.request(identity, record)?;
        let key = format!("request:{}", request.start.run_id);
        if data
            .archive
            .journal
            .get(&format!("withdrawn:{}", request.start.run_id))?
            .is_some()
            && data.archive.journal.get(&key)?.is_none()
        {
            return Err(Error::Unavailable);
        }
        data.archive.journal.retain_reserving(
            key,
            request_value(&request),
            BTreeMap::from([(
                format!("published:{}", request.start.run_id),
                capacity::TERMINAL_BODY_BYTES,
            )]),
        )?;
        Ok(request)
    }

    /// Persist withdrawal before acknowledging it. New preparations then stop;
    /// original readback and result retention remain available for reconciliation.
    /// The embedding must route withdrawal here; bytes alone never prove consent.
    pub fn withdraw_source(&self, run_id: &StableId) -> Result<(), Error> {
        let mut data = self.inner.lock().map_err(|_| Error::Unavailable)?;
        if !data.runs.contains_key(run_id) {
            return Err(Error::InvalidBinding);
        }
        data.archive
            .journal
            .retain(format!("withdrawn:{run_id}"), json!(true))
    }
}

impl<C> Data<C> {
    fn source(&self, run_id: &str) -> Result<&CircuitTaskRunSourceV1, Error> {
        let id = StableId::new(run_id).map_err(|_| Error::InvalidBinding)?;
        self.runs.get(&id).ok_or(Error::InvalidBinding)
    }

    fn request(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<CircuitTaskRequestV1, Error> {
        let source = self.source(record.snapshot.run_id.as_str())?;
        if identity != &self.identity
            || identity.spawn_generation.checked_add(1) != Some(record.snapshot.generation)
            || record.authentication.scope_digest != source.authenticated_scope
            || record.authentication.issuer_id != source.issuer_id
            || record.admission.admitted_source_digest != source.source_frontier
            || record.snapshot.objective_digest != source.objective_digest
        {
            return Err(Error::InvalidBinding);
        }
        let scope = source.scope(
            identity,
            &self
                .nodes
                .first_key_value()
                .ok_or(Error::InvalidBinding)?
                .1
                .cell
                .cell_id,
        )?;
        let request = CircuitTaskRequestV1 {
            start: CircuitStartV2 {
                run_id: record.snapshot.run_id.to_string(),
                scope_digest: circuit_cell_scope_digest_v1(&scope)?,
                input_digest: Sha256Digest::for_bytes(&source.observation),
                created_at_ms: record.admission.observed_at_unix_micros / 1_000,
                lease_duration_ms: source.lease_duration_ms,
            },
            objective_digest: record.snapshot.objective_digest,
            deadline_ms: (record.admission.deadline_unix_micros / 1_000)
                .min(record.authentication.expires_at_ms),
        };
        request.validate_record(record, record.snapshot.generation)?;
        Ok(request)
    }
}

impl<C: FnMut() -> CircuitCellTimeV1 + Send> CircuitTaskInputProviderV1
    for RetainedCircuitTaskDataV1<C>
{
    fn resolve(
        &mut self,
        request: &CircuitTaskRequestV1,
        dispatch: &CircuitDispatchV2,
        completed: &BTreeMap<u64, CircuitCellExecutionV1>,
        mode: CircuitTaskInputModeV1,
    ) -> Result<CellStepInputV1, Error> {
        let mut data = self.inner.lock().map_err(|_| Error::Unavailable)?;
        let run = data.source(&request.start.run_id)?.clone();
        if mode == CircuitTaskInputModeV1::Prepare
            && data
                .archive
                .journal
                .get(&format!("withdrawn:{}", request.start.run_id))?
                .is_some()
        {
            return Err(Error::Unavailable);
        }
        if data
            .archive
            .journal
            .get(&format!("request:{}", request.start.run_id))?
            != Some(&request_value(request))
            || dispatch.run_id != request.start.run_id
            || dispatch.scope_digest != request.start.scope_digest
        {
            return Err(Error::InvalidBinding);
        }
        let node = data
            .nodes
            .get(&(dispatch.program_id.clone(), dispatch.node_id.clone()))
            .ok_or(Error::InvalidBinding)?
            .clone();
        let observation = match &node.source {
            CircuitTaskDataSourceV1::Root => run.observation.clone(),
            CircuitTaskDataSourceV1::Predecessor {
                cell_id,
                bundle_digest,
                state_schema_digest,
            } => {
                if dispatch.input_schema != circuit_cell_output_schema_v2() {
                    return Err(Error::InvalidBinding);
                }
                let output = completed
                    .values()
                    .find(|execution| {
                        execution.decision.scope.cell_id == *cell_id
                            && execution.completion.output_digest == dispatch.input_digest
                    })
                    .ok_or(Error::ReconciliationRequired)?;
                let ports = decode_circuit_cell_ports_v2(&output.output)?;
                let scope = run.scope(&data.identity, cell_id)?;
                if output.decision.scope != scope
                    || ports.scope_digest != scope.digest()
                    || ports.bundle_digest != *bundle_digest
                    || ports.state_schema_digest != *state_schema_digest
                    || ports.source_frontier != run.source_frontier
                {
                    return Err(Error::InvalidBinding);
                }
                output.output.clone()
            }
        };
        if observation.len() > node.cell.max_input_bytes
            || Sha256Digest::for_bytes(&observation) != dispatch.input_digest
        {
            return Err(Error::InvalidBinding);
        }
        if let Some(input) = data.archive.read(&node.cell, dispatch)? {
            validate_input(&data.identity, &run, &node, dispatch, &observation, &input)?;
            if mode == CircuitTaskInputModeV1::Prepare {
                data.archive.journal.require_retained_or_reserved(
                    &format!("result:{}:{}", dispatch.run_id, dispatch.activation_id),
                    capacity::result_body_bytes(&node.cell, &input, dispatch)?,
                )?;
            }
            return Ok(input);
        }
        if mode == CircuitTaskInputModeV1::Readback {
            return Err(Error::ReconciliationRequired);
        }
        let now = (data.clock)();
        if now.circuit_millis < request.start.created_at_ms
            || now.circuit_millis >= request.deadline_ms
        {
            return Err(Error::DeadlineExceeded);
        }
        let remaining = (request.deadline_ms - now.circuit_millis)
            .checked_mul(1_000)
            .ok_or(Error::InvalidBinding)?;
        let input = CellStepInputV1 {
            operation_id: circuit_cell_operation_id_v1(dispatch)?,
            scope: run.scope(&data.identity, &node.cell.cell_id)?,
            source_frontier: run.source_frontier,
            objective_digest: run.objective_digest,
            ndu_snapshot_digest: run.ndu_snapshot_digest,
            monotonic_micros: now.cell_micros,
            deadline_micros: now
                .cell_micros
                .checked_add(remaining)
                .ok_or(Error::InvalidBinding)?,
            observation,
            candidates: node.candidates.clone(),
        };
        let result_bytes = capacity::result_body_bytes(&node.cell, &input, dispatch)?;
        data.archive
            .retain_with_result_budget(&node.cell, dispatch, &input, result_bytes)?;
        Ok(input)
    }
}

fn request_value(request: &CircuitTaskRequestV1) -> Value {
    json!({"start": request.start, "objective": request.objective_digest.to_string(), "deadline": request.deadline_ms})
}

fn validate_input(
    identity: &AgentdIdentity,
    run: &CircuitTaskRunSourceV1,
    node: &CircuitTaskNodeSourceV1,
    dispatch: &CircuitDispatchV2,
    observation: &[u8],
    input: &CellStepInputV1,
) -> Result<(), Error> {
    if input.operation_id != circuit_cell_operation_id_v1(dispatch)?
        || input.scope != run.scope(identity, &node.cell.cell_id)?
        || input.source_frontier != run.source_frontier
        || input.objective_digest != run.objective_digest
        || input.ndu_snapshot_digest != run.ndu_snapshot_digest
        || input.observation != observation
        || input.candidates != node.candidates
    {
        return Err(Error::InvalidBinding);
    }
    Ok(())
}
