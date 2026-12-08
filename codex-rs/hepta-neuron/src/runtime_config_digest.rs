//! Complete V1 owner configuration identity for durable operation records.

use super::*;

impl NeuronRuntimeConfigV1 {
    pub fn semantic_digest(&self) -> Result<Digest32, NeuronRuntimeError> {
        let mut bytes = b"hepta.neuron.runtime-config.v1".to_vec();
        push_id(&mut bytes, &self.config_id)?;
        bytes.extend_from_slice(&self.generation.get().to_be_bytes());
        push_id(&mut bytes, &self.model_id)?;
        for digest in [
            self.model_manifest_digest,
            self.encoder_digest,
            self.head_digest,
            self.weights_digest,
            self.tokenizer_digest,
            self.preprocessor_digest,
            self.quantization_digest,
            self.runtime_digest,
            self.device_digest,
            self.normalization_digest,
            self.native_config_digest,
            self.calibration.calibration_artifact_digest,
            self.calibration.ood_artifact_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        for value in [
            u64::try_from(self.input_feature_dimension)
                .map_err(|_| NeuronRuntimeError::Arithmetic)?,
            u64::try_from(self.state_width).map_err(|_| NeuronRuntimeError::Arithmetic)?,
            u64::try_from(self.modulator_dimension).map_err(|_| NeuronRuntimeError::Arithmetic)?,
            self.calibration.generation.get(),
            self.calibration.valid_from_sequence,
            self.calibration.expires_after_sequence,
            u64::try_from(self.calibration.zero_confidence_error_q24)
                .map_err(|_| NeuronRuntimeError::Arithmetic)?,
            u64::try_from(self.calibration.maximum_in_domain_error_q24)
                .map_err(|_| NeuronRuntimeError::Arithmetic)?,
            u64::from(self.calibration.minimum_confidence_ppm),
            u64::from(self.calibration.maximum_ood_ppm),
            u64::from(self.calibration.minimum_active_ppm),
            u64::from(self.calibration.maximum_active_ppm),
            u64::from(self.calibration.maximum_projection_count),
            u64::from(self.calibration.measured_ece_ppm),
            u64::from(self.calibration.maximum_ece_ppm),
            u64::from(self.calibration.measured_false_acceptance_ppm),
            u64::from(self.calibration.maximum_false_acceptance_ppm),
            self.resource_envelope.p95_latency_micros,
            self.resource_envelope.p99_latency_micros,
            self.resource_envelope.transient_allocation_bytes,
            self.resource_envelope.checkpoint_bytes,
            u64::from(self.resource_envelope.write_amplification_ppm),
        ] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        Ok(Digest32::of_bytes(&bytes))
    }
}
