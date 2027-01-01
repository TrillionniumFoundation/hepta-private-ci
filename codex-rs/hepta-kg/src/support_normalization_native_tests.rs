use std::collections::BTreeSet;

use codex_hepta_types::Digest32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use codex_utils_hia_native::KnowledgeSupportNormalizeAbiError;
use codex_utils_hia_native::knowledge_support_normalize;
use pretty_assertions::assert_eq;

use super::Action;
use super::HEADER_BYTES;
use super::KnowledgeGenerationErrorV2;
use super::KnowledgeSupportV2;
use super::MAX_SUPPORTS_PER_RELATION_V2;
use super::decode;
use super::encode;
use super::normalize;
use super::put;
use super::word;

// The frozen BTreeSet ordering and original cfg(not(hia-native)) predicates
// remain independent of both HIA modules, including in this native test build.
fn original(supports: &mut [KnowledgeSupportV2]) -> Result<(), KnowledgeGenerationErrorV2> {
    if supports.len() > MAX_SUPPORTS_PER_RELATION_V2 {
        return Err(KnowledgeGenerationErrorV2::SupportLimitExceeded);
    }
    supports.sort();
    let mut identities = BTreeSet::new();
    for support in supports.iter() {
        original_validate(support)?;
        let identity = (support.source_id.clone(), support.source_revision);
        if !identities.insert(identity) {
            return Err(KnowledgeGenerationErrorV2::DuplicateSupport);
        }
    }
    Ok(())
}

fn original_digest(name: &'static str, digest: Digest32) -> Result<(), KnowledgeGenerationErrorV2> {
    if digest.is_zero() {
        return Err(KnowledgeGenerationErrorV2::EmptyDigest(name));
    }
    Ok(())
}

fn original_validate(support: &KnowledgeSupportV2) -> Result<(), KnowledgeGenerationErrorV2> {
    original_digest("support_fact", support.source_fact_digest)?;
    original_digest("support_validity", support.validity_digest)?;
    if support
        .valid_from_unix_seconds
        .zip(support.valid_to_unix_seconds)
        .is_some_and(|(valid_from, valid_to)| valid_to <= valid_from)
    {
        return Err(KnowledgeGenerationErrorV2::InvalidValidityWindow);
    }
    Ok(())
}

fn support(id: &str, revision: u64) -> KnowledgeSupportV2 {
    KnowledgeSupportV2 {
        source_id: StableId::new(id).expect("valid source id"),
        source_revision: Revision::new(revision).expect("nonzero revision"),
        source_fact_digest: Digest32::from_array(/*value*/ [1; 32]),
        validity_digest: Digest32::from_array(/*value*/ [2; 32]),
        valid_from_unix_seconds: Some(0),
        valid_to_unix_seconds: Some(10),
        tombstoned: false,
    }
}

fn agrees_with_original(input: &[KnowledgeSupportV2]) {
    for action in [Action::KeepAll, Action::RemoveTombstones] {
        let mut expected = input.to_vec();
        let expected_result = original(&mut expected);
        if expected_result.is_ok() && matches!(action, Action::RemoveTombstones) {
            expected.retain(|support| !support.tombstoned);
        }
        let mut actual = input.to_vec();
        let actual_result = normalize(&mut actual, action);
        if let Ok(retained) = actual_result.as_ref() {
            assert!(*retained <= actual.len());
            actual.truncate(*retained);
        }
        assert_eq!(actual, expected);
        assert_eq!(
            actual_result.as_ref().err().map(ToString::to_string),
            expected_result.as_ref().err().map(ToString::to_string),
        );
        assert_eq!(actual_result.map(|_| ()), expected_result);
    }
}

fn raw_reply(input: &[KnowledgeSupportV2], action: Action) -> (Vec<u8>, Vec<u8>, u32) {
    let source = encode(input, action.word()).expect("typed request");
    let count = if input.len() <= MAX_SUPPORTS_PER_RELATION_V2 {
        input.len()
    } else {
        0
    };
    let mut output = vec![0xa5; HEADER_BYTES + count * 8];
    let mut workspace = vec![0x3c; count * 16];
    let written = knowledge_support_normalize(&source, &mut output, &mut workspace)
        .expect("native typed reply");
    (source, output, written)
}

