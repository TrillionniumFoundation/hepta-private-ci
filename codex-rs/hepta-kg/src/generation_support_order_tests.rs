use std::collections::BTreeSet;

use pretty_assertions::assert_eq;

use super::KnowledgeGenerationErrorV2;
use super::KnowledgeSupportV2;
use super::MAX_SUPPORTS_PER_RELATION_V2;
use super::canonicalize_supports;
use codex_hepta_types::Digest32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;

// Exact frozen BTreeSet implementation, with only the test-local name changed.
// This remains independent of the adjacent-identity implementation under test.
fn original_canonicalize_supports(
    supports: &mut [KnowledgeSupportV2],
) -> Result<(), KnowledgeGenerationErrorV2> {
    if supports.len() > MAX_SUPPORTS_PER_RELATION_V2 {
        return Err(KnowledgeGenerationErrorV2::SupportLimitExceeded);
    }
    supports.sort();
    let mut identities = BTreeSet::new();
    for support in supports.iter() {
        support.validate()?;
        let identity = (support.source_id.clone(), support.source_revision);
        if !identities.insert(identity) {
            return Err(KnowledgeGenerationErrorV2::DuplicateSupport);
        }
    }
    Ok(())
}

fn support(source: &str, revision: u64) -> KnowledgeSupportV2 {
    KnowledgeSupportV2 {
        source_id: StableId::new(source).expect("stable source"),
        source_revision: Revision::new(revision).expect("revision"),
        source_fact_digest: Digest32::from_array(/*value*/ [1; 32]),
        validity_digest: Digest32::from_array(/*value*/ [2; 32]),
        valid_from_unix_seconds: Some(0),
        valid_to_unix_seconds: Some(10),
        tombstoned: false,
    }
}

#[test]
fn sorted_support_identity_prefix_matches_original_all_field_ties_and_errors() {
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
                let mut actual = vec![first.clone(), second.clone(), third.clone()];
                let mut expected = actual.clone();
                let actual_result = canonicalize_supports(&mut actual);
                let expected_result = original_canonicalize_supports(&mut expected);
                assert_eq!((&actual, &actual_result), (&expected, &expected_result));
                assert_eq!(
                    actual_result.as_ref().err().map(ToString::to_string),
                    expected_result.as_ref().err().map(ToString::to_string),
                );
            }
        }
    }
}

#[test]
fn support_validation_and_duplicate_error_priority_remains_per_sorted_item() {
    let first = support("source:a", /*revision*/ 1);
    let mut invalid_duplicate = first.clone();
    invalid_duplicate.valid_from_unix_seconds = Some(1);
    invalid_duplicate.valid_to_unix_seconds = Some(0);
    let mut invalid_later = support("source:z", /*revision*/ 1);
    invalid_later.source_fact_digest = Digest32::ZERO;

    for (mut values, expected) in [
        (
            vec![invalid_duplicate, first.clone()],
            KnowledgeGenerationErrorV2::InvalidValidityWindow,
        ),
        (
            vec![invalid_later, first.clone(), first],
            KnowledgeGenerationErrorV2::DuplicateSupport,
        ),
    ] {
        let mut original = values.clone();
        assert_eq!(
            original_canonicalize_supports(&mut original),
            Err(expected.clone())
        );
        assert_eq!(canonicalize_supports(&mut values), Err(expected));
        assert_eq!(values, original);
    }
}
