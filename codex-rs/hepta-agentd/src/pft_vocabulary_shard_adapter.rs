//! Reuse the existing PFT byte loader before vocabulary correction decoding.
//!
//! This helper intentionally creates no registry,
//! CURRENT view, Replay use, signer, selection or activation authority. The
//! future owner wrapper must obtain those existing admissions separately.
//! Its narrow closure is authorized files -> verified bytes -> typed numbers.

use std::fs::File;

use codex_hepta_learning_artifacts::LoadedPftParameterShardsV1;
use codex_hepta_learning_artifacts::PftBoundaryBindingV1;
use codex_hepta_learning_artifacts::PftParameterEncodingV1;
use codex_hepta_learning_artifacts::PftParameterShardErrorV1;
use codex_hepta_learning_artifacts::PftParameterShardRetentionReceiptV1;
use codex_hepta_learning_artifacts::PftParameterShardSpecV1;
use codex_hepta_learning_artifacts::PftParameterShardStorageErrorV1;
use codex_hepta_learning_artifacts::decode_pft_parameter_shards_v1;
use codex_hepta_learning_artifacts::load_pft_parameter_shards_v1;
use codex_hepta_neuron::PFT_OWNER_PARAMETERS_V1;
use codex_hepta_neuron::PFT_TOTAL_BYTES_V1;
use codex_hepta_neuron::PftVocabularyCorrectionErrorV1;
use codex_hepta_neuron::PftVocabularyCorrectionPinV1;
use codex_hepta_neuron::PftVocabularyCorrectionV1;
use codex_hepta_types::Digest32;

#[derive(Debug, thiserror::Error)]
pub enum PftVocabularyShardAdapterErrorV1 {
    #[error("PFT vocabulary shard binding mismatch")]
    Binding,
    #[error("PFT parameter manifest: {0}")]
    Manifest(#[from] PftParameterShardErrorV1),
    #[error("PFT parameter storage: {0}")]
    Storage(#[from] PftParameterShardStorageErrorV1),
    #[error("PFT numerical payload: {0}")]
    Numerical(#[from] PftVocabularyCorrectionErrorV1),
}

fn layouts(
    expected: &PftBoundaryBindingV1,
    pin: &PftVocabularyCorrectionPinV1,
) -> Result<[PftParameterShardSpecV1; 2], PftVocabularyShardAdapterErrorV1> {
    if expected.logical_owners != 2
        || expected.trainable_parameters != (PFT_OWNER_PARAMETERS_V1 * 2) as u64
        || expected.base_checkpoint_digest != pin.base_checkpoint_digest
        || expected.graph_digest != pin.graph_digest()
        || expected.variable_layout_digest != pin.variable_layout_digest()?
    {
        return Err(PftVocabularyShardAdapterErrorV1::Binding);
    }
    Ok([
        PftParameterShardSpecV1 {
            owner: 0,
            parameters: PFT_OWNER_PARAMETERS_V1 as u64,
            encoding: PftParameterEncodingV1::Float64LittleEndian,
            layout_digest: pin.owner_layout_digest(/*owner*/ 0)?,
        },
        PftParameterShardSpecV1 {
            owner: 1,
            parameters: PFT_OWNER_PARAMETERS_V1 as u64,
            encoding: PftParameterEncodingV1::Float64LittleEndian,
            layout_digest: pin.owner_layout_digest(/*owner*/ 1)?,
        },
    ])
}

/// Only an independent admitted binding/receipt and already authorized file
/// handles may enter here. No receipt is inferred from the files being loaded.
pub fn load_pft_vocabulary_from_authorized_files_v1(
    expected: &PftBoundaryBindingV1,
    pin: &PftVocabularyCorrectionPinV1,
    manifest: &[u8],
    receipt: &PftParameterShardRetentionReceiptV1,
    sources: Vec<File>,
) -> Result<PftVocabularyCorrectionV1, PftVocabularyShardAdapterErrorV1> {
    let admitted_layouts = layouts(expected, pin)?;
    if Digest32::of_bytes(manifest) != pin.manifest_digest {
        return Err(PftVocabularyShardAdapterErrorV1::Binding);
    }
    let loaded = load_pft_parameter_shards_v1(
        expected,
        &admitted_layouts,
        manifest,
        receipt,
        sources,
        PFT_TOTAL_BYTES_V1 as u64,
    )?;
    decode_loaded_pft_vocabulary_v1(expected, pin, manifest, loaded)
}

/// Consume the raw-byte owner so its buffers are released after typed decode.
/// No fake tabular payload or local-constraint solver handoff is constructed.
fn decode_loaded_pft_vocabulary_v1(
    expected: &PftBoundaryBindingV1,
    pin: &PftVocabularyCorrectionPinV1,
    manifest: &[u8],
    loaded: LoadedPftParameterShardsV1,
) -> Result<PftVocabularyCorrectionV1, PftVocabularyShardAdapterErrorV1> {
    let admitted_layouts = layouts(expected, pin)?;
    let shards = decode_pft_parameter_shards_v1(expected, &admitted_layouts, manifest)?;
    if Digest32::of_bytes(manifest) != pin.manifest_digest
        || loaded.verified().manifest_digest() != pin.manifest_digest
        || loaded.verified().shards() != shards.as_slice()
        || loaded.payloads().len() != 2
        || shards
            .iter()
            .enumerate()
            .any(|(owner, shard)| shard.bytes_digest != pin.owner_payload_digests[owner])
    {
        return Err(PftVocabularyShardAdapterErrorV1::Binding);
    }
    Ok(PftVocabularyCorrectionV1::load(
        [
            loaded.payloads()[0].as_slice(),
            loaded.payloads()[1].as_slice(),
        ],
        pin,
    )?)
}
