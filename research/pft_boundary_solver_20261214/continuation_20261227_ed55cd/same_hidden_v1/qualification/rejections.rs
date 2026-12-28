use std::collections::BTreeMap;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::path::Path;

use codex_hepta_learning_artifacts::PftBoundaryBindingV1;
use codex_hepta_learning_artifacts::PftParameterEncodingV1;
use codex_hepta_learning_artifacts::PftParameterShardRetentionReceiptV1;
use codex_hepta_learning_artifacts::PftParameterShardSpecV1;
use codex_hepta_learning_artifacts::PftParameterShardV1;
use codex_hepta_learning_artifacts::encode_pft_parameter_shards_v1;
use codex_hepta_neuron::PFT_FEATURES_V1;
use codex_hepta_neuron::PFT_OWNER_BYTES_V1;
use codex_hepta_neuron::PFT_OWNER_PARAMETERS_V1;
use codex_hepta_neuron::PFT_VOCABULARY_V1;
use codex_hepta_neuron::PftVocabularyCorrectionErrorV1 as NumericError;
use codex_hepta_neuron::PftVocabularyCorrectionPinV1;
use codex_hepta_neuron::PftVocabularyCorrectionV1;
use codex_hepta_types::Digest32;

use crate::Result;
use crate::adapter::PftVocabularyShardAdapterErrorV1 as AdapterError;
use crate::adapter::load_pft_vocabulary_from_authorized_files_v1 as load;

