//! Bind the existing witnessed Cell state to the existing generation session.
//! HCSQ0001 bytes remain a distinct input profile, never a SharedFeatureBatch.
//! This adapter creates no owner, grant, model dispatch loop or completion rule.

use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::sequence_feature_v3::FeatureSequenceIdentityV3;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellDecisionReceiptV1;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellEncodingRequestV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellInputEncoderV1;
use codex_hepta_neuron::CellOwnerJournalReadbackV1;
use codex_hepta_neuron::CellOwnerSnapshotV1;
use codex_hepta_neuron::CellStepInputV1;
use codex_hepta_neuron::canonical_cell_step_request_digest_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::CellSequenceReaderV1;
use crate::model_worker::GenerationOutputValidatorV1;
use crate::model_worker::GenerationWorkerErrorV1;
use crate::model_worker::GenerationWorkerSessionV1;
use crate::model_worker::GenerationWorkerStepReceiptV1;
use crate::model_worker::InferenceWorker;
use crate::model_worker::ModelDriver;
use crate::model_worker::WorkerRequest;
use codex_hepta_ndu::GenerationExecutionDecisionV1;

/// Only this module constructs a binding; public receipt copies are not inputs.
/// The Cell source, clock, definition table and independent witness are still
/// selected by their original host. No new source-use permission is conferred.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct GenerationCellObservationV1 {
    state: CellOwnerSnapshotV1,
    receipt: CellDecisionReceiptV1,
    input_bytes: Vec<u8>,
    input_digest: Digest32,
    observation_digest: Digest32,
    source_identity: FeatureSequenceIdentityV3,
    source_expires_at_ms: u64,
    source_content_digest: Digest32,
}

#[derive(Debug)]
pub enum GenerationCellErrorV1 {
    Cell(CellExecutionError),
    ReaderBindingMismatch,
    NoCommittedCell,
    StaleCell,
    ObservationBindingMismatch,
    InputBindingMismatch,
    Worker(GenerationWorkerErrorV1),
}

impl std::fmt::Display for GenerationCellErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for GenerationCellErrorV1 {}
impl From<CellExecutionError> for GenerationCellErrorV1 {
    fn from(error: CellExecutionError) -> Self {
        Self::Cell(error)
    }
}

impl GenerationCellObservationV1 {
    /// The original writer must have relinquished its exclusive journal lock.
    /// The existing readback view holds a shared lock and checks its own witness.
    /// No caller-supplied Cell receipt is promoted into a generation observation.
    pub fn from_cell_sequence<W: AnchorWitnessStore>(
        view: &CellOwnerJournalReadbackV1<W>,
        reader: &CellSequenceReaderV1<'_>,
        definition: &CellDefinitionV1,
        input: &CellStepInputV1,
    ) -> Result<Self, GenerationCellErrorV1> {
        let definition_digest = definition.semantic_digest()?;
        let runtime = &definition.runtime;
        let selected = NeuronModelRuntimeTupleV1 {
            model_id: runtime.model_id.clone(),
            model_manifest_digest: runtime.model_manifest_digest,
            weights_digest: runtime.weights_digest,
            tokenizer_digest: runtime.tokenizer_digest,
            preprocessor_digest: runtime.preprocessor_digest,
            quantization_digest: runtime.quantization_digest,
            runtime_digest: runtime.runtime_digest,
            device_digest: runtime.device_digest,
        };
        if &selected != reader.runtime()
            || runtime.generation != reader.provider.sequence.identity().base.generation
            || runtime.encoder_digest != reader.provider.sequence.identity().base.encoder_digest
            || input.source_frontier != reader.source_frontier
            || runtime.head_digest != reader.head_digest()
            || runtime.state_width != reader.output_width()
            || input.observation.len() > definition.max_input_bytes
        {
            return Err(GenerationCellErrorV1::ReaderBindingMismatch);
        }
        let state = view.snapshot(&input.scope)?;
        if view.pending_inference(&input.scope)?.is_some() {
            return Err(CellExecutionError::InferencePending.into());
        }
        let semantic = canonical_cell_step_request_digest_v1(definition, input)?;
        let receipt = view
            .lookup(&input.scope, &input.operation_id, semantic)?
            .ok_or(GenerationCellErrorV1::NoCommittedCell)?;
        if state.definition_digest != definition_digest
            || state.scope != input.scope
            || state.source_frontier != input.source_frontier
            || receipt.scope != input.scope
            || receipt.operation_id != input.operation_id
            || receipt.semantic_request_digest != semantic
            || receipt.source_frontier != state.source_frontier
            || receipt.bundle_digest != definition.bundle_digest
            || state
                .checkpoint
                .as_ref()
                .map(codex_hepta_neuron::SparseCheckpoint::digest)
                != Some(receipt.checkpoint_after)
            || receipt.authority != AuthorityPosture::DENY_ALL
        {
            return Err(GenerationCellErrorV1::StaleCell);
        }
        let encoded = reader.encode(&CellEncodingRequestV1 {
            scope: &input.scope,
            source_frontier: input.source_frontier,
            encoder_digest: runtime.encoder_digest,
            observation: &input.observation,
            checkpoint: state.checkpoint.as_ref(),
        })?;
        if encoded.feature_vector_q24.len() != runtime.input_feature_dimension
            || encoded.consumed_bytes != input.observation.len()
            || encoded.truncated_bytes != 0
        {
            return Err(GenerationCellErrorV1::ReaderBindingMismatch);
        }
        let input_bytes = input.observation.clone();
        let input_digest = Digest32::of_bytes(&input_bytes);
        let observation_digest = observation_digest(&state, &receipt, input_digest);
        let source_identity = reader.provider.sequence.identity().clone();
        let source_expires_at_ms = reader.provider.sequence.expires_at_ms();
        let source_content_digest = reader.provider.sequence.content_digest();
        let binding = Self {
            state,
            receipt,
            input_bytes,
            input_digest,
            observation_digest,
            source_identity,
            source_expires_at_ms,
            source_content_digest,
        };
        binding.require_current(view)?;
        Ok(binding)
    }

