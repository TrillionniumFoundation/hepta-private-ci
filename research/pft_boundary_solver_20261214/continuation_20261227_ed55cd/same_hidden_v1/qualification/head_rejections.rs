use crate::feature_adapter::PftVocabularyFeatureFilesV1;
use crate::same_hidden::PftVocabularySameHiddenFilesV1;
use crate::same_hidden::PftVocabularySameHiddenV1;
use crate::same_hidden::load_pft_vocabulary_same_hidden_v1;
use codex_hepta_learning_artifacts::PftBoundaryBindingV1;
use codex_hepta_learning_artifacts::PftParameterShardRetentionReceiptV1;
use codex_hepta_neuron::PftVocabularyCorrectionPinV1;
use codex_hepta_neuron::PftVocabularyHeadErrorV1;
use codex_hepta_neuron::PftVocabularyHeadPinV1;
use codex_hepta_neuron::PftVocabularyHeadProducerV1;
use codex_hepta_types::Digest32;
use std::collections::BTreeMap;
use std::error::Error;
use std::fs::File;
use std::io::Seek;
use std::io::SeekFrom;
use std::path::Path;

pub fn run(
    binding: &PftBoundaryBindingV1,
    pin: &PftVocabularyCorrectionPinV1,
    head_pin: &PftVocabularyHeadPinV1,
    manifest: &[u8],
    receipt: &PftParameterShardRetentionReceiptV1,
    profile: &Path,
    data: &Path,
    head_file: &Path,
    model: &PftVocabularySameHiddenV1,
) -> Result<BTreeMap<String, bool>, Box<dyn Error>> {
    let mut checks = BTreeMap::new();
    let load = |pin_head: &PftVocabularyHeadPinV1, mut head: File, offset: u64| {
        head.seek(SeekFrom::Start(offset))?;
        Ok::<_, Box<dyn Error>>(load_pft_vocabulary_same_hidden_v1(
            binding,
            pin,
            pin_head,
            manifest,
            receipt,
            vec![
                File::open(data.join("owner_0.f64le.bin"))?,
                File::open(data.join("owner_1.f64le.bin"))?,
            ],
            PftVocabularySameHiddenFilesV1 {
                features: PftVocabularyFeatureFilesV1 {
                    feature_contract: File::open(profile.join("FEATURE_CONTRACT.json"))?,
                    basis: File::open(profile.join("basis.f64le.bin"))?,
                },
                base_head: head,
            },
        )?)
    };
    let mut changed = head_pin.clone();
    changed.base_checkpoint_digest = Digest32::of_bytes(b"different checkpoint");
    checks.insert(
        "different_checkpoint_rejected".into(),
        load(&changed, File::open(head_file)?, 0).is_err(),
    );
    changed = head_pin.clone();
    changed.vocabulary_digest = Digest32::of_bytes(b"different vocabulary");
    checks.insert(
        "different_vocabulary_rejected".into(),
        load(&changed, File::open(head_file)?, 0).is_err(),
    );
    changed = head_pin.clone();
    changed.head_tensor_digest = Digest32::of_bytes(b"different head");
    checks.insert(
        "different_head_rejected".into(),
        load(&changed, File::open(head_file)?, 0).is_err(),
    );
    checks.insert(
        "nonzero_file_offset_rejected".into(),
        load(head_pin, File::open(head_file)?, 4).is_err(),
    );
    checks.insert(
        "directory_head_rejected".into(),
        load(head_pin, File::open(data)?, 0).is_err(),
    );
    for (name, hidden) in [
        ("short_hidden_rejected", vec![0.0_f32; 127]),
        ("long_hidden_rejected", vec![0.0_f32; 129]),
        ("nan_hidden_rejected", vec![f32::NAN; 128]),
        ("infinite_hidden_rejected", vec![f32::INFINITY; 128]),
    ] {
        checks.insert(name.into(), model.forward_hidden(&hidden).is_err());
    }
    let mut raw = std::fs::read(head_file)?;
    for (name, word) in [
        ("nan_head_rejected", f32::NAN),
        ("infinite_head_rejected", f32::INFINITY),
    ] {
        let original = raw[..4].to_vec();
        raw[..4].copy_from_slice(&word.to_le_bytes());
        let mut adjusted = head_pin.clone();
        adjusted.head_tensor_digest = Digest32::of_bytes(&raw);
        checks.insert(
            name.into(),
            matches!(
                PftVocabularyHeadProducerV1::load(&raw, &adjusted),
                Err(PftVocabularyHeadErrorV1::NonFinite)
            ),
        );
        raw[..4].copy_from_slice(&original);
    }
    checks.insert(
        "short_head_rejected".into(),
        matches!(
            PftVocabularyHeadProducerV1::load(&raw[..raw.len() - 4], head_pin),
            Err(PftVocabularyHeadErrorV1::Length)
        ),
    );
    raw.extend_from_slice(&0.0_f32.to_le_bytes());
    checks.insert(
        "long_head_rejected".into(),
        matches!(
            PftVocabularyHeadProducerV1::load(&raw, head_pin),
            Err(PftVocabularyHeadErrorV1::Length)
        ),
    );
    raw.truncate(raw.len() - 4);
    changed = head_pin.clone();
    changed.head_tensor_digest = Digest32::ZERO;
    checks.insert(
        "zero_head_pin_rejected".into(),
        matches!(
            PftVocabularyHeadProducerV1::load(&raw, &changed),
            Err(PftVocabularyHeadErrorV1::Binding)
        ),
    );
    Ok(checks)
}
