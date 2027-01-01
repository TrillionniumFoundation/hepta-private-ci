//! Exact host-supplied input binding for a selected Memory Cell run.
//! This descriptor is signed through the existing artifact support_digest. It
//! does not reinterpret any field of the original authenticated RunStart.

use std::collections::BTreeSet;

use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_intelligence::build_legal_candidates;
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellJournalPartitionV1;
use codex_hepta_neuron::CellStepInputV1;
use codex_hepta_neuron::canonical_cell_step_request_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::AgentdMemoryCellHostObservationV1;
use super::failure;
use crate::AgentdError;
use crate::AgentdIdentity;

const MAX_CELLS: usize = 16;

/// One original, frozen input and definition. Input construction remains with
/// the host; the source frontier binds the original RunStart and clock epoch.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdMemoryCellPlanV1 {
    pub definition: CellDefinitionV1,
    pub input: CellStepInputV1,
    pub writer_epoch: u64,
}

/// Read-only commitments for independent artifact publication/selection. No
/// constructor here signs a selection or admits a RunStart.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdMemoryCellRunBindingV1 {
    pub(super) record: RunStartRecordV1,
    pub(super) agent_id: StableId,
    pub(super) canonical_snapshot_digest: Digest32,
    pub(super) canonical_candidates_digest: Digest32,
    pub(super) clock_epoch: Digest32,
    pub(super) plans: Vec<AgentdMemoryCellPlanV1>,
    table_digest: Digest32,
    support_digest: Digest32,
    host_observation: Option<AgentdMemoryCellHostObservationV1>,
}

impl AgentdMemoryCellRunBindingV1 {
    pub fn new(
        record: RunStartRecordV1,
        agent_id: StableId,
        canonical_snapshot_digest: Digest32,
        canonical_candidates_digest: Digest32,
        clock_epoch: Digest32,
        plans: Vec<AgentdMemoryCellPlanV1>,
    ) -> Result<Self, AgentdError> {
        Self::new_bound(
            record,
            agent_id,
            canonical_snapshot_digest,
            canonical_candidates_digest,
            clock_epoch,
            plans,
            /*host_observation*/ None,
        )
    }

    /// A host descriptor is not provenance or authority. Its complete bytes and
    /// profile enter the independently selected support contract.
    pub fn new_with_host_observation(
        record: RunStartRecordV1,
        agent_id: StableId,
        canonical_snapshot_digest: Digest32,
        canonical_candidates_digest: Digest32,
        clock_epoch: Digest32,
        plans: Vec<AgentdMemoryCellPlanV1>,
        host_observation: AgentdMemoryCellHostObservationV1,
    ) -> Result<Self, AgentdError> {
        Self::new_bound(
            record,
            agent_id,
            canonical_snapshot_digest,
            canonical_candidates_digest,
            clock_epoch,
            plans,
            Some(host_observation),
        )
    }

