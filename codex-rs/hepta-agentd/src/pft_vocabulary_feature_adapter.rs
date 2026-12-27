//! Compose the real PFT shard loader with the fixed hidden-state producer.
//! Independent file/registry admission remains the existing owner's duty. This
//! helper does not create an actor, registry, capability or backbone witness.

use std::fs::File;
use std::io::Read;

use codex_hepta_learning_artifacts::PftBoundaryBindingV1;
use codex_hepta_learning_artifacts::PftParameterShardRetentionReceiptV1;
use codex_hepta_neuron::PFT_BASIS_BYTES_V1;
use codex_hepta_neuron::PFT_FEATURE_DOCUMENT_BYTES_MAX_V1;
use codex_hepta_neuron::PftProducedVocabularyFeaturesV1;
use codex_hepta_neuron::PftVocabularyCorrectionErrorV1;
use codex_hepta_neuron::PftVocabularyCorrectionPinV1;
use codex_hepta_neuron::PftVocabularyCorrectionV1;
use codex_hepta_neuron::PftVocabularyFeatureErrorV1;
use codex_hepta_neuron::PftVocabularyFeatureProducerV1;
use codex_hepta_neuron::PftVocabularyLogitsV1;

use crate::pft_vocabulary_shard_adapter::PftVocabularyShardAdapterErrorV1;
use crate::pft_vocabulary_shard_adapter::load_pft_vocabulary_from_authorized_files_v1;

#[derive(Debug, thiserror::Error)]
pub enum PftVocabularyFeatureAdapterErrorV1 {
    #[error("PFT feature document checkpoint does not match the admitted correction")]
    Binding,
    #[error("PFT feature file I/O: {0}")]
    Io(#[from] std::io::Error),
    #[error("PFT feature file bound rejected")]
    FileBound,
    #[error("PFT feature producer: {0}")]
    Feature(#[from] PftVocabularyFeatureErrorV1),
    #[error("PFT authorized shard loader: {0}")]
    Shard(#[from] PftVocabularyShardAdapterErrorV1),
    #[error("PFT vocabulary forward: {0}")]
    Numerical(#[from] PftVocabularyCorrectionErrorV1),
}

/// Already authorized regular-file handles, opened at offset zero by the owner.
pub struct PftVocabularyFeatureFilesV1 {
    pub feature_contract: File,
    pub basis: File,
}

pub struct PftVocabularyWithFeaturesV1 {
    correction: PftVocabularyCorrectionV1,
    producer: PftVocabularyFeatureProducerV1,
}

/// The features here are exactly those used for the returned logits.
pub struct PftVocabularyFeaturePredictionV1 {
    pub features: PftProducedVocabularyFeaturesV1,
    pub prediction: PftVocabularyLogitsV1,
}

fn read_bounded(file: File, cap: usize) -> Result<Vec<u8>, PftVocabularyFeatureAdapterErrorV1> {
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.len() > cap as u64 {
        return Err(PftVocabularyFeatureAdapterErrorV1::FileBound);
    }
    let mut bytes = Vec::new();
    file.take(cap as u64 + 1).read_to_end(&mut bytes)?;
    if bytes.len() > cap || bytes.len() as u64 != metadata.len() {
        return Err(PftVocabularyFeatureAdapterErrorV1::FileBound);
    }
    Ok(bytes)
}

/// Actual admitted bytes -> F64 correction + original-basis feature producer.
pub fn load_pft_vocabulary_with_features_v1(
    expected: &PftBoundaryBindingV1,
    pin: &PftVocabularyCorrectionPinV1,
    manifest: &[u8],
    receipt: &PftParameterShardRetentionReceiptV1,
    sources: Vec<File>,
    feature_files: PftVocabularyFeatureFilesV1,
) -> Result<PftVocabularyWithFeaturesV1, PftVocabularyFeatureAdapterErrorV1> {
    let document = read_bounded(
        feature_files.feature_contract,
        PFT_FEATURE_DOCUMENT_BYTES_MAX_V1,
    )?;
    let basis = read_bounded(feature_files.basis, PFT_BASIS_BYTES_V1)?;
    let producer =
        PftVocabularyFeatureProducerV1::load(&document, pin.feature_contract_digest, &basis)?;
    if producer.base_checkpoint_digest() != pin.base_checkpoint_digest {
        return Err(PftVocabularyFeatureAdapterErrorV1::Binding);
    }
    let correction =
        load_pft_vocabulary_from_authorized_files_v1(expected, pin, manifest, receipt, sources)?;
    Ok(PftVocabularyWithFeaturesV1 {
        correction,
        producer,
    })
}

impl PftVocabularyWithFeaturesV1 {
    /// Supplied F32 hidden -> typed computed phi -> base + B phi. The supplied
    /// hidden state and base logits still need the real owner's provenance.
    pub fn forward_hidden(
        &self,
        base_logits: &[f64],
        hidden: &[f32],
    ) -> Result<PftVocabularyFeaturePredictionV1, PftVocabularyFeatureAdapterErrorV1> {
        let features = self.producer.produce(hidden)?;
        let prediction = self.correction.forward_produced(base_logits, &features)?;
        Ok(PftVocabularyFeaturePredictionV1 {
            features,
            prediction,
        })
    }
}