#[test]
fn native_live_normalization_preserves_complete_original_error_population() {
    let base = support("source:a", /*revision*/ 1);
    let mut cases = vec![
        base.clone(),
        support("source:b", /*revision*/ 1),
        support("source:a", /*revision*/ 2),
    ];
    let changes: &[fn(&mut KnowledgeSupportV2)] = &[
        |value| value.source_fact_digest = Digest32::ZERO,
        |value| value.source_fact_digest = Digest32::from_array(/*value*/ [3; 32]),
        |value| value.validity_digest = Digest32::ZERO,
        |value| value.validity_digest = Digest32::from_array(/*value*/ [4; 32]),
        |value| value.valid_from_unix_seconds = None,
        |value| value.valid_to_unix_seconds = None,
        |value| value.valid_from_unix_seconds = Some(10),
        |value| value.tombstoned = true,
    ];
    for change in changes {
        let mut value = base.clone();
        change(&mut value);
        cases.push(value);
    }
    for first in &cases {
        for second in &cases {
            for third in &cases {
                agrees_with_original(&[first.clone(), second.clone(), third.clone()]);
            }
        }
    }
}

#[test]
fn native_order_uses_full_signed_options_unsigned_revisions_and_lexical_fields() {
    let options = [
        None,
        Some(i64::MIN),
        Some(-1),
        Some(0),
        Some(1),
        Some(i64::MAX),
    ];
    let mut fields = Vec::new();
    for from in options {
        for to in options {
            for tombstoned in [false, true] {
                let mut value = support("source:same", /*revision*/ u64::MAX);
                value.valid_from_unix_seconds = from;
                value.valid_to_unix_seconds = to;
                value.tombstoned = tombstoned;
                fields.push(value);
            }
        }
    }
    for pair in fields.windows(2) {
        agrees_with_original(&[pair[1].clone(), pair[0].clone()]);
    }
    fields.reverse();
    agrees_with_original(&fields);
    let mut ids = Vec::new();
    for id in [
        "a".to_string(),
        "a0".to_string(),
        "a".repeat(127),
        "a".repeat(128),
        "b".to_string(),
    ] {
        for revision in [1, 2, 256, 1_u64 << 63, u64::MAX] {
            ids.push(support(&id, revision));
        }
    }
    ids.reverse();
    agrees_with_original(&ids);
    let mut digests = Vec::new();
    for offset in 0..32 {
        for field in [0, 1] {
            let mut value = support("source:equal", /*revision*/ 1);
            let mut bytes = [0; 32];
            bytes[offset] = 1;
            if field == 0 {
                value.source_fact_digest = Digest32::from_array(bytes);
            } else {
                value.validity_digest = Digest32::from_array(bytes);
            }
            digests.push(value);
        }
    }
    digests.reverse();
    agrees_with_original(&digests);
}

#[test]
fn native_normalization_accepts_complete_fifty_thousand_row_extent() {
    let mut values = (0..MAX_SUPPORTS_PER_RELATION_V2)
        .map(|index| {
            let mut value = support(&format!("source:{index:05}"), /*revision*/ u64::MAX);
            value.valid_from_unix_seconds = Some(i64::MIN);
            value.valid_to_unix_seconds = Some(i64::MAX);
            value.tombstoned = index % 7 == 0;
            value
        })
        .collect::<Vec<_>>();
    values.reverse();
    let encoded = encode(&values, /*action*/ 1).expect("complete packet");
    assert_eq!(encoded.len(), 12_800_064);
    assert!(encoded.len() > 1024 * 1024);
    agrees_with_original(&values);
    values[0].source_fact_digest = Digest32::ZERO;
    agrees_with_original(&values);
}

#[test]
fn native_over_limit_preserves_unsorted_input_before_record_validation() {
    let mut values = vec![support("source:b", /*revision*/ 1); MAX_SUPPORTS_PER_RELATION_V2 + 1];
    values[0] = support("source:z", /*revision*/ 2);
    values[1] = support("source:a", /*revision*/ 1);
    values[1].source_fact_digest = Digest32::ZERO;
    let source = encode(&values, /*action*/ 2).expect("limit header");
    assert_eq!(source.len(), HEADER_BYTES);
    agrees_with_original(&values);
}

#[test]
fn native_equal_rows_retain_original_index_order_even_when_rejected() {
    let values = vec![support("source:equal", /*revision*/ 1); 17];
    for action in [Action::KeepAll, Action::RemoveTombstones] {
        let (source, output, written) = raw_reply(&values, action);
        assert_eq!(word(&output, /*offset*/ 24), 5);
        assert_eq!(word(&output, /*offset*/ 32), 1);
        assert_eq!(word(&output, /*offset*/ 40), 1);
        for index in 0..values.len() {
            assert_eq!(word(&output, HEADER_BYTES + index * 8), index as u64);
        }
        let reply =
            decode(&source, values.len(), written, &output).expect("complete rejected reply");
        assert_eq!(reply.retained, values.len());
    }
}

