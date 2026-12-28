//! Exact-file and stale-CURRENT boundaries using the existing synthetic owner.

use std::io::Seek;

#[cfg(unix)]
use std::os::unix::fs::MetadataExt;
#[cfg(unix)]
use std::os::unix::fs::OpenOptionsExt;

use pretty_assertions::assert_eq;

use super::*;

struct SnapshotFixture {
    directory: tempfile::TempDir,
    owner: LearningArtifactOwnerHost,
    withdrawals: DatasetWithdrawalRegistry,
    registry: ArtifactRegistry,
    head: SignedCurrentArtifactHeadV1,
}

impl SnapshotFixture {
    fn new() -> Self {
        let directory = artifact_test_dir();
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(withdrawal_scope());
        let scope = withdrawals.scope_digest().fixture("scope");
        let key = signer();
        let owner = LearningArtifactOwnerHost::open(
            directory.path(),
            trust(&key, scope),
            lease(&key, scope),
            /*now*/ 20,
        )
        .fixture("existing sole owner");
        let mut registry = ArtifactRegistry::new();
        let head = publish_next(
            &owner,
            &withdrawals,
            &mut registry,
            "snapshot-candidate",
            /*generation*/ 1,
            /*now*/ 20,
        );
        Self {
            directory,
            owner,
            withdrawals,
            registry,
            head,
        }
    }

    fn reader(&self) -> ArtifactOwnerCurrentReaderV1 {
        ArtifactOwnerCurrentReaderV1::open_existing(
            self.directory.path(),
            trust(&signer(), self.withdrawals.scope_digest().fixture("scope")),
            self.head.clone(),
            /*now*/ 20,
        )
        .fixture("independently retained floor")
    }

    fn path(&self, receipt: RegistrySnapshotReceipt) -> PathBuf {
        self.directory.path().join("registries").join(format!(
            "{}-{}.snapshot",
            receipt.head_digest, receipt.file_digest
        ))
    }
}

#[test]
fn current_snapshot_keeps_exact_file_and_original_writer_fence() {
    let fixture = SnapshotFixture::new();
    let before = store_files(fixture.directory.path());
    let opened = fixture
        .reader()
        .current_registry_snapshot(/*now*/ 20)
        .fixture("reader snapshot");
    let owner_opened = fixture
        .owner
        .current_registry_snapshot(/*now*/ 20)
        .fixture("same owner snapshot");
    assert_eq!(opened.view().receipt(), owner_opened.view().receipt());
    let (view, mut file) = opened.into_parts();
    assert_eq!(file.stream_position().fixture("rewound position"), 0);
    let loaded = read_registry_snapshot(file, view.receipt()).fixture("ordinary snapshot reader");
    assert_eq!(loaded.snapshot(), view.registry().snapshot());
    assert_eq!(store_files(fixture.directory.path()), before);
    let scope = fixture.withdrawals.scope_digest().fixture("scope");
    assert!(matches!(
        LearningArtifactOwnerHost::open(
            fixture.directory.path(),
            trust(&signer(), scope),
            lease(&signer(), scope),
            /*now*/ 20,
        )
        .fixture_error("snapshot did not transfer the writer fence"),
        ArtifactOwnerHostError::WriterFenceBusy
    ));
    drop(fixture.owner);
    let reopened = LearningArtifactOwnerHost::open(
        fixture.directory.path(),
        trust(&signer(), scope),
        lease(&signer(), scope),
        /*now*/ 20,
    )
    .fixture("the retained snapshot owns no writer fence");
    assert_eq!(
        reopened
            .current_registry_view(/*now*/ 20)
            .fixture("original owner reopened")
            .receipt(),
        owner_opened.view().receipt()
    );
}

#[cfg(unix)]
#[test]
fn current_snapshot_does_not_reopen_a_replaced_path() {
    let fixture = SnapshotFixture::new();
    let reader = fixture.reader();
    let opened = reader
        .current_registry_snapshot(/*now*/ 20)
        .fixture("original opened snapshot");
    let path = fixture.path(opened.view().receipt());
    let located = fs::metadata(&path).fixture("original inode");
    let (view, file) = opened.into_parts();
    let retained = file.metadata().fixture("retained descriptor");
    assert_eq!(
        (retained.dev(), retained.ino()),
        (located.dev(), located.ino())
    );
    fs::rename(&path, path.with_extension("retained-original")).fixture("replace pathname");
    OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(/*mode*/ 0o600)
        .open(&path)
        .fixture("replacement file")
        .write_all(b"not the original snapshot")
        .fixture("replacement content");
    let loaded = read_registry_snapshot(file, view.receipt()).fixture("retained original file");
    assert_eq!(loaded.snapshot(), view.registry().snapshot());
    assert!(reader.current_registry_snapshot(/*now*/ 20).is_err());
}

#[test]
fn current_snapshot_file_is_rechecked_by_the_ordinary_loader() {
    let fixture = SnapshotFixture::new();
    let opened = fixture
        .reader()
        .current_registry_snapshot(/*now*/ 20)
        .fixture("observed snapshot");
    let path = fixture.path(opened.view().receipt());
    let (view, file) = opened.into_parts();
    OpenOptions::new()
        .write(true)
        .open(path)
        .fixture("change already opened file")
        .write_all(b"corrupt")
        .fixture("change bytes");
    assert!(read_registry_snapshot(file, view.receipt()).is_err());
}

#[test]
fn current_snapshot_follows_current_and_refuses_rollback_below_original_floor() {
    let mut fixture = SnapshotFixture::new();
    let reader = fixture.reader();
    let first = reader
        .current_registry_snapshot(/*now*/ 20)
        .fixture("initial snapshot");
    fixture.head = publish_next(
        &fixture.owner,
        &fixture.withdrawals,
        &mut fixture.registry,
        "next-snapshot-candidate",
        /*generation*/ 2,
        /*now*/ 20,
    );
    let next = reader
        .current_registry_snapshot(/*now*/ 20)
        .fixture("fresh advanced snapshot");
    assert_ne!(first.view().receipt(), next.view().receipt());
    assert_eq!(
        next.view().registry().snapshot(),
        fixture.registry.snapshot()
    );
    let anchored = fixture.reader();
    fs::remove_file(fixture.owner.signed_head_record_path(&fixture.head))
        .fixture("simulate old backup after floor was retained");
    assert!(matches!(
        anchored
            .current_registry_snapshot(/*now*/ 20)
            .fixture_error("old snapshot capability is no fallback"),
        ArtifactOwnerHostError::CurrentHeadRollback
    ));
}

#[test]
fn current_snapshot_refuses_expiry_and_missing_snapshot_without_old_fallback() {
    let fixture = SnapshotFixture::new();
    let reader = fixture.reader();
    let prior = reader
        .current_registry_snapshot(/*now*/ 20)
        .fixture("earlier observation");
    assert!(matches!(
        reader
            .current_registry_snapshot(/*now*/ 1_001)
            .fixture_error("expired CURRENT"),
        ArtifactOwnerHostError::CurrentHeadExpired
    ));
    let path = fixture.path(prior.view().receipt());
    drop(prior);
    fs::remove_file(path).fixture("missing current snapshot");
    assert!(reader.current_registry_snapshot(/*now*/ 20).is_err());
}
