//! Content-bound access to the retained weighted Q24 kernel.
//!
//! This numerical boundary has no scope conversion or execution authority.
//! In particular, its content digest does not reinterpret an old head label.

use std::time::Instant;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::super::DataPlaneError;
use super::super::MAX_BATCH_ITEMS;
use super::super::NEURON_WIRE_MAX_FEATURES_V1;
use super::super::append_stable_id;
use super::super::models::ModelDescriptor;
use super::super::validate_features;
use super::ReferenceBackendBatchV1;

/// Immutable identity produced from the actual registered model contents.
///
/// Only the backend constructs this value. The digest binds the model ID,
/// generation, encoder, original opaque label, dimensions, weights and biases.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct WeightedModelBindingV1 {
    model_id: StableId,
    generation: Generation,
    encoder_digest: Digest32,
    content_digest: Digest32,
    feature_width: usize,
    output_width: usize,
}

impl WeightedModelBindingV1 {
    pub fn model_id(&self) -> &StableId {
        &self.model_id
    }

    pub fn generation(&self) -> Generation {
        self.generation
    }

    pub fn encoder_digest(&self) -> Digest32 {
        self.encoder_digest
    }

    pub fn content_digest(&self) -> Digest32 {
        self.content_digest
    }

    pub fn feature_width(&self) -> usize {
        self.feature_width
    }

    pub fn output_width(&self) -> usize {
        self.output_width
    }
}

/// Observed arithmetic only; not a legacy snapshot or authority receipt.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct WeightedModelOutputV1 {
    pub binding: WeightedModelBindingV1,
    pub output_q24: Vec<i64>,
    pub elapsed_micros: u64,
}

impl ReferenceBackendBatchV1 {
    pub fn bind_weighted_model(
        &self,
        model_id: &StableId,
    ) -> Result<WeightedModelBindingV1, DataPlaneError> {
        self.retired_ids.validate_against(&self.models)?;
        self.checked_weighted_model(model_id)
            .map(|(binding, _)| binding)
    }

    /// Compute one bounded batch over the same borrowed feature vector.
    ///
    /// Every selection is checked before any kernel runs. Each binding is
    /// recomputed against this backend, so a binding from another model index
    /// cannot substitute changed weights under an unchanged opaque head label.
    pub fn execute_bound_q24(
        &self,
        encoder_digest: Digest32,
        generation: Generation,
        features_q24: &[i64],
        bindings: &[WeightedModelBindingV1],
    ) -> Result<Vec<WeightedModelOutputV1>, DataPlaneError> {
        if bindings.is_empty() || bindings.len() > MAX_BATCH_ITEMS {
            return Err(DataPlaneError::InvalidBatchSize);
        }
        validate_features(features_q24)?;
        if features_q24.len() > NEURON_WIRE_MAX_FEATURES_V1 {
            return Err(DataPlaneError::WireDimensionMismatch);
        }
        self.retired_ids.validate_against(&self.models)?;
        let mut models = Vec::with_capacity(bindings.len());
        for binding in bindings {
            let (actual, model) = self.checked_weighted_model(binding.model_id())?;
            if actual != *binding {
                return Err(DataPlaneError::InvalidHead);
            }
            if generation != actual.generation || encoder_digest != actual.encoder_digest {
                return Err(DataPlaneError::ModelGenerationMismatch);
            }
            if features_q24.len() != actual.feature_width {
                return Err(DataPlaneError::FeatureWidthMismatch);
            }
            models.push(model);
        }
        let mut outputs = Vec::with_capacity(bindings.len());
        for (binding, model) in bindings.iter().zip(models) {
            let began = Instant::now();
            let output_q24 = model.head.execute(features_q24)?;
            let elapsed_micros = u64::try_from(began.elapsed().as_micros())
                .map_err(|_| DataPlaneError::Arithmetic)?;
            outputs.push(WeightedModelOutputV1 {
                binding: binding.clone(),
                output_q24,
                elapsed_micros,
            });
        }
        Ok(outputs)
    }

    fn checked_weighted_model(
        &self,
        model_id: &StableId,
    ) -> Result<(WeightedModelBindingV1, &ModelDescriptor), DataPlaneError> {
        if self.retired_ids.is_retired(model_id) {
            return Err(DataPlaneError::ModelRetired);
        }
        let model = self
            .models
            .get(model_id)
            .ok_or(DataPlaneError::ModelNotFound)?;
        model.head.validate_neuron_wire_compatibility()?;
        let domain = b"hepta.neuron.weighted-model-content.v1";
        let mut bytes = Vec::new();
        bytes.extend_from_slice(&(domain.len() as u64).to_be_bytes());
        bytes.extend_from_slice(domain);
        append_stable_id(&mut bytes, model_id);
        bytes.extend_from_slice(&model.generation.get().to_be_bytes());
        bytes.extend_from_slice(model.encoder_digest.as_array());
        // This old label is included as opaque metadata, not trusted as a hash.
        bytes.extend_from_slice(model.head.head_digest.as_array());
        bytes.extend_from_slice(&(model.head.feature_width as u64).to_be_bytes());
        bytes.extend_from_slice(&(model.head.output_width as u64).to_be_bytes());
        bytes.extend_from_slice(&(model.head.weights_q24.len() as u64).to_be_bytes());
        for row in &model.head.weights_q24 {
            bytes.extend_from_slice(&(row.len() as u64).to_be_bytes());
            for value in row {
                bytes.extend_from_slice(&value.to_be_bytes());
            }
        }
        bytes.extend_from_slice(&(model.head.bias_q24.len() as u64).to_be_bytes());
        for value in &model.head.bias_q24 {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        Ok((
            WeightedModelBindingV1 {
                model_id: model_id.clone(),
                generation: model.generation,
                encoder_digest: model.encoder_digest,
                content_digest: Digest32::of_bytes(&bytes),
                feature_width: model.head.feature_width,
                output_width: model.head.output_width,
            },
            model,
        ))
    }
}

#[cfg(test)]
#[path = "bound_tests.rs"]
mod tests;
