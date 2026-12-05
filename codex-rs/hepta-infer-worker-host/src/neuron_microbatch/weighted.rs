//! Explicit weighted drive/prediction selection behind the existing worker.
//!
//! This adapter supplies arithmetic, not authorization or artifact custody.
//! A worker accepts it only through run_authorized; the unsigned reference
//! seam keeps its fixed fixture type.

use std::collections::BTreeMap;

use codex_hepta_neuron::ReferenceBackendBatchV1;
use codex_hepta_neuron::WeightedModelBindingV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::MAX_BATCH;
use super::NeuronBatchHeadResultV1;
use super::NeuronBatchHeadV1;
use super::NeuronFrozenFeatureV1;
use super::NeuronMicrobatchBackendV1;
use super::NeuronMicrobatchErrorV1;
use super::add_name;

const MAX_BOUND_HEADS: usize = 4096;

/// Both output roles must be selected explicitly by the model owner.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct WeightedNeuronHeadModelsV1 {
    pub drive_model: StableId,
    pub prediction_model: StableId,
}

/// Immutable pair produced from actual registered model contents.
///
/// Its digest is a new, role-ordered binding used in the current signed plan.
/// It does not assert that either old opaque head label was a content hash.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct WeightedNeuronHeadBindingV1 {
    digest: Digest32,
    drive: WeightedModelBindingV1,
    prediction: WeightedModelBindingV1,
}

impl WeightedNeuronHeadBindingV1 {
    pub fn digest(&self) -> Digest32 {
        self.digest
    }

    pub fn expected_width(&self) -> usize {
        self.drive.output_width()
    }

    pub fn drive_model(&self) -> &WeightedModelBindingV1 {
        &self.drive
    }

    pub fn prediction_model(&self) -> &WeightedModelBindingV1 {
        &self.prediction
    }
}

/// Frozen model catalog for the signed worker's existing batch interface.
///
/// No method replaces a binding or changes model contents after construction.
/// Scope, NDU, FinalUse, Intent/Complete and replay remain owned by the worker.
pub struct WeightedNeuronBatchBackendV1 {
    backend: ReferenceBackendBatchV1,
    heads: Box<[WeightedNeuronHeadBindingV1]>,
    by_digest: BTreeMap<Digest32, usize>,
}

impl WeightedNeuronBatchBackendV1 {
    pub fn new(
        backend: ReferenceBackendBatchV1,
        selections: Vec<WeightedNeuronHeadModelsV1>,
    ) -> Result<Self, NeuronMicrobatchErrorV1> {
        if selections.is_empty() || selections.len() > MAX_BOUND_HEADS {
            return Err(NeuronMicrobatchErrorV1::InvalidPlan);
        }
        let mut heads = Vec::with_capacity(selections.len());
        let mut by_digest = BTreeMap::new();
        for selection in selections {
            let drive = backend
                .bind_weighted_model(&selection.drive_model)
                .map_err(|_| NeuronMicrobatchErrorV1::BackendRejected)?;
            let prediction = backend
                .bind_weighted_model(&selection.prediction_model)
                .map_err(|_| NeuronMicrobatchErrorV1::BackendRejected)?;
            if (
                drive.generation(),
                drive.encoder_digest(),
                drive.feature_width(),
                drive.output_width(),
            ) != (
                prediction.generation(),
                prediction.encoder_digest(),
                prediction.feature_width(),
                prediction.output_width(),
            ) {
                return Err(NeuronMicrobatchErrorV1::BackendRejected);
            }
            let mut bytes = Vec::new();
            add_name(&mut bytes, "hepta.infer-worker.weighted-pair.v1");
            for (role, binding) in [("drive", &drive), ("prediction", &prediction)] {
                add_name(&mut bytes, role);
                let content = binding.content_digest();
                bytes.extend_from_slice(&(content.as_array().len() as u64).to_be_bytes());
                bytes.extend_from_slice(content.as_array());
            }
            let digest = Digest32::of_bytes(&bytes);
            if by_digest.insert(digest, heads.len()).is_some() {
                return Err(NeuronMicrobatchErrorV1::InvalidPlan);
            }
            heads.push(WeightedNeuronHeadBindingV1 {
                digest,
                drive,
                prediction,
            });
        }
        Ok(Self {
            backend,
            heads: heads.into_boxed_slice(),
            by_digest,
        })
    }

    /// Read-only bindings in the same order as the explicit selections.
    pub fn heads(&self) -> &[WeightedNeuronHeadBindingV1] {
        &self.heads
    }
}

impl NeuronMicrobatchBackendV1 for WeightedNeuronBatchBackendV1 {
    fn execute_batch(
        &mut self,
        snapshot: &NeuronFrozenFeatureV1,
        heads: &[NeuronBatchHeadV1],
    ) -> Result<Vec<NeuronBatchHeadResultV1>, NeuronMicrobatchErrorV1> {
        if heads.is_empty() || heads.len() > MAX_BATCH {
            return Err(NeuronMicrobatchErrorV1::InvalidPlan);
        }
        let mut selections = Vec::with_capacity(heads.len() * 2);
        let mut pairs = Vec::with_capacity(heads.len());
        for head in heads {
            let index = self
                .by_digest
                .get(&head.head_digest)
                .ok_or(NeuronMicrobatchErrorV1::BackendRejected)?;
            let pair = &self.heads[*index];
            if head.expected_width != pair.expected_width() {
                return Err(NeuronMicrobatchErrorV1::BackendRejected);
            }
            selections.extend([pair.drive.clone(), pair.prediction.clone()]);
            pairs.push(pair);
        }
        let observed = self
            .backend
            .execute_bound_q24(
                snapshot.identity().encoder_digest,
                snapshot.identity().generation,
                snapshot.features_q24(),
                &selections,
            )
            .map_err(|_| NeuronMicrobatchErrorV1::BackendRejected)?;
        if observed.len() != selections.len() {
            return Err(NeuronMicrobatchErrorV1::BackendOutputMismatch);
        }
        let mut observed = observed.into_iter();
        let mut results = Vec::with_capacity(heads.len());
        for (head, pair) in heads.iter().zip(pairs) {
            let drive = observed
                .next()
                .ok_or(NeuronMicrobatchErrorV1::BackendOutputMismatch)?;
            let prediction = observed
                .next()
                .ok_or(NeuronMicrobatchErrorV1::BackendOutputMismatch)?;
            if drive.binding != pair.drive || prediction.binding != pair.prediction {
                return Err(NeuronMicrobatchErrorV1::BackendOutputMismatch);
            }
            // Measured kernel durations, not queue time or an inferred GPU metric.
            let elapsed_micros = drive
                .elapsed_micros
                .checked_add(prediction.elapsed_micros)
                .ok_or(NeuronMicrobatchErrorV1::BackendOutputMismatch)?;
            results.push(NeuronBatchHeadResultV1 {
                request_id: head.request_id.clone(),
                head_digest: pair.digest,
                drive_q24: drive.output_q24,
                prediction_q24: prediction.output_q24,
                elapsed_micros,
            });
        }
        Ok(results)
    }
}

#[cfg(test)]
#[path = "weighted_tests.rs"]
mod tests;
