use super::super::tests::digest;
use super::super::tests::id;
use super::*;

fn external_manifest() -> ExternalSystemManifestV1 {
    ExternalSystemManifestV1::new(
        id("external-system-1"),
        ExternalSystemClassV1::DebianHost,
        digest("host"),
        digest("os"),
        digest("packages"),
        digest("services"),
        digest("filesystem"),
        digest("identities"),
        digest("network"),
        digest("secrets"),
        "2026-09-25T01:02:03.123456Z",
        digest("authorization"),
    )
    .expect("external manifest")
}

#[test]
fn external_system_manifest_rejects_unknown_classes_timestamps_and_zero_witnesses() {
    assert_eq!(
        ExternalSystemClassV1::from_id("container_host"),
        Err(ManifestContractErrorV1::InvalidEnum("system_class"))
    );
    assert!(matches!(
        ExternalSystemManifestV1::new(
            id("external"),
            ExternalSystemClassV1::PosixService,
            digest("host"),
            digest("os"),
            digest("packages"),
            digest("services"),
            digest("filesystem"),
            digest("identities"),
            digest("network"),
            digest("secrets"),
            "2026-02-30T00:00:00Z",
            digest("authorization"),
        ),
        Err(ManifestContractErrorV1::InvalidTimestamp("observed_at"))
    ));
    let mut value = external_manifest();
    value.authorization_witness = Digest32::ZERO;
    assert_eq!(
        value.validate(),
        Err(ManifestContractErrorV1::EmptyDigest(
            "authorization_witness"
        ))
    );
}

#[test]
fn external_system_manifest_digest_is_stable_and_binds_inventory() {
    let value = external_manifest();
    let first = value.semantic_digest().expect("digest");
    let second = value.semantic_digest().expect("digest");
    assert_eq!(first, second);
    let mut changed = value;
    changed.package_inventory_digest = digest("other packages");
    assert_ne!(first, changed.semantic_digest().expect("changed digest"));
}