pub(crate) fn run(
    binding: &PftBoundaryBindingV1,
    pin: &PftVocabularyCorrectionPinV1,
    manifest: &[u8],
    receipt: &PftParameterShardRetentionReceiptV1,
    data_dir: &Path,
    model: &PftVocabularyCorrectionV1,
) -> Result<BTreeMap<&'static str, bool>> {
    let mut checks = BTreeMap::new();
    let p0 = data_dir.join("owner_0.f64le.bin");
    let p1 = data_dir.join("owner_1.f64le.bin");
    let bytes0 = crate::checked_read(&p0, PFT_OWNER_BYTES_V1 as u64, pin.owner_payload_digests[0])?;
    let bytes1 = crate::checked_read(&p1, PFT_OWNER_BYTES_V1 as u64, pin.owner_payload_digests[1])?;
    let files = || -> Result<Vec<File>> { Ok(vec![File::open(&p0)?, File::open(&p1)?]) };
    checks.insert(
        "swapped_owners",
        load(
            binding,
            pin,
            manifest,
            receipt,
            vec![File::open(&p1)?, File::open(&p0)?],
        )
        .is_err(),
    );
    let mut wrong_receipt = receipt.clone();
    wrong_receipt.manifest_digest = Digest32::of_bytes(b"wrong-receipt");
    checks.insert(
        "wrong_retention_receipt",
        matches!(
            load(binding, pin, manifest, &wrong_receipt, files()?),
            Err(AdapterError::Storage(_))
        ),
    );
    let mut wrong_binding = binding.clone();
    wrong_binding.variable_layout_digest = Digest32::of_bytes(b"wrong-layout");
    checks.insert(
        "wrong_layout",
        matches!(
            load(&wrong_binding, pin, manifest, receipt, files()?),
            Err(AdapterError::Binding)
        ),
    );
    let mut altered = manifest.to_vec();
    altered[0] ^= 1;
    checks.insert(
        "altered_manifest",
        matches!(
            load(binding, pin, &altered, receipt, files()?),
            Err(AdapterError::Binding)
        ),
    );
    checks.insert(
        "short_tensor",
        matches!(
            PftVocabularyCorrectionV1::load([&bytes0[..bytes0.len() - 8], &bytes1], pin),
            Err(NumericError::Length)
        ),
    );
    checks.insert(
        "f32_size_tensor",
        matches!(
            PftVocabularyCorrectionV1::load([&bytes0[..bytes0.len() / 2], &bytes1], pin),
            Err(NumericError::Length)
        ),
    );
    checks.insert("tampered_payload", {
        let mut corrupt = bytes0.clone();
        corrupt[0] ^= 1;
        matches!(
            PftVocabularyCorrectionV1::load([&corrupt, &bytes1], pin),
            Err(NumericError::PayloadDigest)
        )
    });
    // Re-admit each malformed fixture through the actual byte-manifest API.
    // This reaches the numerical rejection after successful byte verification.
    for (label, word) in [
        ("nan_tensor_after_byte_verification", f64::NAN),
        ("infinite_tensor_after_byte_verification", f64::INFINITY),
    ] {
        let mut malformed = bytes0.clone();
        malformed[..8].copy_from_slice(&word.to_le_bytes());
        let path = data_dir.join(format!("{label}.bin"));
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&path)?;
        file.write_all(&malformed)?;
        file.sync_all()?;
        let mut fixture_pin = pin.clone();
        fixture_pin.owner_payload_digests[0] = Digest32::of_bytes(&malformed);
        let shards: Vec<_> = (0..2)
            .map(|owner| {
                Ok(PftParameterShardV1 {
                    spec: PftParameterShardSpecV1 {
                        owner: owner as u32,
                        parameters: PFT_OWNER_PARAMETERS_V1 as u64,
                        encoding: PftParameterEncodingV1::Float64LittleEndian,
                        layout_digest: fixture_pin.owner_layout_digest(owner)?,
                    },
                    bytes_digest: fixture_pin.owner_payload_digests[owner],
                })
            })
            .collect::<std::result::Result<_, NumericError>>()?;
        let fixture_manifest = encode_pft_parameter_shards_v1(binding, &shards)?;
        fixture_pin.manifest_digest = Digest32::of_bytes(&fixture_manifest);
        let fixture_receipt = PftParameterShardRetentionReceiptV1 {
            binding: binding.clone(),
            manifest_digest: fixture_pin.manifest_digest,
        };
        checks.insert(
            label,
            matches!(
                load(
                    binding,
                    &fixture_pin,
                    &fixture_manifest,
                    &fixture_receipt,
                    vec![File::open(path)?, File::open(&p1)?]
                ),
                Err(AdapterError::Numerical(NumericError::NonFinite))
            ),
        );
    }
    let mut base = vec![0.0; PFT_VOCABULARY_V1];
    let mut phi = [0.0; PFT_FEATURES_V1];
    phi[0] = std::f64::consts::FRAC_1_SQRT_2;
    let input = pin.input_binding_digest();
    checks.insert(
        "wrong_input_binding",
        matches!(
            model.forward(Digest32::of_bytes(b"wrong-input"), &base, &phi),
            Err(NumericError::Binding)
        ),
    );
    checks.insert(
        "short_base_logits",
        matches!(
            model.forward(input, &base[..base.len() - 1], &phi),
            Err(NumericError::Length)
        ),
    );
    base[0] = f64::NAN;
    checks.insert(
        "nan_base_logits",
        matches!(
            model.forward(input, &base, &phi),
            Err(NumericError::NonFinite)
        ),
    );
    base[0] = 0.0;
    phi[1] = f64::INFINITY;
    checks.insert(
        "infinite_phi",
        matches!(
            model.forward(input, &base, &phi),
            Err(NumericError::NonFinite)
        ),
    );
    phi[1] = 2.0;
    checks.insert(
        "phi_norm_violation",
        matches!(
            model.forward(input, &base, &phi),
            Err(NumericError::FeatureContract)
        ),
    );
    phi[1] = 0.0;
    phi[0] = 1.0;
    checks.insert(
        "wrong_constant_feature",
        matches!(
            model.forward(input, &base, &phi),
            Err(NumericError::FeatureContract)
        ),
    );
    let huge: Vec<u8> = (0..PFT_OWNER_PARAMETERS_V1)
        .flat_map(|_| 1e308_f64.to_le_bytes())
        .collect();
    let mut huge_pin = pin.clone();
    huge_pin.owner_payload_digests = [Digest32::of_bytes(&huge); 2];
    let huge_model = PftVocabularyCorrectionV1::load([&huge, &huge], &huge_pin)?;
    phi.fill(0.25);
    phi[0] = std::f64::consts::FRAC_1_SQRT_2;
    checks.insert(
        "finite_input_arithmetic_overflow",
        matches!(
            huge_model.forward(huge_pin.input_binding_digest(), &base, &phi),
            Err(NumericError::Arithmetic)
        ),
    );
    Ok(checks)
}
