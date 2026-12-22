use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::os::unix::fs::symlink;
use std::path::Path;
use std::sync::Arc;

use pretty_assertions::assert_eq;

use super::FsOwnerDurableStoreV1;
use super::LearningArtifactOwnerService;
use super::LearningArtifactOwnerServiceError;
use super::OwnerDurableStoreV1;
use super::OwnerJournalError;
use super::request_store::MAX_OWNER_RECORD_BYTES;
use super::tests::configuration;
use crate::ArtifactOwnerHostError;
use crate::HostDurabilityError;
use crate::test_support::FixtureValue;
use crate::test_support::private_artifact_test_dir;

#[test]
fn journal_retains_the_actual_owner_fence_until_the_last_holder_drops() {
    let directory = private_artifact_test_dir();
    let config = configuration(&directory);
    let owner = LearningArtifactOwnerService::open(config.clone()).fixture("owner");
    let store = Arc::new(FsOwnerDurableStoreV1::from_owner(&owner).fixture("store"));
    let retained = Arc::clone(&store);
    drop(store);
    drop(owner);
    assert!(matches!(
        LearningArtifactOwnerService::open(config.clone()),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::WriterFenceBusy
        ))
    ));
    drop(retained);
    let owner = LearningArtifactOwnerService::open(config.clone()).fixture("last fence released");
    let store = FsOwnerDurableStoreV1::from_owner(&owner).fixture("second store");
    drop(store);
    assert!(matches!(
        LearningArtifactOwnerService::open(config.clone()),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::WriterFenceBusy
        ))
    ));
    drop(owner);
    LearningArtifactOwnerService::open(config).fixture("owner drops last");
}

#[test]
fn journal_store_preserves_create_only_bytes_and_bounds_actual_reads() {
    let directory = private_artifact_test_dir();
    let owner = LearningArtifactOwnerService::open(configuration(&directory)).fixture("owner");
    let store = FsOwnerDurableStoreV1::from_owner(&owner).fixture("store");
    let path = Path::new("host/requests/request.prepared");
    store
        .write_new(path, b"prepared")
        .fixture("initial durable write");
    assert!(matches!(
        store.write_new(path, b"replacement"),
        Err(OwnerJournalError::Durability(
            HostDurabilityError::ExistingTarget
        ))
    ));
    assert_eq!(
        store
            .read_optional(path, /*maximum_bytes*/ 8)
            .fixture("bounded read"),
        Some(b"prepared".to_vec())
    );
    assert!(store.read_optional(path, /*maximum_bytes*/ 7).is_err());
    assert!(
        store
            .read_optional(path, MAX_OWNER_RECORD_BYTES + 1)
            .is_err()
    );
    assert_eq!(
        store
            .read_optional(
                Path::new("host/results/missing.result"),
                /*maximum_bytes*/ 8
            )
            .fixture("absent final record"),
        None
    );
}

#[test]
fn journal_store_rejects_foreign_namespaces_and_nonregular_records() {
    let directory = private_artifact_test_dir();
    let owner = LearningArtifactOwnerService::open(configuration(&directory)).fixture("owner");
    let store = FsOwnerDurableStoreV1::from_owner(&owner).fixture("store");
    for path in ["payloads/new", "host/../payloads/new", "/host/requests/new"] {
        assert!(matches!(
            store.write_new(Path::new(path), b"bytes"),
            Err(OwnerJournalError::InvalidPath)
        ));
    }
    let original = Path::new("host/requests/original");
    store.write_new(original, b"bytes").fixture("original");
    symlink("original", directory.path().join("host/requests/symlink")).fixture("symlink");
    assert!(
        store
            .read_optional(Path::new("host/requests/symlink"), /*maximum_bytes*/ 5)
            .is_err()
    );
    fs::hard_link(
        directory.path().join(original),
        directory.path().join("host/requests/alias"),
    )
    .fixture("hard link");
    assert!(store.read_optional(original, /*maximum_bytes*/ 5).is_err());
    assert_eq!(
        fs::read(directory.path().join(original)).fixture("unchanged"),
        b"bytes"
    );
    assert!(!directory.path().join("payloads/new").exists());
}

#[test]
fn journal_store_requires_a_private_root_before_creating_host_directories() {
    let directory = private_artifact_test_dir();
    let owner = LearningArtifactOwnerService::open(configuration(&directory)).fixture("owner");
    fs::set_permissions(directory.path(), fs::Permissions::from_mode(/*mode*/ 0o755))
        .fixture("nonprivate root");
    assert!(FsOwnerDurableStoreV1::from_owner(&owner).is_err());
    assert!(!directory.path().join("host").exists());
    fs::set_permissions(directory.path(), fs::Permissions::from_mode(/*mode*/ 0o700))
        .fixture("restore private root");
    let store = FsOwnerDurableStoreV1::from_owner(&owner).fixture("private store");
    assert_eq!(store.binding().trust_digest(), owner.trust_digest());
    assert_eq!(store.binding().storage_binding(), owner.storage_binding);
    let canonical_root = fs::canonicalize(directory.path()).fixture("canonical test root");
    assert_eq!(store.root(), canonical_root.as_path());
}
