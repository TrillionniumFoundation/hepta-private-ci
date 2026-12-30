use pretty_assertions::assert_eq;

use super::*;

fn digest(byte: u8) -> Digest32 {
    Digest32::from_array([byte; 32])
}

fn bundle() -> CellCompatibilityBundleV1 {
    CellCompatibilityBundleV1 {
        artifact_id: StableId::new("bundle:codec").expect("id"),
        generation: Generation::new(/*value*/ 3).expect("generation"),
        components: CellBundleComponentsV1 {
            base: digest(/*byte*/ 1),
            heads: digest(/*byte*/ 2),
            composition: digest(/*byte*/ 3),
            encoder: digest(/*byte*/ 4),
            tokenizer: digest(/*byte*/ 5),
            normalizer: digest(/*byte*/ 6),
            calibration: digest(/*byte*/ 7),
            numeric_profile: digest(/*byte*/ 8),
            output_schema: digest(/*byte*/ 9),
            state_schema: digest(/*byte*/ 10),
            state_semantics: digest(/*byte*/ 11),
            organ_adapter: Some(digest(/*byte*/ 12)),
            cell_adapter: None,
        },
        rollback_predecessor: Some(digest(/*byte*/ 13)),
        training_lineage: Some(CellTrainingLineageV1 {
            source_bundle: digest(/*byte*/ 13),
            dataset: digest(/*byte*/ 14),
            update_rule: digest(/*byte*/ 15),
            evaluation_profile: digest(/*byte*/ 16),
        }),
    }
}

fn decode(bytes: &[u8]) -> Result<CellCompatibilityBundleV1, CellBundleDecodeErrorV1> {
    decode_cell_compatibility_bundle_canonical_v1(bytes, Digest32::of_bytes(bytes))
}

#[test]
fn original_digest_preimage_is_preserved_and_round_trips_every_field() {
    // Frozen from the original V1 preimage: u32 ID length, BE generation,
    // eleven required components, three option tags, then four lineage digests.
    let original: Digest32 = "a9de86b15a7fa4c8213d5286d2f63089d6543c4303f895ada9d8331519d28bdb"
        .parse()
        .expect("original digest");
    let value = bundle();
    let bytes = value.canonical_bytes().expect("canonical payload");
    assert_eq!(bytes.len(), 606);
    assert_eq!(value.digest(), Ok(original));
    assert_eq!(Digest32::of_bytes(&bytes), original);
    assert_eq!(
        decode_cell_compatibility_bundle_canonical_v1(&bytes, original),
        Ok(value)
    );
}

#[test]
fn optional_components_genesis_and_maximum_identity_round_trip() {
    for mask in 0_u8..8 {
        let mut value = bundle();
        value.components.organ_adapter = (mask & 1 != 0).then_some(digest(/*byte*/ 12));
        value.components.cell_adapter = (mask & 2 != 0).then_some(digest(/*byte*/ 17));
        if mask & 4 == 0 {
            value.training_lineage = None;
            value.rollback_predecessor = None;
        }
        let bytes = value.canonical_bytes().expect("optional components");
        assert_eq!(decode(&bytes), Ok(value));
    }
    let mut value = bundle();
    value.artifact_id = StableId::new("a".repeat(MAX_ID_BYTES)).expect("maximum ID");
    value.components.cell_adapter = Some(digest(/*byte*/ 17));
    value.generation = Generation::new(u64::MAX).expect("maximum generation");
    let bytes = value.canonical_bytes().expect("maximum payload");
    assert_eq!(bytes.len(), MAX_BYTES);
    assert_eq!(decode(&bytes), Ok(value));
}

#[test]
fn every_truncated_preimage_and_trailing_payload_is_rejected() {
    let bytes = bundle().canonical_bytes().expect("payload");
    for end in 0..bytes.len() {
        assert!(decode(&bytes[..end]).is_err(), "truncated at {end}");
    }
    let mut extra = bytes.clone();
    extra.push(/*value*/ 0);
    assert_eq!(decode(&extra), Err(CellBundleDecodeErrorV1::NonCanonical));
    let oversized = vec![0; MAX_BYTES + 1];
    assert_eq!(decode(&oversized), Err(CellBundleDecodeErrorV1::SizeLimit));
    assert_eq!(
        decode_cell_compatibility_bundle_canonical_v1(&bytes, digest(/*byte*/ 99)),
        Err(CellBundleDecodeErrorV1::DigestMismatch)
    );
}

#[test]
fn invalid_flags_identity_generation_and_original_lineage_are_rejected() {
    use CellBundleDecodeErrorV1 as E;
    let value = bundle();
    let bytes = value.canonical_bytes().expect("payload");
    let domain = CELL_COMPATIBILITY_BUNDLE_DOMAIN_V1.len();
    let id_start = domain + 4;
    let generation = id_start + value.artifact_id.as_str().len();
    let components = generation + 8;
    let options = components + REQUIRED_COMPONENTS * 32;
    let lineage = options + 33 + 1 + 33;
    let mut wrong = bytes.clone();
    wrong[0] ^= 1;
    assert_eq!(decode(&wrong), Err(E::UnsupportedVersion));
    wrong.clone_from(&bytes);
    wrong[domain..id_start].copy_from_slice(&u32::MAX.to_be_bytes());
    assert_eq!(decode(&wrong), Err(E::InvalidIdentity));
    wrong.clone_from(&bytes);
    wrong[id_start] = 0xff;
    assert_eq!(decode(&wrong), Err(E::InvalidIdentity));
    wrong.clone_from(&bytes);
    wrong[generation..components].fill(/*value*/ 0);
    assert_eq!(decode(&wrong), Err(E::InvalidGeneration));
    for tag in 2..=u8::MAX {
        wrong.clone_from(&bytes);
        wrong[options] = tag;
        assert_eq!(decode(&wrong), Err(E::InvalidOptionTag));
    }
    wrong.clone_from(&bytes);
    wrong[components..components + 32].fill(/*value*/ 0);
    assert_eq!(decode(&wrong), Err(E::Bundle(CellBundleError::EmptyDigest)));
    wrong.clone_from(&bytes);
    wrong[lineage..lineage + 32].fill(/*value*/ 99);
    assert_eq!(
        decode(&wrong),
        Err(E::Bundle(CellBundleError::WrongPredecessor))
    );
    wrong.clone_from(&bytes);
    wrong[lineage + 32..lineage + 64].fill(/*value*/ 0);
    assert_eq!(decode(&wrong), Err(E::Bundle(CellBundleError::EmptyDigest)));
}
