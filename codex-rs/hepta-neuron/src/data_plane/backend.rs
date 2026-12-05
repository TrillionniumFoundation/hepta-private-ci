//! Deterministic, non-authorizing execution of bounded shared-feature batches.

mod bound;

pub use bound::WeightedModelBindingV1;
pub use bound::WeightedModelOutputV1;

use std::collections::BTreeSet;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::CompatibleModelIndexV1;
use super::DataPlaneError;
use super::FeatureSnapshotV1;
use super::HeadExecutionRequestV1;
use super::MAX_BATCH_ITEMS;
use super::NEURON_WIRE_MAX_FEATURES_V1;
use super::OutputDigestIdentityV2;
use super::RetiredIdRegistryV1;
use super::digest_output;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HeadExecutionOutputV1 {
    pub request_id: StableId,
    pub model_id: StableId,
    pub generation: Generation,
    pub input_digest: Digest32,
    pub output_q24: Vec<i64>,
    pub output_digest: Digest32,
    pub authority: AuthorityPosture,
}

/// A real, deterministic backend batch. It computes every requested head and
/// reuses one immutable feature allocation per request snapshot.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ReferenceBackendBatchV1 {
    models: CompatibleModelIndexV1,
    retired_ids: RetiredIdRegistryV1,
}

impl ReferenceBackendBatchV1 {
    #[must_use]
    pub fn new(models: CompatibleModelIndexV1, retired_ids: RetiredIdRegistryV1) -> Self {
        Self {
            models,
            retired_ids,
        }
    }

    /// Constructs a backend only when every retired-ID rollover is bound to a
    /// loaded replacement at the recorded generation.  [`Self::new`] remains
    /// available for callers that assemble state incrementally; execution
    /// still repeats this validation before touching a head.
    pub fn try_new(
        models: CompatibleModelIndexV1,
        retired_ids: RetiredIdRegistryV1,
    ) -> Result<Self, DataPlaneError> {
        retired_ids.validate_against(&models)?;
        Ok(Self {
            models,
            retired_ids,
        })
    }

    pub fn execute(
        &self,
        requests: &[HeadExecutionRequestV1],
    ) -> Result<Vec<HeadExecutionOutputV1>, DataPlaneError> {
        if requests.is_empty() || requests.len() > MAX_BATCH_ITEMS {
            return Err(DataPlaneError::InvalidBatchSize);
        }
        self.retired_ids.validate_against(&self.models)?;
        let mut seen = BTreeSet::new();
        let mut outputs = Vec::with_capacity(requests.len());
        for request in requests {
            if !seen.insert(request.request_id.clone()) {
                return Err(DataPlaneError::DuplicateRequest);
            }
            if self.retired_ids.is_retired(&request.model_id) {
                return Err(DataPlaneError::ModelRetired);
            }
            let Some(model) = self.models.get(&request.model_id) else {
                return Err(DataPlaneError::ModelNotFound);
            };
            if request.generation != model.generation
                || request.snapshot.encoder_generation != request.generation
                || request.snapshot.encoder_digest != model.encoder_digest
            {
                return Err(DataPlaneError::ModelGenerationMismatch);
            }
            model.head.validate_neuron_wire_compatibility()?;
            if request.snapshot.features_q24.len() > NEURON_WIRE_MAX_FEATURES_V1 {
                return Err(DataPlaneError::WireDimensionMismatch);
            }
            let output_q24 = model.head.execute(request.snapshot.features_q24())?;
            let output_digest = digest_output(
                OutputDigestIdentityV2 {
                    request_id: &request.request_id,
                    model_id: &request.model_id,
                    generation: request.generation,
                    head_digest: model.head.head_digest,
                    encoder_digest: request.snapshot.encoder_digest,
                    input_digest: request.snapshot.input_digest,
                    identity_digest: request.snapshot.identity.semantic_digest(),
                },
                &output_q24,
            );
            outputs.push(HeadExecutionOutputV1 {
                request_id: request.request_id.clone(),
                model_id: request.model_id.clone(),
                generation: request.generation,
                input_digest: request.snapshot.input_digest,
                output_q24,
                output_digest,
                authority: AuthorityPosture::DENY_ALL,
            });
        }
        Ok(outputs)
    }

    #[must_use]
    pub fn model_index(&self) -> &CompatibleModelIndexV1 {
        &self.models
    }

    /// Returns routable compatible models after applying the retired-ID fence.
    #[must_use]
    pub fn compatible_models(
        &self,
        snapshot: &FeatureSnapshotV1,
        output_width: usize,
    ) -> Vec<StableId> {
        self.models
            .compatible_models(snapshot, output_width)
            .into_iter()
            .filter(|model_id| !self.retired_ids.is_retired(model_id))
            .collect()
    }
}
