use std::collections::BTreeMap;
use std::fs;
use std::mem::discriminant;
use std::path::Path;
use std::path::PathBuf;

use pretty_assertions::assert_eq;

use super::ArtifactOwnerHostError;
use super::ArtifactOwnerTrustV1;
use super::LearningArtifactOwnerHost;
use super::SignedArtifactWriterLeaseV1;
use super::tests::lease;
use super::tests::signer;
use super::tests::trust;
use super::tests::withdrawal_scope;
use crate::test_support::FixtureError;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;

fn directory_snapshot(root: &Path) -> BTreeMap<PathBuf, Option<Vec<u8>>> {
    let mut snapshot = BTreeMap::new();
    let mut pending = vec![root.to_path_buf()];
    while let Some(directory) = pending.pop() {
        for entry in fs::read_dir(directory).fixture("read fixture directory") {
            let entry = entry.fixture("read fixture entry");
            let path = entry.path();
            let relative = path
                .strip_prefix(root)
                .fixture("fixture entry remains below its root")
                .to_path_buf();
            let kind = entry.file_type().fixture("read fixture entry type");
            let contents = if kind.is_dir() {
                pending.push(path);
                None
            } else {
                assert!(
                    kind.is_file(),
                    "fixture must contain only directories and files"
                );
                Some(fs::read(path).fixture("read fixture file"))
            };
            snapshot.insert(relative, contents);
        }
    }
    snapshot
}

fn assert_missing_root_unchanged(
    trust: ArtifactOwnerTrustV1,
    lease: SignedArtifactWriterLeaseV1,
    now: u64,
    expected: ArtifactOwnerHostError,
) {
    let directory = artifact_test_dir();
    let before = directory_snapshot(directory.path());
    let missing_parent = directory.path().join("missing-parent");
    let root = missing_parent.join("nested").join("owner");
    let error = LearningArtifactOwnerHost::open(&root, trust, lease, now)
        .fixture_error("invalid credentials must reject owner opening");

    assert_eq!(discriminant(&error), discriminant(&expected));
    assert_eq!(directory_snapshot(directory.path()), before);
    assert!(
        !missing_parent
            .try_exists()
            .fixture("observe rejected owner's parent")
    );
    assert!(!root.try_exists().fixture("observe rejected owner's root"));
}

#[test]
fn invalid_trust_does_not_create_owner_root_or_parents() {
    let key = signer();
    let scope_digest = withdrawal_scope().digest();
    let mut invalid_trust = trust(&key, scope_digest);
    invalid_trust.writer_signers.clear();

    assert_missing_root_unchanged(
        invalid_trust,
        lease(&key, scope_digest),
        /*now*/ 20,
        ArtifactOwnerHostError::InvalidTrust,
    );
}

#[test]
fn invalid_lease_signature_does_not_create_owner_root_or_parents() {
    let key = signer();
    let scope_digest = withdrawal_scope().digest();
    let mut invalid_lease = lease(&key, scope_digest);
    invalid_lease.signature[0] ^= 1;

    assert_missing_root_unchanged(
        trust(&key, scope_digest),
        invalid_lease,
        /*now*/ 20,
        ArtifactOwnerHostError::InvalidSignature,
    );
}

#[test]
fn outside_lease_window_does_not_create_owner_root_or_parents() {
    let key = signer();
    let scope_digest = withdrawal_scope().digest();
    let writer_lease = lease(&key, scope_digest);

    for now in [writer_lease.issued_at - 1, writer_lease.expires_at + 1] {
        assert_missing_root_unchanged(
            trust(&key, scope_digest),
            writer_lease.clone(),
            now,
            ArtifactOwnerHostError::WriterLeaseContext,
        );
    }
}

#[test]
fn invalid_credentials_preserve_existing_directory_entries_and_markers() {
    let directory = artifact_test_dir();
    let root = directory.path().join("owner");
    let nested = root.join("keep").join("nested");
    fs::create_dir_all(&nested).fixture("create existing fixture tree");
    fs::write(directory.path().join("parent.marker"), b"parent bytes")
        .fixture("write parent marker");
    fs::write(root.join("owner.marker"), b"owner bytes").fixture("write owner marker");
    fs::write(nested.join("nested.marker"), b"nested bytes").fixture("write nested marker");
    let before = directory_snapshot(directory.path());

    let key = signer();
    let scope_digest = withdrawal_scope().digest();
    let valid_trust = trust(&key, scope_digest);
    let valid_lease = lease(&key, scope_digest);
    let mut invalid_trust = valid_trust.clone();
    invalid_trust.writer_signers.clear();
    let mut invalid_signature = valid_lease.clone();
    invalid_signature.signature[0] ^= 1;
    let before_issued = valid_lease.issued_at - 1;
    let after_expiry = valid_lease.expires_at + 1;
    let cases = [
        (
            invalid_trust,
            valid_lease.clone(),
            20,
            ArtifactOwnerHostError::InvalidTrust,
        ),
        (
            valid_trust.clone(),
            invalid_signature,
            20,
            ArtifactOwnerHostError::InvalidSignature,
        ),
        (
            valid_trust.clone(),
            valid_lease.clone(),
            before_issued,
            ArtifactOwnerHostError::WriterLeaseContext,
        ),
        (
            valid_trust,
            valid_lease,
            after_expiry,
            ArtifactOwnerHostError::WriterLeaseContext,
        ),
    ];
    for (trust, lease, now, expected) in cases {
        let error = LearningArtifactOwnerHost::open(&root, trust, lease, now)
            .fixture_error("invalid credentials must preserve the existing tree");
        assert_eq!(discriminant(&error), discriminant(&expected));
        assert_eq!(directory_snapshot(directory.path()), before);
    }
}
