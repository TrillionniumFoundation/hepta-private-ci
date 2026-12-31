//! Cell provenance at the existing qualified Decision / sole LedgerWriter boundary.
//! This is an explicit signed candidate mapping, not evidence that the qualified
//! scorer was trained from Cell state, source-use permission, or effect authority.
//! Cell monotonic timestamps are retained as Cell clocks, not effect timestamps.

use std::collections::BTreeSet;

use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellCandidateKindV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellHistoricalCheckpointV1;
use codex_hepta_neuron::CellKernelV1;
use codex_hepta_neuron::CellPopulationRunV1;
use codex_hepta_neuron::CellStepInputV1;
use codex_hepta_neuron::SparseConfig;

use super::*;

/// Host-declared, Generator-signed mapping of the complete two candidate sets.
/// Equal spelling alone never supplies a mapping.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellIntuitionActionMappingV1 {
    pub cell_candidate_id: StableId,
    pub decision_candidate_id: StableId,
}

#[derive(Debug, thiserror::Error)]
pub enum AgentdCellIntuitionErrorV1 {
    /// This call rejected source use. It does not imply that an earlier call
    /// failed to commit; retain original append or indeterminate receipts.
    #[error("Cell source: {0}")]
    Source(#[from] CellExecutionError),
    #[error("qualified Decision: {0}")]
    Policy(#[from] AgentdIntuitionPolicyError),
    #[error("Cell source, objective, selected candidate or mapping mismatch")]
    BindingMismatch,
}

/// The original typed source is retained for inspection. No getter releases the
/// inner prepared Decision, so commit cannot bypass source revalidation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PreparedAgentdCellIntuitionDecisionV1<K: CellKernelV1 = SparseConfig> {
    inner: PreparedAgentdIntuitionDecisionV3,
    input: CellStepInputV1,
    mapping: Vec<CellIntuitionActionMappingV1>,
    source: CellHistoricalCheckpointV1<K>,
    source_binding_digest: Digest32,
}

impl<K: CellKernelV1> PreparedAgentdCellIntuitionDecisionV1<K> {
    pub fn source(&self) -> &CellHistoricalCheckpointV1<K> {
        &self.source
    }

    pub fn source_binding_digest(&self) -> Digest32 {
        self.source_binding_digest
    }

    pub fn production_decision(&self) -> Result<&ProductionDecisionV2, AgentdCellIntuitionErrorV1> {
        self.inner
            .production
            .as_ref()
            .ok_or(AgentdCellIntuitionErrorV1::BindingMismatch)
    }

    pub fn decision_signing_payload(&self) -> Result<Vec<u8>, AgentdCellIntuitionErrorV1> {
        self.inner
            .decision_signing_payload()?
            .ok_or(AgentdCellIntuitionErrorV1::BindingMismatch)
    }
}

impl AgentdIntuitionPolicyHostV1 {
    /// Bind an already qualified selected Decision to the original owned Cell
    /// step. The source is read from the journal, never a caller-held receipt.
    /// This adds a required candidate-consistency gate; it does not assert that
    /// the independent calibrated scorer consumed the Cell's readout.
    pub fn bind_cell_decision_v1<W: AnchorWitnessStore, K: CellKernelV1>(
        &self,
        run: &mut CellPopulationRunV1<W, K>,
        mut prepared: PreparedAgentdIntuitionDecisionV3,
        input: CellStepInputV1,
        mapping: Vec<CellIntuitionActionMappingV1>,
    ) -> Result<PreparedAgentdCellIntuitionDecisionV1<K>, AgentdCellIntuitionErrorV1> {
        self.require_identity(&prepared.owner_agent_id, prepared.owner_spawn_generation)?;
        let production = prepared
            .production
            .as_mut()
            .ok_or(AgentdCellIntuitionErrorV1::BindingMismatch)?;
        let (source_binding_digest, source) =
            resolve_binding(run, &self.agent_id, &input, &mapping, production)?;
        let mut bytes = b"hepta.agentd.cell-intuition-support.v1\0".to_vec();
        bytes.extend_from_slice(production.support_digest.as_array());
        bytes.extend_from_slice(source_binding_digest.as_array());
        production.support_digest = Digest32::of_bytes(&bytes);
        let payload = decision_signing_payload_v2(production)
            .map_err(AgentdIntuitionPolicyError::Learning)?;
        let mut bytes = b"hepta.agentd.cell-intuition-prepared.v1\0".to_vec();
        bytes.extend_from_slice(prepared.prepared_digest.as_array());
        bytes.extend_from_slice(source_binding_digest.as_array());
        bytes.extend_from_slice(Digest32::of_bytes(&payload).as_array());
        prepared.prepared_digest = Digest32::of_bytes(&bytes);
        Ok(PreparedAgentdCellIntuitionDecisionV1 {
            inner: prepared,
            input,
            mapping,
            source,
            source_binding_digest,
        })
    }

