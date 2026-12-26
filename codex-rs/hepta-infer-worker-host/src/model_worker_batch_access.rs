//! Read-only batch admission views and the historical immutable-slice digest.

use super::*;

impl<D: ModelDriver> InferenceWorker<D> {
    pub fn worker_generation(&self) -> u64 {
        self.generation
    }

    pub fn authority_epoch(&self) -> u64 {
        self.grant.authority_epoch
    }

    pub fn model_matches_digest(&self, model_id: &str, digest: Digest32) -> bool {
        !self.poisoned
            && self.models.get(model_id).is_some_and(|model| {
                Digest32::from_str(&model.manifest.model_digest).ok() == Some(digest)
            })
    }
}

pub(crate) fn canonical_neuron_feature_payload_digest_with_slice(
    request: &NeuronFeatureRequest,
    features: &[i64],
) -> String {
    use sha2::Digest as _;
    use sha2::Sha256;

    // Preserve the exact v1 byte stream without materializing another feature
    // vector-sized allocation on every admission / final-use revalidation.
    let mut hasher = Sha256::new();
    hasher.update(b"hepta.infer-worker.neuron-feature-request.v1");
    hasher.update(request.authorization.model_digest.as_bytes());
    hasher.update(request.encoder_digest.as_bytes());
    hasher.update(request.head_digest.as_bytes());
    hasher.update(request.weights_digest.as_bytes());
    hasher.update(request.input_digest.as_bytes());
    hasher.update((features.len() as u64).to_be_bytes());
    for value in features {
        hasher.update(value.to_be_bytes());
    }
    hasher.update((request.expected_output_width as u64).to_be_bytes());
    let mut digest = [0_u8; 32];
    digest.copy_from_slice(&hasher.finalize());
    Digest32::from_array(digest).to_string()
}
