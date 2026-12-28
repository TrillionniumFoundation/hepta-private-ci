use super::*;
use crate::profile_encoding_tests::fixture;

#[test]
fn native_profile_reply_rejects_every_changed_byte_and_preserves_source() {
    let profile = fixture(/*seed*/ 5);
    let digest = canonical_policy_profile_digest_v1(&profile)
        .unwrap_or_else(|error| panic!("profile fixture: {error}"));
    for operation in [Operation::Profile, Operation::Qualification(digest)] {
        let source = source_frame(&profile, operation);
        let before = source.clone();
        let mut output = vec![SENTINEL; OUTPUT_CAPACITY];
        let written =
            codex_utils_hia_native::intuition_profile_encoding(&source, &mut output, &mut [])
                .unwrap_or_else(|error| panic!("native fixture: {error}"));
        assert!(source == before);
        assert!(reply::admit(&profile, operation, &before, written, &output).is_some());
        let end = usize::try_from(written).unwrap_or_else(|_| panic!("bounded reply"));
        for index in 0..end {
            let mut changed = output.clone();
            changed[index] ^= 1;
            assert!(
                reply::admit(&profile, operation, &before, written, &changed).is_none(),
                "changed reply byte {index}",
            );
        }
        let mut tail = output.clone();
        tail[end] ^= 1;
        assert!(reply::admit(&profile, operation, &before, written, &tail).is_none());
    }
}

#[test]
fn coordinated_lengths_and_digest_permutations_cannot_replace_native_fields() {
    let profile = fixture(/*seed*/ 127);
    let digest = canonical_policy_profile_digest_v1(&profile)
        .unwrap_or_else(|error| panic!("profile fixture: {error}"));
    for operation in [Operation::Profile, Operation::Qualification(digest)] {
        let source = source_frame(&profile, operation);
        let mut output = vec![SENTINEL; OUTPUT_CAPACITY];
        let written =
            codex_utils_hia_native::intuition_profile_encoding(&source, &mut output, &mut [])
                .unwrap_or_else(|error| panic!("native fixture: {error}"));
        let end = usize::try_from(written).unwrap_or_else(|_| panic!("bounded reply"));
        let start = 64 + source.len();
        let payload_length = u64::try_from(end - start).unwrap_or_else(|_| panic!("payload"));
        let mut extra = output.clone();
        extra[24..32].copy_from_slice(&(payload_length + 1).to_le_bytes());
        extra[end] = 0;
        assert!(reply::admit(&profile, operation, &source, written + 1, &extra).is_none());
        let mut missing = output.clone();
        missing[24..32].copy_from_slice(&(payload_length - 1).to_le_bytes());
        missing[end - 1] = SENTINEL;
        assert!(reply::admit(&profile, operation, &source, written - 1, &missing).is_none());
        let first = match operation {
            Operation::Profile => {
                start
                    + b"hepta.intuition.canonical-policy-profile.v1\0".len()
                    + 4
                    + profile.profile_id.as_str().len()
            }
            Operation::Qualification(_) => {
                start + b"hepta.intuition.profile-qualification.v1\0".len() + 32
            }
        };
        let mut swapped = output.clone();
        let left = swapped[first..first + 32].to_vec();
        let right = swapped[first + 32..first + 64].to_vec();
        swapped[first..first + 32].copy_from_slice(&right);
        swapped[first + 32..first + 64].copy_from_slice(&left);
        assert!(reply::admit(&profile, operation, &source, written, &swapped).is_none());
        // A coordinated altered source echo and payload still fails against the
        // retained caller frame before any digest is returned.
        swapped[64 + 168..64 + 200].copy_from_slice(&right);
        assert!(reply::admit(&profile, operation, &source, written, &swapped).is_none());
    }
}
