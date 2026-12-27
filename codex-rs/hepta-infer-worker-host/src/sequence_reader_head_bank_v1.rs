//! Ordered, bounded host-selected heads over one admitted immutable sequence.
//! This binds numerical material only; no source or execution authority is made.

use std::collections::BTreeSet;
use std::sync::Arc;

use codex_hepta_infer_core::sequence_feature_v3::ImmutableFeatureSequenceV3;
use codex_hepta_types::Digest32;

use super::SequenceProviderErrorV1;
use crate::LoadedSequenceHeadV1;
use crate::model_worker::SequenceCellHeadV3;

pub(super) struct SequenceReaderHeadBankV1 {
    pub(super) heads: Vec<Arc<SequenceCellHeadV3>>,
    pub(super) artifact_digest: Digest32,
    pub(super) weights_digest: Digest32,
}

impl SequenceReaderHeadBankV1 {
    pub(super) fn bind(
        artifacts: &[LoadedSequenceHeadV1],
        sequence: &ImmutableFeatureSequenceV3,
        maximum_attention_pairs: u64,
    ) -> Result<Self, SequenceProviderErrorV1> {
        if !(2..=32).contains(&artifacts.len())
            || maximum_attention_pairs == 0
            || maximum_attention_pairs > 2_000_000
        {
            return Err(SequenceProviderErrorV1::WorkLimit);
        }
        let active_rows = sequence.mask().iter().filter(|value| **value == 1).count() as u64;
        let mut cells = BTreeSet::new();
        let mut attention_pairs = 0_u64;
        let mut artifact_bytes = b"hepta.sequence-reader.ordered-artifacts.v1\0".to_vec();
        let mut weight_bytes = b"hepta.sequence-reader.ordered-heads.v1\0".to_vec();
        artifact_bytes.extend_from_slice(&(artifacts.len() as u64).to_be_bytes());
        weight_bytes.extend_from_slice(&(artifacts.len() as u64).to_be_bytes());
        let mut heads = Vec::with_capacity(artifacts.len());
        for artifact in artifacts {
            let head = artifact.head();
            if !head.compatible_with(sequence.identity(), sequence.shape().1)
                || !cells.insert(head.cell_id().clone())
            {
                return Err(SequenceProviderErrorV1::IncompatibleSource);
            }
            attention_pairs = attention_pairs
                .checked_add(head.attention_pairs_for(active_rows))
                .ok_or(SequenceProviderErrorV1::WorkLimit)?;
            if attention_pairs > maximum_attention_pairs {
                return Err(SequenceProviderErrorV1::WorkLimit);
            }
            artifact_bytes.extend_from_slice(artifact.artifact_digest().as_array());
            weight_bytes.extend_from_slice(head.digest().as_array());
            heads.push(Arc::clone(head));
        }
        Ok(Self {
            heads,
            artifact_digest: Digest32::of_bytes(&artifact_bytes),
            weights_digest: Digest32::of_bytes(&weight_bytes),
        })
    }
}
