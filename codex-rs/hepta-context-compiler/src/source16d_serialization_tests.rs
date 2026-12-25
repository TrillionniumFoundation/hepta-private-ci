use super::*;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("item identity")
}

fn valid_output() -> ContextSerializationOutputV2 {
    ContextSerializationOutputV2::new(
        b"Fabc".to_vec(),
        vec![
            ContextSerializationSegmentV2 {
                kind: ContextSerializationSegmentKindV2::Framing,
                item_id: None,
                role: None,
                start_offset: 0,
                end_offset: 1,
                bytes_digest: Digest32::of_bytes(b"F"),
            },
            ContextSerializationSegmentV2 {
                kind: ContextSerializationSegmentKindV2::Item,
                item_id: Some(id("item")),
                role: Some(ContextRoleV2::TrustedInstruction),
                start_offset: 1,
                end_offset: 4,
                bytes_digest: Digest32::of_bytes(b"abc"),
            },
        ],
    )
    .expect("complete actual-byte map")
}

#[test]
fn segment_map_rejects_gaps_overlap_wrong_digest_and_framing_metadata() {
    let valid = valid_output();
    for mutation in 0..4 {
        let mut segments = valid.segments().to_vec();
        match mutation {
            0 => segments[1].start_offset = 2,
            1 => segments[1].start_offset = 0,
            2 => segments[1].bytes_digest = Digest32::of_bytes(b"other"),
            3 => segments[0].item_id = Some(id("unowned")),
            _ => unreachable!(),
        }
        assert_eq!(
            ContextSerializationOutputV2::new(valid.payload().to_vec(), segments),
            Err(ContextCompilerV2Error::SerializationMismatch)
        );
    }
}

#[test]
fn segment_map_rejects_partial_cover_and_duplicate_item_identity() {
    let valid = valid_output();
    assert_eq!(
        ContextSerializationOutputV2::new(
            valid.payload().to_vec(),
            vec![valid.segments()[0].clone()],
        ),
        Err(ContextCompilerV2Error::SerializationMismatch)
    );
    let mut segments = valid.segments().to_vec();
    segments.push(ContextSerializationSegmentV2 {
        kind: ContextSerializationSegmentKindV2::Item,
        item_id: Some(id("item")),
        role: Some(ContextRoleV2::TrustedInstruction),
        start_offset: 4,
        end_offset: 5,
        bytes_digest: Digest32::of_bytes(b"x"),
    });
    assert_eq!(
        ContextSerializationOutputV2::new(b"Fabcx".to_vec(), segments),
        Err(ContextCompilerV2Error::SerializationMismatch)
    );
}

#[test]
fn structurally_valid_map_must_match_actual_realization_identity_role_and_bytes() {
    let output = valid_output();
    let item = ContextRealizedItemV2 {
        item_id: id("item"),
        role: ContextRoleV2::TrustedInstruction,
        content: b"abc".to_vec(),
    };
    output
        .validate_for_items(std::slice::from_ref(&item))
        .expect("exact realized item");
    for mutation in 0..3 {
        let mut wrong = item.clone();
        match mutation {
            0 => wrong.item_id = id("other"),
            1 => wrong.role = ContextRoleV2::Schema,
            2 => wrong.content = b"abd".to_vec(),
            _ => unreachable!(),
        }
        assert_eq!(
            output.validate_for_items(&[wrong]),
            Err(ContextCompilerV2Error::SerializationMismatch)
        );
    }
    assert_eq!(
        output.validate_for_items(&[]),
        Err(ContextCompilerV2Error::SerializationMismatch)
    );
    assert!(!format!("{output:?}").contains("abc"));
}
