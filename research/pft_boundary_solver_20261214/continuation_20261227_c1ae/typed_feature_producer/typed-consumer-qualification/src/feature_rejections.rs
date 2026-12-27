use std::collections::BTreeMap;
use std::fs::File;
use std::path::Path;

use codex_hepta_learning_artifacts::PftBoundaryBindingV1;
use codex_hepta_learning_artifacts::PftParameterShardRetentionReceiptV1;
use codex_hepta_neuron::PFT_FEATURE_DOCUMENT_BYTES_MAX_V1;
use codex_hepta_neuron::PFT_HIDDEN_WIDTH_V1;
use codex_hepta_neuron::PFT_VOCABULARY_V1;
use codex_hepta_neuron::PftVocabularyCorrectionErrorV1;
use codex_hepta_neuron::PftVocabularyCorrectionPinV1;
use codex_hepta_neuron::PftVocabularyCorrectionV1;
use codex_hepta_neuron::PftVocabularyFeatureErrorV1 as FeatureError;
use codex_hepta_neuron::PftVocabularyFeatureProducerV1 as Producer;
use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;

use crate::Result;
use crate::feature_adapter::PftVocabularyFeatureAdapterErrorV1;
use crate::feature_adapter::PftVocabularyFeatureFilesV1;
use crate::feature_adapter::load_pft_vocabulary_with_features_v1;