    pub fn state(&self) -> &CellOwnerSnapshotV1 {
        &self.state
    }
    pub fn cell_receipt(&self) -> &CellDecisionReceiptV1 {
        &self.receipt
    }
    /// The selected driver must consume these exact bytes under this profile.
    pub fn input_bytes(&self) -> &[u8] {
        &self.input_bytes
    }
    pub fn input_digest(&self) -> Digest32 {
        self.input_digest
    }
    pub fn observation_digest(&self) -> Digest32 {
        self.observation_digest
    }

    /// Original admitted sequence identity; not a new source-use grant.
    pub fn source_identity(&self) -> &FeatureSequenceIdentityV3 {
        &self.source_identity
    }
    pub fn source_expires_at_ms(&self) -> u64 {
        self.source_expires_at_ms
    }
    pub fn source_content_digest(&self) -> Digest32 {
        self.source_content_digest
    }

    pub(crate) fn require_current<W: AnchorWitnessStore>(
        &self,
        view: &CellOwnerJournalReadbackV1<W>,
    ) -> Result<(), GenerationCellErrorV1> {
        if view.pending_inference(&self.receipt.scope)?.is_some() {
            return Err(CellExecutionError::InferencePending.into());
        }
        let found = view.lookup(
            &self.receipt.scope,
            &self.receipt.operation_id,
            self.receipt.semantic_request_digest,
        )?;
        if found.as_ref() != Some(&self.receipt)
            || view.snapshot(&self.receipt.scope)? != self.state
        {
            return Err(GenerationCellErrorV1::StaleCell);
        }
        Ok(())
    }
}

impl GenerationWorkerSessionV1 {
    /// Requires the original readback view at use, not just a copied receipt.
    /// Cell state is advisory. The existing generation model chooses the action;
    /// the original worker, validator and completion owner retain all decisions.
    pub fn execute_with_cell_sequence<D: ModelDriver, W: AnchorWitnessStore>(
        &mut self,
        worker: &mut InferenceWorker<D>,
        now_ms: u64,
        decision: GenerationExecutionDecisionV1,
        request: WorkerRequest,
        view: &CellOwnerJournalReadbackV1<W>,
        cell: &GenerationCellObservationV1,
        validator: &mut impl GenerationOutputValidatorV1,
    ) -> Result<GenerationWorkerStepReceiptV1, GenerationCellErrorV1> {
        cell.require_current(view)?;
        if decision.before.observation_digest != cell.observation_digest {
            return Err(GenerationCellErrorV1::ObservationBindingMismatch);
        }
        if request.payload_digest != cell.input_digest.to_string() {
            return Err(GenerationCellErrorV1::InputBindingMismatch);
        }
        // No retry or alternate completion path. Failure charges and terminal
        // uncertainty are returned by the unchanged original implementation.
        self.execute(worker, now_ms, decision, request, validator)
            .map_err(GenerationCellErrorV1::Worker)
    }
}

fn push_id(bytes: &mut Vec<u8>, id: &StableId) {
    bytes.extend_from_slice(&(id.as_str().len() as u64).to_be_bytes());
    bytes.extend_from_slice(id.as_str().as_bytes());
}

fn observation_digest(
    state: &CellOwnerSnapshotV1,
    receipt: &CellDecisionReceiptV1,
    input: Digest32,
) -> Digest32 {
    let mut bytes = b"hepta.generation.cell-sequence-state.v1\0".to_vec();
    for digest in [
        state.scope.digest(),
        state.definition_digest,
        state.source_frontier,
        receipt.operation_digest,
        receipt.semantic_request_digest,
        receipt.bundle_digest,
        receipt.checkpoint_before,
        receipt.checkpoint_after,
        receipt.model_output_digest,
        input,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for value in [state.writer_epoch, state.revision] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    push_id(&mut bytes, &receipt.operation_id);
    push_id(&mut bytes, &receipt.selected_candidate);
    for values in [
        &receipt.representation.drive_q24,
        &receipt.representation.prediction_q24,
    ] {
        bytes.extend_from_slice(&(values.len() as u64).to_be_bytes());
        for value in values {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
    }
    bytes.extend_from_slice(&(receipt.policy.len() as u64).to_be_bytes());
    for entry in &receipt.policy {
        push_id(&mut bytes, &entry.candidate_id);
        bytes.push(u8::from(entry.allowed));
        bytes.extend_from_slice(&entry.probability_ppm.to_be_bytes());
    }
    bytes.extend_from_slice(&receipt.confidence_ppm.to_be_bytes());
    bytes.extend_from_slice(&receipt.ood_ppm.to_be_bytes());
    bytes.push(u8::from(receipt.deadline_exceeded));
    let cost = &receipt.cost;
    for value in [
        cost.model_latency_micros,
        cost.queue_age_micros,
        cost.resident_bytes,
        cost.transient_allocation_bytes,
        cost.checkpoint_bytes,
        cost.consumed_input_bytes as u64,
        cost.truncated_input_bytes as u64,
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    Digest32::of_bytes(&bytes)
}