    fn new_bound(
        record: RunStartRecordV1,
        agent_id: StableId,
        canonical_snapshot_digest: Digest32,
        canonical_candidates_digest: Digest32,
        clock_epoch: Digest32,
        plans: Vec<AgentdMemoryCellPlanV1>,
        host_observation: Option<AgentdMemoryCellHostObservationV1>,
    ) -> Result<Self, AgentdError> {
        if record.disposition != RunStartObjectiveDispositionV1::Compiled
            || record.admission.authority.grants_any()
            || record.snapshot.objective_digest.is_zero()
            || record.admission.admitted_source_digest.is_zero()
            || record.authentication.scope_digest.is_zero()
            || canonical_snapshot_digest.is_zero()
            || canonical_candidates_digest.is_zero()
            || clock_epoch.is_zero()
            || record.objective_semantic_bytes.is_empty()
            || record.objective_semantic_bytes.len() > 256 * 1024
            || record.objective_function_v1_bytes.is_empty()
            || record.objective_function_v1_bytes.len() > 65_536
            || Digest32::of_bytes(&record.objective_semantic_bytes)
                != record.snapshot.objective_digest
            || Digest32::of_bytes(&record.objective_function_v1_bytes)
                != record.objective_function_v1_digest
            || !(1..=MAX_CELLS).contains(&plans.len())
        {
            return Err(failure("invalid run binding"));
        }
        let frontier = Self::source_frontier_bound(
            &record,
            &agent_id,
            canonical_snapshot_digest,
            canonical_candidates_digest,
            clock_epoch,
            &plans,
            host_observation.as_ref(),
        )?;
        let expected_observation = host_observation.as_ref().map_or(
            record.objective_function_v1_bytes.as_slice(),
            AgentdMemoryCellHostObservationV1::bytes,
        );
        let mut cells = BTreeSet::new();
        let mut table = b"hepta.agentd.memory-cell-table.v1".to_vec();
        table.extend_from_slice(&(plans.len() as u64).to_be_bytes());
        for plan in &plans {
            let input = &plan.input;
            if !cells.insert(plan.definition.cell_id.clone())
                || plan.writer_epoch == 0
                || input.scope.cell_id != plan.definition.cell_id
                || input.scope.agent_id != agent_id
                || input.scope.run_id != record.snapshot.run_id
                || input.scope.principal_digest != record.authentication.scope_digest
                || input.source_frontier != frontier
                || input.objective_digest != record.snapshot.objective_digest
                || input.observation.as_slice() != expected_observation
                || input.observation.len() > plan.definition.max_input_bytes
                || input.ndu_snapshot_digest.is_zero()
                || input.monotonic_micros == 0
                || input.deadline_micros <= input.monotonic_micros
                || input.candidates.len() != plan.definition.candidates.len()
                || input
                    .candidates
                    .iter()
                    .zip(&plan.definition.candidates)
                    .any(|(mask, candidate)| mask.candidate_id != candidate.candidate_id)
            {
                return Err(failure("cell input differs from frozen run"));
            }
            table.extend_from_slice(
                plan.definition
                    .semantic_digest()
                    .map_err(failure)?
                    .as_array(),
            );
            table.extend_from_slice(input.scope.digest().as_array());
            table.extend_from_slice(&plan.writer_epoch.to_be_bytes());
            table.extend_from_slice(
                canonical_cell_step_request_digest_v1(&plan.definition, input)
                    .map_err(failure)?
                    .as_array(),
            );
        }
        let table_digest = Digest32::of_bytes(&table);
        let support_digest = support_digest(
            &record,
            &agent_id,
            canonical_snapshot_digest,
            canonical_candidates_digest,
            clock_epoch,
            table_digest,
        );
        let support_digest = host_observation
            .as_ref()
            .map_or(support_digest, |value| value.bind_support(support_digest));
        Ok(Self {
            record,
            agent_id,
            canonical_snapshot_digest,
            canonical_candidates_digest,
            clock_epoch,
            plans,
            table_digest,
            support_digest,
            host_observation,
        })
    }

    /// Bind the entire frozen table/input and clock in the journal header.
    /// Normalize only the frontier field while deriving this value, avoiding a
    /// circular hash. The caller installs the resulting value once in every
    /// original input; new() rejects any different value.
    pub fn source_frontier(
        record: &RunStartRecordV1,
        agent_id: &StableId,
        canonical_snapshot_digest: Digest32,
        canonical_candidates_digest: Digest32,
        clock_epoch: Digest32,
        plans: &[AgentdMemoryCellPlanV1],
    ) -> Result<Digest32, AgentdError> {
        Self::source_frontier_bound(
            record,
            agent_id,
            canonical_snapshot_digest,
            canonical_candidates_digest,
            clock_epoch,
            plans,
            /*host_observation*/ None,
        )
    }

    pub fn source_frontier_with_host_observation(
        record: &RunStartRecordV1,
        agent_id: &StableId,
        canonical_snapshot_digest: Digest32,
        canonical_candidates_digest: Digest32,
        clock_epoch: Digest32,
        plans: &[AgentdMemoryCellPlanV1],
        host_observation: &AgentdMemoryCellHostObservationV1,
    ) -> Result<Digest32, AgentdError> {
        Self::source_frontier_bound(
            record,
            agent_id,
            canonical_snapshot_digest,
            canonical_candidates_digest,
            clock_epoch,
            plans,
            Some(host_observation),
        )
    }

