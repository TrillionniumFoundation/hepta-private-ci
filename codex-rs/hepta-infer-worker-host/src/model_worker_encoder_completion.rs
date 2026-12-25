//! Same-input shared-Encoder binding for the existing generation session.
//! This adapter does not dispatch an Encoder, authenticate a backend, or create
//! another owner. The admitted ModelDriver must consume the shared input's
//! canonical Q24 identity; other payload profiles are rejected without fallback.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_ndu::GenerationCompletionEvidenceV1;
use codex_hepta_ndu::GenerationExecutionDecisionV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::GenerationOutputValidatorV1;
use super::GenerationWorkerErrorV1;
use super::GenerationWorkerSessionV1;
use super::GenerationWorkerStepReceiptV1;
use super::InferenceWorker;
use super::ModelDriver;
use super::WorkerRequest;

/// Fixed visible Encoder identity, derived only from its immutable batch.
/// The selected finite-state index is still supplied by the admitted policy;
/// this binding does not prove that policy's complete or counterfactual law.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct GenerationEncoderBindingV1 {
    encoder_request_id: StableId,
    cell_id: StableId,
    encoder_digest: Digest32,
    encoder_generation: Generation,
    input_digest: Digest32,
    feature_digest: Digest32,
    observation_digest: Digest32,
}

impl GenerationEncoderBindingV1 {
    /// Use observation_digest() as the session's initial observation, or as
    /// the task validator's next observation after a real refinement.
    pub fn from_shared_encoder(
        batch: &SharedFeatureBatchV1,
        cell_id: &StableId,
    ) -> Result<Self, GenerationEncoderErrorV1> {
        if batch.features_for_cell(cell_id).is_none() {
            return Err(GenerationEncoderErrorV1::CellNotBound);
        }
        let mut bytes = b"hepta.generation.shared-input-encoder.v1\0".to_vec();
        for id in [batch.request_id(), cell_id] {
            bytes.extend_from_slice(&(id.as_str().len() as u64).to_be_bytes());
            bytes.extend_from_slice(id.as_str().as_bytes());
        }
        bytes.extend_from_slice(&batch.generation().get().to_be_bytes());
        for digest in [
            batch.encoder_digest(),
            batch.input_digest(),
            batch.feature_digest(),
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        Ok(Self {
            encoder_request_id: batch.request_id().clone(),
            cell_id: cell_id.clone(),
            encoder_digest: batch.encoder_digest(),
            encoder_generation: batch.generation(),
            input_digest: batch.input_digest(),
            feature_digest: batch.feature_digest(),
            observation_digest: Digest32::of_bytes(&bytes),
        })
    }

    pub fn encoder_request_id(&self) -> &StableId {
        &self.encoder_request_id
    }

    pub fn cell_id(&self) -> &StableId {
        &self.cell_id
    }

    pub fn encoder_digest(&self) -> Digest32 {
        self.encoder_digest
    }

    pub fn encoder_generation(&self) -> Generation {
        self.encoder_generation
    }

    pub fn input_digest(&self) -> Digest32 {
        self.input_digest
    }

    pub fn feature_digest(&self) -> Digest32 {
        self.feature_digest
    }

    pub fn observation_digest(&self) -> Digest32 {
        self.observation_digest
    }
}

/// Created only after this session's actual execute/validator path succeeds.
/// Read-only access may be repeated; it performs no dispatch or completion.
/// This receipt is evidence of one observed step, not an effect capability.
#[derive(Debug)]
pub struct GenerationEncoderStepReceiptV1 {
    encoder: GenerationEncoderBindingV1,
    step: GenerationWorkerStepReceiptV1,
    completion: Option<GenerationCompletionEvidenceV1>,
}

impl GenerationEncoderStepReceiptV1 {
    pub fn encoder(&self) -> &GenerationEncoderBindingV1 {
        &self.encoder
    }

    pub fn step(&self) -> &GenerationWorkerStepReceiptV1 {
        &self.step
    }

    /// None for a refinement. Some is the original owner's sealed emission,
    /// following the original task validator, not driver success alone.
    pub fn completion(&self) -> Option<&GenerationCompletionEvidenceV1> {
        self.completion.as_ref()
    }
}

#[derive(Debug)]
pub enum GenerationEncoderErrorV1 {
    CellNotBound,
    ObservationBindingMismatch,
    InputBindingMismatch,
    Worker(GenerationWorkerErrorV1),
}

impl fmt::Display for GenerationEncoderErrorV1 {
    fn fmt(&self, output: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(output, "{self:?}")
    }
}

impl StdError for GenerationEncoderErrorV1 {}

impl From<GenerationWorkerErrorV1> for GenerationEncoderErrorV1 {
    fn from(error: GenerationWorkerErrorV1) -> Self {
        Self::Worker(error)
    }
}

impl GenerationWorkerSessionV1 {
    /// A narrow profile for a decoder consuming the same canonical Q24 input
    /// that produced this Encoder batch. Existing grants, request single-use,
    /// modeled charges, validator failures and terminality checks are unchanged.
    /// Encoder work predates this call. Its cost is not certified here; the
    /// host must retain its original budget and measurement records separately.
    pub fn execute_with_shared_encoder<D: ModelDriver, V: GenerationOutputValidatorV1>(
        &mut self,
        worker: &mut InferenceWorker<D>,
        now_ms: u64,
        decision: GenerationExecutionDecisionV1,
        request: WorkerRequest,
        encoder: GenerationEncoderBindingV1,
        validator: &mut V,
    ) -> Result<GenerationEncoderStepReceiptV1, GenerationEncoderErrorV1> {
        if decision.before.observation_digest != encoder.observation_digest() {
            return Err(GenerationEncoderErrorV1::ObservationBindingMismatch);
        }
        if request.payload_digest != encoder.input_digest().to_string() {
            return Err(GenerationEncoderErrorV1::InputBindingMismatch);
        }
        let step = self.execute(worker, now_ms, decision, request, validator)?;
        Ok(GenerationEncoderStepReceiptV1 {
            encoder,
            step,
            completion: self.completion(),
        })
    }
}
