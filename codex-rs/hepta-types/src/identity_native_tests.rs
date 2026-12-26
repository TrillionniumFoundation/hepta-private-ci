use super::*;
use crate::identity::validate_id;
use crate::identity::validate_id_profile_raw_rust;

fn reply(profile: u64, status: u64, length: usize) -> [u8; 32] {
    let mut output = [0; 32];
    for (index, word) in [1, profile, status, length as u64].into_iter().enumerate() {
        output[index * 8..index * 8 + 8].copy_from_slice(&word.to_le_bytes());
    }
    output
}

#[test]
fn malformed_replies_are_boundary_errors() {
    let raw = "a";
    let profile = IdProfileV1::Stable;
    let valid = reply(/*profile*/ 0, /*status*/ 0, raw.len());
    for written in [0, 1, 31, 33, u32::MAX] {
        assert_eq!(
            decode_reply(raw, profile, written, &valid),
            Err(IdentityError::NativeBoundary)
        );
    }
    for index in [0, 8, 24] {
        let mut changed = valid;
        changed[index] ^= 1;
        assert_eq!(
            decode_reply(raw, profile, /*written*/ 32, &changed),
            Err(IdentityError::NativeBoundary)
        );
    }
    for status in [1, 2, 3, 5, 6, u64::MAX] {
        assert_eq!(
            decode_reply(
                raw,
                profile,
                /*written*/ 32,
                &reply(/*profile*/ 0, status, raw.len())
            ),
            Err(IdentityError::NativeBoundary)
        );
    }
    assert_eq!(
        decode_reply(
            "schema:A",
            IdProfileV1::Schema,
            /*written*/ 32,
            &reply(/*profile*/ 4, /*status*/ 4, "schema:A".len())
        ),
        Err(IdentityError::NativeBoundary)
    );
}

#[test]
fn native_reply_cannot_reorder_or_erase_bound_errors() {
    let oversized = format!("{}\0", "a".repeat(/*n*/ 128));
    for (raw, expected_status, expected_error) in [
        ("", 1, BoundedValueError::Empty),
        ("\0A::x", 3, BoundedValueError::Nul),
        (
            oversized.as_str(),
            2,
            BoundedValueError::TooLarge {
                actual: oversized.len(),
                maximum: 128,
            },
        ),
    ] {
        for status in 0..=6 {
            let actual = decode_reply(
                raw,
                IdProfileV1::Namespaced,
                /*written*/ 32,
                &reply(/*profile*/ 2, status, raw.len()),
            );
            if status == expected_status {
                assert_eq!(actual, Err(IdentityError::Bounded(expected_error)));
            } else {
                assert_eq!(actual, Err(IdentityError::NativeBoundary));
            }
        }
    }
}

#[test]
fn public_native_profiles_match_the_original_rust_decisions() {
    let profiles = [
        (IdProfileV1::Stable, ""),
        (IdProfileV1::Module, ""),
        (IdProfileV1::Namespaced, "module:"),
        (IdProfileV1::Execution, "execution:"),
        (IdProfileV1::Schema, "schema:"),
        (IdProfileV1::Normalization, "normalization:"),
        (IdProfileV1::Receipt, "receipt:"),
        (IdProfileV1::Artifact, "artifact:"),
    ];
    for (profile, prefix) in profiles {
        let check = |raw: &str| {
            let expected = validate_id_profile_raw_rust(raw, profile);
            let actual = validate_id(raw, profile).map(|id| assert_eq!(id.as_str(), raw));
            assert_eq!(actual, expected, "{profile:?}: {raw:?}");
        };
        for octet in 0_u8..=127 {
            let character = char::from(octet);
            for local in [
                format!("{character}a"),
                format!("a{character}b"),
                format!("a{character}"),
            ] {
                check(&format!("{prefix}{local}"));
            }
        }
        for local in [
            "",
            "a",
            "A",
            "a..b",
            ".a",
            "a.",
            "_a",
            "a_",
            "A:x",
            "A::x",
            "a:A",
            "a:b:c",
            "é",
            "中",
            "\0",
            "schema:a..b",
        ] {
            check(local);
            check(&format!("{prefix}{local}"));
        }
        for length in [0, 1, 127, 128, 129, 1024] {
            check(&"a".repeat(length));
            check(&format!("{prefix}{}", "a".repeat(length)));
            check(&format!("{}\0", "a".repeat(length)));
        }
    }
}