    /// Re-read the original source inside the existing sole-writer critical
    /// section, before the Generator signature check and durable append.
    /// The bounded scan performs no recovery, dispatch, witness CAS or async I/O.
    /// The source epoch/frontier must still match; later commits in that epoch
    /// may advance the shared head without changing this operation's binding.
    #[allow(clippy::too_many_arguments)]
    pub fn commit_cell_decision_v1<W: AnchorWitnessStore, K: CellKernelV1>(
        &self,
        agent_id: &AgentId,
        spawn_generation: u64,
        run: &mut CellPopulationRunV1<W, K>,
        prepared: PreparedAgentdCellIntuitionDecisionV1<K>,
        expected_ledger_head: Digest32,
        evidence: SignedLearningEvidenceV1,
        now: u64,
    ) -> Result<AgentdIntuitionDecisionReceiptV2, AgentdCellIntuitionErrorV1> {
        let production = prepared.production_decision()?.clone();
        let PreparedAgentdCellIntuitionDecisionV1 {
            inner,
            input,
            mapping,
            source_binding_digest,
            ..
        } = prepared;
        let mut source_failure = None;
        let result = self.commit_v3_with_clock(
            agent_id,
            spawn_generation,
            inner,
            expected_ledger_head,
            Some(evidence),
            || match resolve_binding(run, &self.agent_id, &input, &mapping, &production) {
                Ok((digest, _)) if digest == source_binding_digest => Ok(now),
                result => {
                    source_failure = Some(match result {
                        Err(error) => error,
                        Ok(_) => AgentdCellIntuitionErrorV1::BindingMismatch,
                    });
                    Err(AgentdIntuitionPolicyError::InvalidHost(
                        "Cell source rejected",
                    ))
                }
            },
        );
        if let Some(error) = source_failure {
            return Err(error);
        }
        // Preserve an indeterminate-after-commit receipt in the original error.
        result.map_err(Into::into)
    }
}

fn resolve_binding<W: AnchorWitnessStore, K: CellKernelV1>(
    run: &mut CellPopulationRunV1<W, K>,
    agent_id: &AgentId,
    input: &CellStepInputV1,
    mapping: &[CellIntuitionActionMappingV1],
    production: &ProductionDecisionV2,
) -> Result<(Digest32, CellHistoricalCheckpointV1<K>), AgentdCellIntuitionErrorV1> {
    if input.scope.agent_id.as_str() != agent_id.to_string()
        || input.objective_digest != production.objective_digest
    {
        return Err(AgentdCellIntuitionErrorV1::BindingMismatch);
    }
    let mut history = run.witnessed_step_history(input)?;
    let source = history
        .checkpoints
        .pop()
        .ok_or(AgentdCellIntuitionErrorV1::BindingMismatch)?;
    let current = run.snapshot(&input.scope)?;
    if current.source_frontier != source.partition_snapshot.source_frontier
        || current.writer_epoch != source.partition_snapshot.writer_epoch
    {
        return Err(CellExecutionError::StaleSource.into());
    }
    let receipt = &source.receipt;
    if receipt.deadline_exceeded
        || mapping.len() != receipt.policy.len()
        || mapping.len() != production.candidate_ids.len()
    {
        return Err(AgentdCellIntuitionErrorV1::BindingMismatch);
    }
    if run.frozen_candidate_kind(&input.scope, &receipt.selected_candidate)?
        != CellCandidateKindV1::Action
    {
        return Err(AgentdCellIntuitionErrorV1::BindingMismatch);
    }
    for entry in mapping {
        let is_abstain = run.frozen_candidate_kind(&input.scope, &entry.cell_candidate_id)?
            == CellCandidateKindV1::Abstain;
        // ProductionDecisionV2 reserves this identifier at the original host boundary.
        if is_abstain != (entry.decision_candidate_id.as_str() == "abstain") {
            return Err(AgentdCellIntuitionErrorV1::BindingMismatch);
        }
    }
    let cells: BTreeSet<_> = mapping.iter().map(|m| &m.cell_candidate_id).collect();
    let decisions: BTreeSet<_> = mapping.iter().map(|m| &m.decision_candidate_id).collect();
    if cells.len() != mapping.len()
        || decisions.len() != mapping.len()
        || cells != receipt.policy.iter().map(|p| &p.candidate_id).collect()
        || decisions != production.candidate_ids.iter().collect()
        || !receipt
            .policy
            .iter()
            .any(|p| p.candidate_id == receipt.selected_candidate && p.allowed)
        || !mapping.iter().any(|m| {
            m.cell_candidate_id == receipt.selected_candidate
                && m.decision_candidate_id == production.selected_candidate_id
        })
    {
        return Err(AgentdCellIntuitionErrorV1::BindingMismatch);
    }
    let mut bytes = b"hepta.agentd.cell-intuition-source.v1\0".to_vec();
    for digest in [
        history.journal_header_digest,
        source.commit_frame_anchor.checkpoint_digest,
        source.partition_snapshot.definition_digest,
        receipt.bundle_digest,
        input.scope.principal_digest,
        receipt.semantic_request_digest,
        receipt.operation_digest,
        receipt.source_frontier,
        receipt.checkpoint_before,
        receipt.checkpoint_after,
        receipt.model_output_digest,
        input.objective_digest,
        input.ndu_snapshot_digest,
        production.run_snapshot_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for value in [
        source.commit_frame_anchor.sequence,
        source.partition_snapshot.writer_epoch,
        source.partition_snapshot.revision,
        input.monotonic_micros,
        input.deadline_micros,
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    for value in [
        &input.scope.agent_id,
        &input.scope.cell_id,
        &input.scope.run_id,
        &receipt.operation_id,
        &receipt.selected_candidate,
        &production.record_id,
        &production.episode_id,
        &production.selected_candidate_id,
    ] {
        push_id(&mut bytes, value);
    }
    let mut ordered: Vec<_> = mapping.iter().collect();
    ordered.sort_by(|a, b| a.cell_candidate_id.cmp(&b.cell_candidate_id));
    bytes.extend_from_slice(&(ordered.len() as u64).to_be_bytes());
    for value in ordered {
        push_id(&mut bytes, &value.cell_candidate_id);
        push_id(&mut bytes, &value.decision_candidate_id);
    }
    Ok((Digest32::of_bytes(&bytes), source))
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    bytes.extend_from_slice(&(value.as_str().len() as u64).to_be_bytes());
    bytes.extend_from_slice(value.as_str().as_bytes());
}
