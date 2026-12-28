//! Compute the base head and correction features from one immutable hidden row.
//!
//! No caller-supplied base logits are accepted. This does not attest that a
//! Transformer produced `hidden`, acquire CURRENT, or install a product actor.

use crate::pft_vocabulary_feature_adapter::PftVocabularyFeatureAdapterErrorV1;
use crate::pft_vocabulary_feature_adapter::PftVocabularyFeatureFilesV1;
use crate::pft_vocabulary_feature_adapter::PftVocabularyFeaturePredictionV1;
use crate::pft_vocabulary_feature_adapter::PftVocabularyWithFeaturesV1;
use crate::pft_vocabulary_feature_adapter::load_pft_vocabulary_with_features_v1;
use codex_hepta_learning_artifacts::PftBoundaryBindingV1;
use codex_hepta_learning_artifacts::PftParameterShardRetentionReceiptV1;
use codex_hepta_neuron::PFT_HEAD_BYTES_V1;
use codex_hepta_neuron::PftProducedVocabularyBaseV1;
use codex_hepta_neuron::PftVocabularyCorrectionPinV1;
use codex_hepta_neuron::PftVocabularyHeadErrorV1;
use codex_hepta_neuron::PftVocabularyHeadPinV1;
use codex_hepta_neuron::PftVocabularyHeadProducerV1;
use std::fs::File;
use std::io::Read;

#[derive(Debug, thiserror::Error)]
pub enum PftVocabularySameHiddenErrorV1 {
    #[error("PFT base head checkpoint/vocabulary differs from the correction")]
    Binding,
    #[error("PFT base head file I/O: {0}")]
    Io(#[from] std::io::Error),
    #[error("PFT base head must be an exact bounded regular file")]
    FileBound,
    #[error("PFT base head: {0}")]
    Head(#[from] PftVocabularyHeadErrorV1),
    #[error("PFT features and correction: {0}")]
    Features(#[from] PftVocabularyFeatureAdapterErrorV1),
}

/// The owner admits the relationship between the checkpoint and its head.
pub struct PftVocabularySameHiddenFilesV1 {
    pub features: PftVocabularyFeatureFilesV1,
    pub base_head: File,
}
pub struct PftVocabularySameHiddenV1 {
    base: PftVocabularyHeadProducerV1,
    correction: PftVocabularyWithFeaturesV1,
}
/// The base, features and corrected logits share the exact supplied input.
pub struct PftVocabularySameHiddenPredictionV1 {
    base: PftProducedVocabularyBaseV1,
    corrected: PftVocabularyFeaturePredictionV1,
}

impl PftVocabularySameHiddenPredictionV1 {
    /// Read-only base logits from this exact combined evaluation.
    pub fn base(&self) -> &PftProducedVocabularyBaseV1 {
        &self.base
    }

    /// Read-only features and correction from this exact combined evaluation.
    pub fn corrected(&self) -> &PftVocabularyFeaturePredictionV1 {
        &self.corrected
    }
}

pub fn load_pft_vocabulary_same_hidden_v1(
    expected: &PftBoundaryBindingV1,
    correction_pin: &PftVocabularyCorrectionPinV1,
    head_pin: &PftVocabularyHeadPinV1,
    manifest: &[u8],
    receipt: &PftParameterShardRetentionReceiptV1,
    sources: Vec<File>,
    files: PftVocabularySameHiddenFilesV1,
) -> Result<PftVocabularySameHiddenV1, PftVocabularySameHiddenErrorV1> {
    if head_pin.base_checkpoint_digest != correction_pin.base_checkpoint_digest
        || head_pin.vocabulary_digest != correction_pin.vocabulary_digest
    {
        return Err(PftVocabularySameHiddenErrorV1::Binding);
    }
    let metadata = files.base_head.metadata()?;
    if !metadata.is_file() || metadata.len() != PFT_HEAD_BYTES_V1 as u64 {
        return Err(PftVocabularySameHiddenErrorV1::FileBound);
    }
    let mut bytes = Vec::new();
    bytes
        .try_reserve_exact(PFT_HEAD_BYTES_V1 + 1)
        .map_err(|_| PftVocabularyHeadErrorV1::Capacity)?;
    files
        .base_head
        .take(PFT_HEAD_BYTES_V1 as u64 + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() != PFT_HEAD_BYTES_V1 {
        return Err(PftVocabularySameHiddenErrorV1::FileBound);
    }
    let base = PftVocabularyHeadProducerV1::load(&bytes, head_pin)?;
    drop(bytes);
    let correction = load_pft_vocabulary_with_features_v1(
        expected,
        correction_pin,
        manifest,
        receipt,
        sources,
        files.features,
    )?;
    Ok(PftVocabularySameHiddenV1 { base, correction })
}

impl PftVocabularySameHiddenV1 {
    /// The only numerical input is one immutable hidden row.
    pub fn forward_hidden(
        &self,
        hidden: &[f32],
    ) -> Result<PftVocabularySameHiddenPredictionV1, PftVocabularySameHiddenErrorV1> {
        let base = self.base.produce(hidden)?;
        let corrected = self.correction.forward_hidden(base.logits(), hidden)?;
        if base.hidden_digest() != corrected.features.hidden_digest() {
            return Err(PftVocabularySameHiddenErrorV1::Binding);
        }
        Ok(PftVocabularySameHiddenPredictionV1 { base, corrected })
    }
}
