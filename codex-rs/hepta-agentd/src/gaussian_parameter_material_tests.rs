//! Structural codec fixtures only. The synthetic zero masses below deliberately
//! have no Gaussian numerical qualification and are never passed to a kernel.

use pretty_assertions::assert_eq;

use super::*;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;

pub(crate) fn synthetic_material() -> Result<Vec<u8>> {
    synthetic_material_for_word(1_u64 << 23)
}

pub(crate) fn synthetic_material_for_word(shrink_word: u64) -> Result<Vec<u8>> {
    let mut model = vec![0; MODEL_BYTES];
    model[..8].copy_from_slice(b"GPMODR00");
    model[8..16].copy_from_slice(&1_u64.to_le_bytes());
    model[16..24].copy_from_slice(&33_u64.to_le_bytes());
    model[24..32].copy_from_slice(&64_u64.to_le_bytes());
    model[64..96].copy_from_slice(&P_RULE);
    model[96..128].copy_from_slice(&H_RULE);
    let tag = recipe_tag(&model, shrink_word);
    model[32..64].copy_from_slice(tag.as_array());
    Ok(encode_gaussian_parameter_material_v1(
        &model,
        shrink_word,
        GaussianParameterEvidenceV1 {
            dataset_digest: Digest32::of_bytes(b"original-dataset"),
            d5_support_digest: Digest32::of_bytes(b"original-D5-support"),
            fit_receipt_digest: Digest32::of_bytes(b"original-fit-receipt"),
            scaled_gate_receipt_digest: Digest32::of_bytes(b"original-scaled-gate-receipt"),
            selection_receipt_digest: Digest32::of_bytes(b"original-D5-selection"),
        },
    )?)
}

#[test]
fn full_model_digest_is_separate_from_recipe_tag_and_selected_word() -> Result<()> {
    let bytes = synthetic_material()?;
    let material = GaussianParameterMaterialV1::decode(&bytes)?;
    assert_eq!(material.as_bytes(), bytes);
    assert_eq!(material.shrink_word(), 1_u64 << 23);
    assert_eq!(
        material.recipe(),
        GaussianParameterRecipeV1::D5HazardUniform33FreshSeedR0
    );
    assert_eq!(material.model_bytes().len(), 1_712);
    assert_eq!(
        material.model_digest(),
        Digest32::of_bytes(material.model_bytes())
    );
    assert_ne!(material.model_digest(), material.opaque_model_tag());
    assert_ne!(material.digest(), material.model_digest());
    assert_eq!(
        material.evidence().selection_receipt_digest,
        Digest32::of_bytes(b"original-D5-selection")
    );

    // Keeping the opaque tag cannot hide a change anywhere in the full model.
    let mut changed = bytes;
    changed[MODEL_OFFSET + 1_600] ^= 1;
    assert!(matches!(
        GaussianParameterMaterialV1::decode(&changed),
        Err(GaussianParameterMaterialErrorV1::ModelIdentity)
    ));
    let replacement_digest = Digest32::of_bytes(&changed[MODEL_OFFSET..]);
    changed[224..256].copy_from_slice(replacement_digest.as_array());
    assert!(matches!(
        GaussianParameterMaterialV1::decode(&changed),
        Err(GaussianParameterMaterialErrorV1::ModelIdentity)
    ));
    Ok(())
}

#[test]
fn material_rejects_missing_original_claims_and_noncanonical_word_domain() -> Result<()> {
    let bytes = synthetic_material()?;
    for offset in [64, 96, 128, 160, 192] {
        let mut changed = bytes.clone();
        changed[offset..offset + 32].fill(0);
        assert!(matches!(
            GaussianParameterMaterialV1::decode(&changed),
            Err(GaussianParameterMaterialErrorV1::EmptyEvidence)
        ));
    }
    for word in [0, (1_u64 << 22) - 1, (3_u64 << 22) + 1, u64::MAX] {
        let mut changed = bytes.clone();
        changed[16..24].copy_from_slice(&word.to_le_bytes());
        assert!(matches!(
            GaussianParameterMaterialV1::decode(&changed),
            Err(GaussianParameterMaterialErrorV1::LambdaDomain)
        ));
    }
    for offset in [0, 8, 24, 32] {
        let mut changed = bytes.clone();
        changed[offset] ^= 1;
        assert!(matches!(
            GaussianParameterMaterialV1::decode(&changed),
            Err(GaussianParameterMaterialErrorV1::Header)
        ));
    }
    Ok(())
}

#[test]
fn material_rejects_truncated_or_extended_payload_before_indexing() -> Result<()> {
    let bytes = synthetic_material()?;
    for len in [0, 7, 31, 255, bytes.len() - 1] {
        assert!(matches!(
            GaussianParameterMaterialV1::decode(&bytes[..len]),
            Err(GaussianParameterMaterialErrorV1::Length)
        ));
    }
    let mut extended = bytes;
    extended.push(0);
    assert!(matches!(
        GaussianParameterMaterialV1::decode(&extended),
        Err(GaussianParameterMaterialErrorV1::Length)
    ));
    Ok(())
}
