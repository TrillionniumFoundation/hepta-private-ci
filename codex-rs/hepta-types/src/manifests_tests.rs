use super::*;

pub(super) fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid fixture ID")
}

pub(super) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

#[test]
fn random_stream_manifest_binds_every_semantic_field() {
    let value = RandomStreamManifestV1::new(
        id("random-manifest-1"),
        digest("root-seed"),
        "utility.ndu",
        id("episode-1"),
        id("decision-1"),
        id("stream-1"),
        /*counter_start*/ 10,
        /*counter_end_exclusive*/ 20,
        "chacha20-counter",
        "1.0.0",
    )
    .expect("random manifest");
    let base = value.semantic_digest().expect("digest");
    let changed = RandomStreamManifestV1::new(
        id("random-manifest-1"),
        digest("root-seed"),
        "utility.ndu",
        id("episode-1"),
        id("decision-1"),
        id("stream-1"),
        /*counter_start*/ 10,
        /*counter_end_exclusive*/ 21,
        "chacha20-counter",
        "1.0.0",
    )
    .expect("changed manifest");
    assert_ne!(base, changed.semantic_digest().expect("changed digest"));
    assert_eq!(value.counter_start(), 10);
    assert_eq!(value.counter_end_exclusive(), 20);
}

#[test]
fn random_stream_manifest_rejects_zero_seed_invalid_range_and_enum_tokens() {
    assert!(matches!(
        RandomStreamManifestV1::new(
            id("manifest"),
            Digest32::ZERO,
            "utility.ndu",
            id("episode"),
            id("decision"),
            id("stream"),
            /*counter_start*/ 0,
            /*counter_end_exclusive*/ 1,
            "generator",
            "1",
        ),
        Err(ManifestContractErrorV1::EmptyDigest("root_seed_digest"))
    ));
    assert!(matches!(
        RandomStreamManifestV1::new(
            id("manifest"),
            digest("seed"),
            "utility.ndu",
            id("episode"),
            id("decision"),
            id("stream"),
            /*counter_start*/ 5,
            /*counter_end_exclusive*/ 5,
            "generator",
            "1",
        ),
        Err(ManifestContractErrorV1::InvalidCounterRange)
    ));
    assert!(matches!(
        RandomStreamManifestV1::new(
            id("manifest"),
            digest("seed"),
            "Utility NDU",
            id("episode"),
            id("decision"),
            id("stream"),
            /*counter_start*/ 0,
            /*counter_end_exclusive*/ 1,
            "generator",
            "1",
        ),
        Err(ManifestContractErrorV1::InvalidEnum("algorithm_namespace"))
    ));
}

#[test]
fn random_stream_enum_bounds_reject_large_borrowed_tokens_and_preserve_the_boundary() {
    let construct = |namespace: &str, generator: &str| {
        RandomStreamManifestV1::new(
            id("manifest"),
            digest("seed"),
            namespace,
            id("episode"),
            id("decision"),
            id("stream"),
            /*counter_start*/ 0,
            /*counter_end_exclusive*/ 1,
            generator,
            "1",
        )
    };
    let boundary = "a".repeat(MAX_MANIFEST_ENUM_BYTES_V1);
    let accepted = construct(&boundary, &boundary).expect("maximum-size enum tokens");
    assert_eq!(
        (accepted.algorithm_namespace(), accepted.generator_id()),
        (boundary.as_str(), boundary.as_str())
    );
    accepted
        .semantic_digest()
        .expect("bounded tokens remain hashable");

    let large = "a".repeat(MAX_MANIFEST_ENUM_BYTES_V1 * 1024);
    for token in [large.clone(), format!("{large}?a")] {
        assert_eq!(
            construct(&token, "generator"),
            Err(ManifestContractErrorV1::InvalidEnum("algorithm_namespace"))
        );
        assert_eq!(
            construct("utility.ndu", &token),
            Err(ManifestContractErrorV1::InvalidEnum("generator_id"))
        );
    }
}

#[test]
fn utc_timestamp_is_strict_bounded_and_chronological() {
    let leap = UtcTimestampV1::new("2028-02-29T23:59:59.1Z").expect("leap timestamp");
    let later = UtcTimestampV1::new("2028-03-01T00:00:00Z").expect("later timestamp");
    assert!(leap.is_before(&later));
    for invalid in [
        "2027-02-29T00:00:00Z",
        "2026-01-01t00:00:00Z",
        "2026-01-01T00:00:00+00:00",
        "2026-01-01T24:00:00Z",
        "2026-01-01T00:00:00.1234567Z",
    ] {
        assert!(UtcTimestampV1::new(invalid).is_err(), "accepted {invalid}");
    }
}
