//! Prospective Cell provenance stored by the existing Memory owner.
//!
//! This bounded manifest contains original request bytes and must be published
//! through the caller's existing Memory write authority. It grants no access.
//! Old Memory text or Decisions are never converted implicitly. The concrete
//! owner adapters live in cell_decision_replay; no daemon composition is added.

use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::ProductionDecisionV2;
use codex_hepta_learning_ledger::ProductionLedgerError;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellCandidateMaskV1;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellHistoricalAdmissionV1;
use codex_hepta_neuron::CellHistoricalCheckpointQueryV1;
use codex_hepta_neuron::CellOwnerJournalV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::CellStepInputV1;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::NeuronModelRequestV1;
use codex_hepta_neuron::canonical_cell_step_request_digest_v1;
use codex_hepta_neuron::canonical_feature_vector_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

const SCHEMA: &str = "hepta.agentd.cell-decision-source.v1";
const MAX_MANIFEST_BYTES: usize = 64 * 1024;

#[derive(Debug, thiserror::Error)]
pub enum CellDecisionSourceErrorV1 {
    #[error("Cell Decision source: {0}")]
    Binding(&'static str),
    #[error("Cell history: {0}")]
    Cell(#[from] CellExecutionError),
    #[error("Memory source: {0}")]
    Source(#[from] crate::SharedTerminalCellError),
    #[error("learning owner: {0}")]
    Learning(#[from] crate::AgentdIntuitionPolicyError),
    #[error("ledger: {0}")]
    Ledger(#[from] ProductionLedgerError),
    #[error("source manifest: {0}")]
    Manifest(#[from] serde_json::Error),
    #[error("Decision committed, subsequent source check failed: {source}")]
    CommittedSourceUnavailable {
        receipt: Box<AppendReceipt>,
        source: Box<CellDecisionSourceErrorV1>,
    },
}

/// Exact new Decision to sign using the existing Generator evidence interface.
/// No signing key, source grant, Cell inference or effect authority is issued.
pub struct PreparedCellDecisionV1 {
    pub(crate) decision: ProductionDecisionV2,
    pub(crate) source: SharedExperienceUseV1,
}

impl PreparedCellDecisionV1 {
    pub fn decision(&self) -> &ProductionDecisionV2 { &self.decision }

    pub fn signing_payload(&self) -> Result<Vec<u8>, CellDecisionSourceErrorV1> {
        Ok(decision_signing_payload_v2(&self.decision)?)
    }
}

// Explicit wire fields avoid changing the existing Cell journal protocol.
// The full semantic preimage permits an independent cold read to verify the
// objective, masks and deadline against the committed semantic request digest.
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Manifest {
    schema: String,
    header: String,
    sequence: u64,
    chain: String,
    definition: String,
    request: String,
    agent: String,
    cell: String,
    run: String,
    principal: String,
    operation: String,
    semantic: String,
    frontier: String,
    objective: String,
    ndu: String,
    request_monotonic_micros: u64,
    deadline_micros: u64,
    observation: Vec<u8>,
    candidates: Vec<(String, bool)>,
}

/// Produce Memory content from a real witnessed Cell commit and its original
/// semantic input. This reads only; the caller must separately publish these
/// sensitive request bytes with its existing Memory authority and Replay policy.
pub fn cell_decision_source_manifest_v1<W: AnchorWitnessStore>(
    owner: &mut CellOwnerJournalV1<W>,
    query: CellHistoricalCheckpointQueryV1,
    definition: &CellDefinitionV1,
    input: &CellStepInputV1,
) -> Result<String, CellDecisionSourceErrorV1> {
    if input.observation.len() > 16 * 1024 || input.candidates.len() > 128 {
        return Err(CellDecisionSourceErrorV1::Binding("manifest input bounds"));
    }
    let history = owner.witnessed_admission_history(std::slice::from_ref(&query))?;
    let row = &history.admissions[0];
    if input.scope != query.scope || input.operation_id != query.operation_id
        || canonical_cell_step_request_digest_v1(definition, input)? != query.semantic_request_digest
        || definition.semantic_digest()? != row.checkpoint.partition_snapshot.definition_digest
    {
        return Err(CellDecisionSourceErrorV1::Binding("original Cell semantic input"));
    }
    let manifest = Manifest {
        schema: SCHEMA.into(), header: history.journal_header_digest.to_string(),
        sequence: query.commit_frame_anchor.sequence,
        chain: query.commit_frame_anchor.checkpoint_digest.to_string(),
        definition: definition.semantic_digest()?.to_string(),
        request: request_digest(&row.admission_at_commit.model_request).to_string(),
        agent: input.scope.agent_id.to_string(), cell: input.scope.cell_id.to_string(),
        run: input.scope.run_id.to_string(), principal: input.scope.principal_digest.to_string(),
        operation: input.operation_id.to_string(), semantic: query.semantic_request_digest.to_string(),
        frontier: input.source_frontier.to_string(), objective: input.objective_digest.to_string(),
        ndu: input.ndu_snapshot_digest.to_string(), request_monotonic_micros: input.monotonic_micros,
        deadline_micros: input.deadline_micros, observation: input.observation.clone(),
        candidates: input.candidates.iter().map(|c| (c.candidate_id.to_string(), c.allowed)).collect(),
    };
    let content = serde_json::to_string(&manifest)?;
    if content.len() > MAX_MANIFEST_BYTES {
        return Err(CellDecisionSourceErrorV1::Binding("manifest byte bound"));
    }
    Ok(content)
}

impl Manifest {
    pub(crate) fn read<W: AnchorWitnessStore>(
        source: &SharedExperienceUseV1,
        owner: &mut CellOwnerJournalV1<W>,
        definition: &CellDefinitionV1,
    ) -> Result<(Self, CellHistoricalAdmissionV1), CellDecisionSourceErrorV1> {
        let (manifest, query) = Self::parse(source, definition)?;
        let mut history = owner.witnessed_admission_history(&[query])?;
        let row = history.admissions.remove(0);
        manifest.require_history(history.journal_header_digest, &row)?;
        Ok((manifest, row))
    }

    pub(crate) fn parse(
        source: &SharedExperienceUseV1,
        definition: &CellDefinitionV1,
    ) -> Result<(Self, CellHistoricalCheckpointQueryV1), CellDecisionSourceErrorV1> {
        let content = &source.memory().content;
        if content.len() > MAX_MANIFEST_BYTES {
            return Err(CellDecisionSourceErrorV1::Binding("manifest byte bound"));
        }
        let manifest: Self = serde_json::from_str(content)?;
        if manifest.schema != SCHEMA || serde_json::to_string(&manifest)? != *content
            || manifest.observation.len() > 16 * 1024 || !(1..=128).contains(&manifest.candidates.len())
        {
            return Err(CellDecisionSourceErrorV1::Binding("canonical source manifest"));
        }
        let scope = CellScopeV1 {
            agent_id: id(&manifest.agent)?, cell_id: id(&manifest.cell)?, run_id: id(&manifest.run)?,
            principal_digest: digest(&manifest.principal)?,
        };
        let query = CellHistoricalCheckpointQueryV1 {
            commit_frame_anchor: JournalAnchor { sequence: manifest.sequence, checkpoint_digest: digest(&manifest.chain)? },
            scope: scope.clone(), operation_id: id(&manifest.operation)?, semantic_request_digest: digest(&manifest.semantic)?,
        };
        let input = CellStepInputV1 {
            operation_id: query.operation_id.clone(), scope,
            source_frontier: digest(&manifest.frontier)?, objective_digest: digest(&manifest.objective)?,
            ndu_snapshot_digest: digest(&manifest.ndu)?, monotonic_micros: manifest.request_monotonic_micros,
            deadline_micros: manifest.deadline_micros, observation: manifest.observation.clone(),
            candidates: manifest.candidates.iter().map(|(name, allowed)| Ok(CellCandidateMaskV1 {
                candidate_id: id(name)?, allowed: *allowed,
            })).collect::<Result<_, CellDecisionSourceErrorV1>>()?,
        };
        if canonical_cell_step_request_digest_v1(definition, &input)? != query.semantic_request_digest
            || definition.semantic_digest()? != digest(&manifest.definition)?
        {
            return Err(CellDecisionSourceErrorV1::Binding("manifest semantic input"));
        }
        Ok((manifest, query))
    }

    pub(crate) fn require_history(
        &self,
        journal_header_digest: Digest32,
        row: &CellHistoricalAdmissionV1,
    ) -> Result<(), CellDecisionSourceErrorV1> {
        if journal_header_digest != digest(&self.header)?
            || row.checkpoint.partition_snapshot.definition_digest != digest(&self.definition)?
            || request_digest(&row.admission_at_commit.model_request) != digest(&self.request)?
        {
            return Err(CellDecisionSourceErrorV1::Binding("manifest Cell history"));
        }
        Ok(())
    }

    pub(crate) fn require_decision(
        &self, objective: Digest32, candidate_ids: &[StableId], selected: &StableId,
        row: &CellHistoricalAdmissionV1,
    ) -> Result<(), CellDecisionSourceErrorV1> {
        let mut actual = row.checkpoint.receipt.policy.iter().map(|c| &c.candidate_id).collect::<Vec<_>>();
        let mut expected = candidate_ids.iter().collect::<Vec<_>>();
        actual.sort(); expected.sort();
        if objective != digest(&self.objective)? || actual != expected
            || selected != &row.checkpoint.receipt.selected_candidate
        {
            return Err(CellDecisionSourceErrorV1::Binding("Decision and committed Cell choice"));
        }
        Ok(())
    }
}

pub(crate) fn source_support(source: &SharedExperienceUseV1) -> Result<Digest32, CellDecisionSourceErrorV1> {
    digest(source.source_support_digest().as_str())
}

pub(crate) fn decision_support(source: &SharedExperienceUseV1) -> Result<Digest32, CellDecisionSourceErrorV1> {
    Ok(Digest32::of_parts(&[
        b"hepta.agentd.cell-decision-support.v1\0",
        source_support(source)?.as_array(),
        Digest32::of_bytes(source.memory().content.as_bytes()).as_array(),
    ]))
}

fn request_digest(request: &NeuronModelRequestV1) -> Digest32 {
    let mut bytes = b"hepta.agentd.cell-model-request.v1\0".to_vec();
    for value in [&request.request_id, &request.config_id, &request.model_id] {
        bytes.extend_from_slice(&(value.as_str().len() as u64).to_be_bytes());
        bytes.extend_from_slice(value.as_str().as_bytes());
    }
    for value in [request.encoder_digest, request.head_digest, request.weights_digest,
        request.input_digest, canonical_feature_vector_digest_v1(&request.feature_vector_q24)] {
        bytes.extend_from_slice(value.as_array());
    }
    bytes.extend_from_slice(&request.generation.get().to_be_bytes());
    bytes.extend_from_slice(&(request.expected_output_width as u64).to_be_bytes());
    Digest32::of_bytes(&bytes)
}

fn id(value: &str) -> Result<StableId, CellDecisionSourceErrorV1> {
    StableId::new(value).map_err(|_| CellDecisionSourceErrorV1::Binding("manifest stable ID"))
}

fn digest(value: &str) -> Result<Digest32, CellDecisionSourceErrorV1> {
    value.parse().map_err(|_| CellDecisionSourceErrorV1::Binding("manifest digest"))
}

#[cfg(test)]
#[path = "cell_decision_source_tests.rs"]
mod tests;
