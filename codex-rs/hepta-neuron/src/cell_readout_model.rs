//! Frozen diagonal reconstruction: drive = x, prediction = round(x * w / Q).
//! This local numerical backend owns no dispatch grant, adoption or replay.
//! Product hosts must retain their inference-control and Cell owner boundaries.

use std::time::Instant;

use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::neuron_feature_request_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellDefinitionV1;
use crate::CellExecutionError;
use crate::CellReadoutArtifactV1;
use crate::LocalModelRuntimeReceiptV1;
use crate::NeuronModelError;
use crate::NeuronModelOutputV1;
use crate::NeuronModelPort;
use crate::NeuronModelRequestV1;
use crate::NeuronRuntimeConfigV1;
use crate::canonical_model_output_digest_v1;
use crate::canonical_shared_encoder_space_digest_v1;
use crate::cell_inference::feature_request;
use crate::cell_readout::Q;
use crate::runtime_types::validate_model_output;

/// Host-supplied invocation facts, not independent authentication or a grant.
/// Resident memory must come from host measurement, never artifact byte length.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellReadoutHostObservationV1 {
    pub runtime_tuple: NeuronModelRuntimeTupleV1,
    pub resident_bytes: u64,
    pub transient_allocation_bytes: u64,
    pub queue_age_micros: u64,
}

/// Hosts instrument the exact local invocation between begin and finish. A
/// successful begin is paired with finish even when numerical evaluation fails.
/// Implementations supply runtime identity and resource facts; they must not
/// manufacture authorization. The port measures forward latency itself.
pub trait CellReadoutHostObserverV1 {
    fn begin(&mut self, request: &NeuronModelRequestV1) -> Result<(), NeuronModelError>;
    fn finish(
        &mut self,
        request: &NeuronModelRequestV1,
    ) -> Result<CellReadoutHostObservationV1, NeuronModelError>;
}

/// Semantic model manifest for this reconstruction mapping and exact artifact.
/// It does not authenticate a host binary or establish calibrated accuracy.
pub fn cell_readout_reconstruction_manifest_v1(
    artifact: &CellReadoutArtifactV1,
) -> Result<Digest32, CellExecutionError> {
    let mut bytes = b"hepta.cell.readout.reconstruction.x-to-x.q24.ties-away.v1".to_vec();
    bytes.extend_from_slice(artifact.digest()?.as_array());
    bytes.extend_from_slice(&artifact.feature_schema);
    bytes.extend_from_slice(&(artifact.weights_q24.len() as u64).to_be_bytes());
    Ok(Digest32::of_bytes(&bytes))
}

/// Cold-loaded immutable weights consumed by actual local CPU execution.
/// Residuals measure fixed-feature reconstruction, not forecast accuracy. The
/// host owns calibration qualification, dispatch authorization and durable
/// replay; calling execute directly does not acquire any of those authorities.
pub struct CellReadoutModelPortV1<O: CellReadoutHostObserverV1> {
    artifact: CellReadoutArtifactV1,
    runtime: NeuronRuntimeConfigV1,
    observer: O,
}

impl<O: CellReadoutHostObserverV1> CellReadoutModelPortV1<O> {
    pub fn from_bytes(
        definition: &CellDefinitionV1,
        bytes: &[u8],
        expected: Digest32,
        observer: O,
    ) -> Result<Self, NeuronModelError> {
        definition
            .semantic_digest()
            .map_err(|_| NeuronModelError::Rejected)?;
        let artifact = CellReadoutArtifactV1::from_bytes(bytes, expected)
            .map_err(|_| NeuronModelError::Rejected)?;
        let runtime = &definition.runtime;
        if runtime.head_digest != expected
            || runtime.weights_digest != expected
            || canonical_shared_encoder_space_digest_v1(runtime)
                .map_err(|_| NeuronModelError::Rejected)?
                .into_array()
                != artifact.feature_schema
            || runtime.generation.get() != artifact.generation
            || runtime.input_feature_dimension != artifact.weights_q24.len()
            || runtime.state_width != artifact.weights_q24.len()
            || runtime.model_manifest_digest
                != cell_readout_reconstruction_manifest_v1(&artifact)
                    .map_err(|_| NeuronModelError::Rejected)?
        {
            return Err(NeuronModelError::Rejected);
        }
        Ok(Self {
            artifact,
            runtime: runtime.clone(),
            observer,
        })
    }
}

impl<O: CellReadoutHostObserverV1> NeuronModelPort for CellReadoutModelPortV1<O> {
    fn execute(
        &mut self,
        request: &NeuronModelRequestV1,
    ) -> Result<NeuronModelOutputV1, NeuronModelError> {
        let runtime = &self.runtime;
        if request.config_id != runtime.config_id
            || request.model_id != runtime.model_id
            || request.generation != runtime.generation
            || request.encoder_digest != runtime.encoder_digest
            || request.head_digest != runtime.head_digest
            || request.weights_digest != runtime.weights_digest
            || request.feature_vector_q24.len() != runtime.input_feature_dimension
            || request.expected_output_width != runtime.state_width
        {
            return Err(NeuronModelError::Rejected);
        }
        neuron_feature_request_digest_v1(&feature_request(request))
            .map_err(|_| NeuronModelError::Rejected)?;
        self.observer.begin(request)?;
        let started = Instant::now();
        let evaluated = self.artifact.evaluate(&request.feature_vector_q24);
        let elapsed = started.elapsed().as_micros();
        let observed = self.observer.finish(request)?;
        let prediction_q24 = evaluated.map_err(|_| NeuronModelError::Rejected)?;
        // Artifact arithmetic permits 64Q. This legacy port permits only 8Q;
        // reject the actual result, never silently clip it.
        if prediction_q24.iter().any(|v| !(-8 * Q..=8 * Q).contains(v)) {
            return Err(NeuronModelError::Rejected);
        }
        let tuple = observed.runtime_tuple;
        let runtime_receipt = LocalModelRuntimeReceiptV1 {
            model_id: tuple.model_id,
            model_manifest_digest: tuple.model_manifest_digest,
            weights_digest: tuple.weights_digest,
            tokenizer_digest: tuple.tokenizer_digest,
            preprocessor_digest: tuple.preprocessor_digest,
            quantization_id: StableId::new(format!("quantization:{}", tuple.quantization_digest))
                .map_err(|_| NeuronModelError::Rejected)?,
            quantization_digest: tuple.quantization_digest,
            backend_id: StableId::new(format!("runtime:{}", tuple.runtime_digest))
                .map_err(|_| NeuronModelError::Rejected)?,
            runtime_digest: tuple.runtime_digest,
            device_identity_digest: tuple.device_digest,
            latency_micros: u64::try_from(elapsed).map_err(|_| NeuronModelError::Rejected)?,
            resident_bytes: observed.resident_bytes,
        };
        let drive_q24 = request.feature_vector_q24.clone();
        let output_digest =
            canonical_model_output_digest_v1(&drive_q24, &prediction_q24, &runtime_receipt)
                .map_err(|_| NeuronModelError::Rejected)?;
        let output = NeuronModelOutputV1 {
            encoder_digest: runtime.encoder_digest,
            head_digest: runtime.head_digest,
            output_digest,
            drive_q24,
            prediction_q24,
            queue_age_micros: observed.queue_age_micros,
            transient_allocation_bytes: observed.transient_allocation_bytes,
            runtime_receipt,
        };
        validate_model_output(runtime, &output).map_err(|_| NeuronModelError::Rejected)?;
        Ok(output)
    }
}

#[cfg(test)]
#[path = "cell_readout_model_tests.rs"]
mod tests;