    fn source_frontier_bound(
        record: &RunStartRecordV1,
        agent_id: &StableId,
        canonical_snapshot_digest: Digest32,
        canonical_candidates_digest: Digest32,
        clock_epoch: Digest32,
        plans: &[AgentdMemoryCellPlanV1],
        host_observation: Option<&AgentdMemoryCellHostObservationV1>,
    ) -> Result<Digest32, AgentdError> {
        if !(1..=MAX_CELLS).contains(&plans.len())
            || record.objective_semantic_bytes.len() > 256 * 1024
            || record.objective_function_v1_bytes.len() > 65_536
        {
            return Err(failure("invalid complete table or original body size"));
        }
        let base = support_digest(
            record,
            agent_id,
            canonical_snapshot_digest,
            canonical_candidates_digest,
            clock_epoch,
            Digest32::ZERO,
        );
        let base = host_observation.map_or(base, |value| value.bind_support(base));
        let mut bytes = b"hepta.agentd.memory-cell-source-frontier.v2".to_vec();
        bytes.extend_from_slice(base.as_array());
        bytes.extend_from_slice(&(plans.len() as u64).to_be_bytes());
        for plan in plans {
            if plan.input.observation.len() > 65_536 {
                return Err(failure("input exceeds Cell profile"));
            }
            let mut normalized = plan.input.clone();
            normalized.source_frontier = base;
            bytes.extend_from_slice(&plan.writer_epoch.to_be_bytes());
            bytes.extend_from_slice(
                canonical_cell_step_request_digest_v1(&plan.definition, &normalized)
                    .map_err(failure)?
                    .as_array(),
            );
        }
        Ok(Digest32::of_bytes(&bytes))
    }

    pub fn host_observation(&self) -> Option<&AgentdMemoryCellHostObservationV1> {
        self.host_observation.as_ref()
    }

    pub fn support_digest(&self) -> Digest32 {
        self.support_digest
    }

    pub fn table_digest(&self) -> Digest32 {
        self.table_digest
    }

    pub(super) fn partitions(&self) -> Vec<CellJournalPartitionV1> {
        self.plans
            .iter()
            .map(|plan| CellJournalPartitionV1 {
                scope: plan.input.scope.clone(),
                definition: plan.definition.clone(),
                source_frontier: plan.input.source_frontier,
                writer_epoch: plan.writer_epoch,
            })
            .collect()
    }

    pub(super) fn require_invocation(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        request: &CanonicalIntelligenceRunRequestV1,
    ) -> Result<(), AgentdError> {
        if &self.record != record
            || self.agent_id.as_str() != identity.agent_id.as_str()
            || self.canonical_snapshot_digest != request.snapshot.digest()
            || self.canonical_candidates_digest
                != build_legal_candidates(request.legal_candidates.clone())
                    .map_err(failure)?
                    .candidate_set_digest
            || request.run_id != record.snapshot.run_id
            || request.snapshot.objective_digest() != record.snapshot.objective_digest
        {
            return Err(failure("host resource does not match original RunStart"));
        }
        Ok(())
    }
}

fn push(bytes: &mut Vec<u8>, value: &[u8]) {
    bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
    bytes.extend_from_slice(value);
}

// Explicit V2 encoding also binds the separate canonical legal-candidate digest. Authority and disposition
// have one admitted value, checked above; all three original model-related
// snapshot digests retain their original meaning and bytes.
fn support_digest(
    record: &RunStartRecordV1,
    agent_id: &StableId,
    snapshot: Digest32,
    candidates: Digest32,
    clock: Digest32,
    table: Digest32,
) -> Digest32 {
    let mut bytes = b"hepta.agentd.memory-cell-run-support.v2".to_vec();
    let auth = &record.authentication;
    let admission = &record.admission;
    let run = &record.snapshot;
    for id in [
        agent_id,
        &auth.issuer_id,
        &auth.message_id,
        &admission.profile_id,
        &run.run_id,
    ] {
        push(&mut bytes, id.as_str().as_bytes());
    }
    for number in [
        auth.key_epoch,
        auth.sequence,
        auth.expires_at_ms,
        admission.profile_revision,
        admission.observed_at_unix_micros,
        admission.deadline_unix_micros,
        run.authority_epoch,
        run.generation,
    ] {
        bytes.extend_from_slice(&number.to_be_bytes());
    }
    for digest in [
        auth.scope_digest,
        auth.signed_body_digest,
        admission.profile_digest,
        admission.supplied_source_digest,
        admission.intent_digest,
        admission.admitted_source_digest,
        run.objective_digest,
        run.hard_constraint_digest,
        run.preference_state_digest,
        run.model_tuple_digest,
        run.prompt_registry_digest,
        run.artifact_set_digest,
        run.fence_digest,
        record.runtime_body_digest,
        record.objective_function_v1_digest,
        snapshot,
        candidates,
        clock,
        table,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&auth.signature);
    push(&mut bytes, &record.objective_semantic_bytes);
    push(&mut bytes, &record.objective_function_v1_bytes);
    Digest32::of_bytes(&bytes)
}
