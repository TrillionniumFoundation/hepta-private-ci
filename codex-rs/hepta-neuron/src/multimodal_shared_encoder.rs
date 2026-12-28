//! Preserve a validated multimodal stem when entering the shared Encoder.
//!
//! This is a typed composition of the existing stem and owner. It does not
//! select actions, evaluate a joint law, render media, or authorize dispatch.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::MultimodalStemOutputV1;
use crate::SharedEncoderDriver;
use crate::SharedEncoderError;
use crate::SharedEncoderOwnerV1;
use crate::SharedEncoderRequestV1;
use crate::SharedFeatureBatchV1;
use crate::canonical_shared_encoder_input_digest_v1;

/// A stem and the shared feature batch returned for exactly that stem.
///
/// Private fields prevent assembling an unrelated stem/batch pair through
/// this API. The binding is provenance, not model correctness or authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MultimodalSharedFeatureBatchV1 {
    stem: MultimodalStemOutputV1,
    features: SharedFeatureBatchV1,
    binding_digest: Digest32,
}

impl MultimodalSharedFeatureBatchV1 {
    #[must_use]
    pub fn stem(&self) -> &MultimodalStemOutputV1 {
        &self.stem
    }

    /// Use this unchanged batch with the existing CellHeadV1::evaluate API.
    #[must_use]
    pub fn features(&self) -> &SharedFeatureBatchV1 {
        &self.features
    }

    #[must_use]
    pub fn binding_digest(&self) -> Digest32 {
        self.binding_digest
    }
}

/// Encode the stem's ordered projections and appended mask without reordering.
///
/// Caller and driver must already agree on this stem's manifest, ordered
/// projections, Q24 scale, and appended-mask layout. The owner has no expected
/// stem-manifest field: generation and provenance checks alone do not prove
/// semantic compatibility with the concrete Encoder.
///
/// All original request/cell/output checks remain in encode_for_cells. Once
/// preflight succeeds that owner invokes its supplied driver once. A driver
/// or output-validation error is returned unchanged; it does not imply that
/// no driver work happened. This function neither retries nor persists work.
/// Physical execution semantics remain the concrete driver's responsibility.
pub fn encode_multimodal_for_cells_v1<D: SharedEncoderDriver>(
    owner: &mut SharedEncoderOwnerV1<D>,
    request_id: StableId,
    stem: &MultimodalStemOutputV1,
    cell_ids: &[StableId],
) -> Result<MultimodalSharedFeatureBatchV1, SharedEncoderError> {
    if stem.generation() != owner.generation() {
        return Err(SharedEncoderError::GenerationMismatch);
    }
    let request = SharedEncoderRequestV1 {
        request_id,
        generation: stem.generation(),
        encoder_digest: owner.encoder_digest(),
        input_digest: canonical_shared_encoder_input_digest_v1(stem.feature_vector_q24()),
        input_features_q24: stem.feature_vector_q24().to_vec(),
    };
    let features = owner.encode_for_cells(&request, cell_ids)?;
    let binding_digest = {
        let batch = &features;
        let mut bytes = b"hepta.neuron.multimodal-shared-encoder.binding.v1\0".to_vec();
        bytes.extend_from_slice(stem.stem_digest().as_array());
        push_id(&mut bytes, batch.request_id());
        bytes.extend_from_slice(batch.encoder_digest().as_array());
        bytes.extend_from_slice(&batch.generation().get().to_be_bytes());
        bytes.extend_from_slice(batch.input_digest().as_array());
        bytes.extend_from_slice(batch.feature_digest().as_array());
        bytes.extend_from_slice(&(batch.cell_ids().len() as u64).to_be_bytes());
        for cell_id in batch.cell_ids() {
            push_id(&mut bytes, cell_id);
        }
        Digest32::of_bytes(&bytes)
    };
    Ok(MultimodalSharedFeatureBatchV1 {
        stem: stem.clone(),
        features,
        binding_digest,
    })
}

fn push_id(bytes: &mut Vec<u8>, id: &StableId) {
    let value = id.as_str().as_bytes();
    bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
    bytes.extend_from_slice(value);
}

#[cfg(test)]
#[path = "multimodal_shared_encoder_tests.rs"]
mod tests;