pub(crate) fn run(
    binding: &PftBoundaryBindingV1,
    pin: &PftVocabularyCorrectionPinV1,
    manifest: &[u8],
    receipt: &PftParameterShardRetentionReceiptV1,
    profile_dir: &Path,
    data_dir: &Path,
    model: &PftVocabularyCorrectionV1,
) -> Result<BTreeMap<&'static str, bool>> {
    let document = std::fs::read(profile_dir.join("FEATURE_CONTRACT.json"))?;
    let basis = std::fs::read(profile_dir.join("basis.f64le.bin"))?;
    let producer = Producer::load(&document, pin.feature_contract_digest, &basis)?;
    let mut checks = BTreeMap::new();
    checks.insert(
        "feature_document_digest_mismatch",
        matches!(
            Producer::load(&document, Digest32::of_bytes(b"other-document"), &basis),
            Err(FeatureError::DocumentDigest)
        ),
    );
    checks.insert(
        "oversized_feature_document",
        matches!(
            Producer::load(
                &vec![b' '; PFT_FEATURE_DOCUMENT_BYTES_MAX_V1 + 1],
                pin.feature_contract_digest,
                &basis
            ),
            Err(FeatureError::Length)
        ),
    );
    checks.insert(
        "malformed_feature_document_verified_bytes",
        matches!(
            Producer::load(b"{", Digest32::of_bytes(b"{"), &basis),
            Err(FeatureError::DocumentFormat)
        ),
    );
    for (name, pointer, replacement) in [
        (
            "unsupported_feature_schema",
            "/schema",
            json!("other-schema"),
        ),
        (
            "changed_feature_formula",
            "/feature/formula",
            json!(["phi = hidden"]),
        ),
        (
            "wrong_hidden_declared_dtype",
            "/encoder/hidden_dtype",
            json!("float64"),
        ),
        (
            "wrong_basis_declared_shape",
            "/feature/basis_shape",
            json!([8, 128]),
        ),
    ] {
        let mut fixture: Value = serde_json::from_slice(&document)?;
        *fixture
            .pointer_mut(pointer)
            .ok_or("missing fixture pointer")? = replacement;
        let bytes = serde_json::to_vec(&fixture)?;
        checks.insert(
            name,
            matches!(
                Producer::load(&bytes, Digest32::of_bytes(&bytes), &basis),
                Err(FeatureError::FeatureContract)
            ),
        );
    }
    checks.insert(
        "short_basis",
        matches!(
            Producer::load(
                &document,
                pin.feature_contract_digest,
                &basis[..basis.len() - 8]
            ),
            Err(FeatureError::Length)
        ),
    );
    let mut corrupt = basis.clone();
    corrupt[0] ^= 1;
    checks.insert(
        "basis_digest_mismatch",
        matches!(
            Producer::load(&document, pin.feature_contract_digest, &corrupt),
            Err(FeatureError::BasisDigest)
        ),
    );
    for (name, value) in [
        ("nan_basis_with_matching_digest", f64::NAN),
        ("infinite_basis_with_matching_digest", f64::INFINITY),
    ] {
        let mut malformed = basis.clone();
        malformed[..8].copy_from_slice(&value.to_le_bytes());
        let mut fixture: Value = serde_json::from_slice(&document)?;
        fixture["feature"]["basis_raw_sha256"] = json!(Digest32::of_bytes(&malformed).to_string());
        let bytes = serde_json::to_vec(&fixture)?;
        checks.insert(
            name,
            matches!(
                Producer::load(&bytes, Digest32::of_bytes(&bytes), &malformed),
                Err(FeatureError::NonFinite)
            ),
        );
    }
    let hidden = [0.0_f32; PFT_HIDDEN_WIDTH_V1];
    checks.insert(
        "short_hidden",
        matches!(producer.produce(&hidden[..127]), Err(FeatureError::Length)),
    );
    checks.insert(
        "long_hidden",
        matches!(producer.produce(&[0.0_f32; 129]), Err(FeatureError::Length)),
    );
    for (name, value) in [("nan_hidden", f32::NAN), ("infinite_hidden", f32::INFINITY)] {
        let mut malformed = hidden;
        malformed[0] = value;
        checks.insert(
            name,
            matches!(producer.produce(&malformed), Err(FeatureError::NonFinite)),
        );
    }
    let huge_basis: Vec<u8> = (0..128 * 8).flat_map(|_| 1e308_f64.to_le_bytes()).collect();
    let mut huge_document: Value = serde_json::from_slice(&document)?;
    huge_document["feature"]["basis_raw_sha256"] =
        json!(Digest32::of_bytes(&huge_basis).to_string());
    let huge_bytes = serde_json::to_vec(&huge_document)?;
    let huge_producer = Producer::load(&huge_bytes, Digest32::of_bytes(&huge_bytes), &huge_basis)?;
    checks.insert(
        "finite_hidden_projection_overflow",
        matches!(
            huge_producer.produce(&[f32::MAX; 128]),
            Err(FeatureError::Arithmetic)
        ),
    );
    let base = vec![0.0_f64; PFT_VOCABULARY_V1];
    let mut other_document: Value = serde_json::from_slice(&document)?;
    other_document["qualification_scope"] =
        json!("deliberately different admitted document fixture");
    let other_bytes = serde_json::to_vec(&other_document)?;
    let other_producer = Producer::load(&other_bytes, Digest32::of_bytes(&other_bytes), &basis)?;
    checks.insert(
        "produced_feature_binding_mismatch",
        matches!(
            model.forward_produced(&base, &other_producer.produce(&hidden)?),
            Err(PftVocabularyCorrectionErrorV1::Binding)
        ),
    );
    let owner_0 = std::fs::read(data_dir.join("owner_0.f64le.bin"))?;
    let owner_1 = std::fs::read(data_dir.join("owner_1.f64le.bin"))?;
    let mut other_pin = pin.clone();
    other_pin.base_checkpoint_digest = Digest32::of_bytes(b"different-checkpoint-fixture");
    checks.insert(
        "load_checkpoint_binding_mismatch",
        matches!(
            load_pft_vocabulary_with_features_v1(
                binding,
                &other_pin,
                manifest,
                receipt,
                vec![
                    File::open(data_dir.join("owner_0.f64le.bin"))?,
                    File::open(data_dir.join("owner_1.f64le.bin"))?
                ],
                PftVocabularyFeatureFilesV1 {
                    feature_contract: File::open(profile_dir.join("FEATURE_CONTRACT.json"))?,
                    basis: File::open(profile_dir.join("basis.f64le.bin"))?,
                }
            ),
            Err(PftVocabularyFeatureAdapterErrorV1::Binding)
        ),
    );
    let other_model = PftVocabularyCorrectionV1::load([&owner_0, &owner_1], &other_pin)?;
    checks.insert(
        "produced_checkpoint_binding_mismatch",
        matches!(
            other_model.forward_produced(&base, &producer.produce(&hidden)?),
            Err(PftVocabularyCorrectionErrorV1::Binding)
        ),
    );
    Ok(checks)
}