#[test]
fn decoder_rejects_every_incomplete_or_non_bijective_success_reply() {
    let values = ["e", "d", "c", "b", "a"].map(|id| support(id, /*revision*/ 1));
    let (source, output, written) = raw_reply(&values, Action::KeepAll);
    assert!(decode(&source, values.len(), written, &output).is_ok());
    let count = values.len() as u64;
    for (offset, value) in [
        (0, 2),
        (8, 2),
        (16, count + 1),
        (24, 1),
        (24, 6),
        (32, 0),
        (40, 0),
        (48, count - 1),
        (48, count + 1),
        (56, count - 1),
        (64, count),
        (64, word(&output, /*offset*/ 72)),
    ] {
        let mut malformed = output.clone();
        put(&mut malformed, offset, value);
        assert!(matches!(
            decode(&source, values.len(), written, &malformed),
            Err(KnowledgeGenerationErrorV2::NativeBoundary)
        ));
    }
    for actual_written in [0, written - 1, written + 1, u32::MAX] {
        assert!(matches!(
            decode(&source, values.len(), actual_written, &output),
            Err(KnowledgeGenerationErrorV2::NativeBoundary)
        ));
    }
    for length in [0, HEADER_BYTES - 1, output.len() - 1] {
        assert!(decode(&source, values.len(), length as u32, &output[..length]).is_err());
    }
    let mut extended = output.clone();
    extended.extend_from_slice(&0_u64.to_le_bytes());
    assert!(decode(&source, values.len(), extended.len() as u32, &extended).is_err());
    assert!(decode(&source[..HEADER_BYTES - 1], values.len(), written, &output).is_err());
}

#[test]
fn decoder_preserves_error_population_and_rejects_impossible_error_coordinates() {
    let mut values = ["c", "b", "a"].map(|id| support(id, /*revision*/ 1));
    values[1].source_fact_digest = Digest32::ZERO;
    let (source, output, written) = raw_reply(&values, Action::RemoveTombstones);
    assert_eq!(word(&output, /*offset*/ 24), 2);
    assert!(decode(&source, values.len(), written, &output).is_ok());
    for (offset, value) in [(32, 3), (32, 0), (40, 3), (40, 0), (48, 0), (56, 2)] {
        let mut malformed = output.clone();
        put(&mut malformed, offset, value);
        assert!(decode(&source, values.len(), written, &malformed).is_err());
    }
    let mut first_duplicate = output;
    put(&mut first_duplicate, /*offset*/ 24, /*value*/ 5);
    put(&mut first_duplicate, /*offset*/ 32, /*value*/ 2);
    put(&mut first_duplicate, /*offset*/ 40, /*value*/ 0);
    assert!(decode(&source, values.len(), written, &first_duplicate).is_err());
}

#[test]
fn native_frame_and_capacity_rejections_preserve_complete_buffers_and_priority() {
    let mut base = support("source:a", /*revision*/ 1);
    base.valid_from_unix_seconds = None;
    base.valid_to_unix_seconds = None;
    let source = encode(&[base], /*action*/ 1).expect("typed source");
    let mut cases = vec![(
        source.clone(),
        16,
        63,
        KnowledgeSupportNormalizeAbiError::InsufficientBuffer,
    )];
    for (offset, value) in [
        (0, 2),
        (16, 2),
        (24, 255),
        (32, 1),
        (64, 0),
        (64 + 136, 0),
        (64 + 208, 2),
        (64 + 216, 1),
        (64 + 240, 2),
        (64 + 248, 1),
    ] {
        let mut malformed = source.clone();
        put(&mut malformed, offset, value);
        cases.push((
            malformed,
            16,
            63,
            KnowledgeSupportNormalizeAbiError::InvalidRequest,
        ));
    }
    cases.push((
        source.clone(),
        15,
        63,
        KnowledgeSupportNormalizeAbiError::InvalidRequest,
    ));
    for (frame, workspace_len, output_len, expected) in cases {
        let before = frame.clone();
        let mut output = vec![0xa5; output_len];
        let mut workspace = vec![0x3c; workspace_len];
        assert_eq!(
            knowledge_support_normalize(&frame, &mut output, &mut workspace),
            Err(expected),
        );
        assert_eq!(frame, before);
        assert_eq!(output, vec![0xa5; output_len]);
        assert_eq!(workspace, vec![0x3c; workspace_len]);
    }
}
