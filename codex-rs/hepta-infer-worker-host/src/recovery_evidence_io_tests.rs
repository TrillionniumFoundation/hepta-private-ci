use std::fs::OpenOptions;
use std::io::Write;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;

use pretty_assertions::assert_eq;

use super::RecoveryEvidenceError;
use super::RecoveryEvidenceStore;
use super::assert_unknown_is_retained;
use super::receipt_path;
use super::support::Fixture;

#[tokio::test]
async fn actual_archive_open_error_blocks_the_actor_transition() {
    let fixture = Fixture::new().await;
    let store = RecoveryEvidenceStore::open(&fixture.archive).unwrap();
    // A directory at the evidence filename produces an actual OS open error.
    std::fs::create_dir(receipt_path(&fixture)).unwrap();
    let before = fixture
        .writer
        .metrics(fixture.now)
        .await
        .unwrap()
        .journal_bytes;
    assert!(matches!(
        store
            .reconcile(
                &fixture.reconciler,
                fixture.now,
                &fixture.keys,
                &fixture.bundle,
                &fixture.receipt(),
            )
            .await,
        Err(RecoveryEvidenceError::Io(_))
    ));
    assert_unknown_is_retained(&fixture).await;
    assert_eq!(
        fixture
            .writer
            .metrics(fixture.now)
            .await
            .unwrap()
            .journal_bytes,
        before
    );
    fixture.actor.shutdown().await.unwrap();
}

#[tokio::test]
async fn incomplete_existing_archive_is_preserved_and_never_admitted() {
    let fixture = Fixture::new().await;
    let store = RecoveryEvidenceStore::open(&fixture.archive).unwrap();
    let path = receipt_path(&fixture);
    let mut partial = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(/* mode */ 0o600)
        .open(&path)
        .unwrap();
    partial.write_all(b"incomplete signed evidence").unwrap();
    partial.sync_all().unwrap();
    assert!(matches!(
        store
            .reconcile(
                &fixture.reconciler,
                fixture.now,
                &fixture.keys,
                &fixture.bundle,
                &fixture.receipt(),
            )
            .await,
        Err(RecoveryEvidenceError::EvidenceConflict)
    ));
    assert_eq!(std::fs::read(&path).unwrap(), b"incomplete signed evidence");
    assert_unknown_is_retained(&fixture).await;
    fixture.actor.shutdown().await.unwrap();
}

#[tokio::test]
async fn symlink_or_hardlink_evidence_never_substitutes_for_a_private_file() {
    let fixture = Fixture::new().await;
    let store = RecoveryEvidenceStore::open(&fixture.archive).unwrap();
    let path = receipt_path(&fixture);
    let unrelated = fixture.archive.with_file_name("unrelated");
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(/* mode */ 0o600)
        .open(&unrelated)
        .unwrap();
    file.write_all(b"unrelated owner file").unwrap();
    file.sync_all().unwrap();

    std::os::unix::fs::symlink(&unrelated, &path).unwrap();
    assert!(matches!(
        store
            .reconcile(
                &fixture.reconciler,
                fixture.now,
                &fixture.keys,
                &fixture.bundle,
                &fixture.receipt(),
            )
            .await,
        Err(RecoveryEvidenceError::Io(_))
    ));
    std::fs::remove_file(&path).unwrap();
    std::fs::hard_link(&unrelated, &path).unwrap();
    assert!(matches!(
        store
            .reconcile(
                &fixture.reconciler,
                fixture.now,
                &fixture.keys,
                &fixture.bundle,
                &fixture.receipt(),
            )
            .await,
        Err(RecoveryEvidenceError::InvalidEvidence)
    ));
    assert_eq!(std::fs::read(&unrelated).unwrap(), b"unrelated owner file");
    assert_unknown_is_retained(&fixture).await;
    fixture.actor.shutdown().await.unwrap();
}

#[tokio::test]
async fn replaced_archive_directory_retains_the_unknown_record_and_original_files() {
    let fixture = Fixture::new().await;
    let store = RecoveryEvidenceStore::open(&fixture.archive).unwrap();
    let moved = fixture.archive.with_file_name("retained-evidence");
    std::fs::rename(&fixture.archive, &moved).unwrap();
    std::fs::create_dir(&fixture.archive).unwrap();
    std::fs::set_permissions(
        &fixture.archive,
        std::fs::Permissions::from_mode(/* mode */ 0o700),
    )
    .unwrap();
    assert!(matches!(
        store
            .reconcile(
                &fixture.reconciler,
                fixture.now,
                &fixture.keys,
                &fixture.bundle,
                &fixture.receipt(),
            )
            .await,
        Err(RecoveryEvidenceError::InvalidDirectory)
    ));
    assert_eq!(std::fs::read_dir(&moved).unwrap().count(), 0);
    assert_eq!(std::fs::read_dir(&fixture.archive).unwrap().count(), 0);
    assert_unknown_is_retained(&fixture).await;
    fixture.actor.shutdown().await.unwrap();
}

#[tokio::test]
async fn non_private_directory_cannot_become_recovery_evidence() {
    let fixture = Fixture::new().await;
    std::fs::create_dir(&fixture.archive).unwrap();
    std::fs::set_permissions(
        &fixture.archive,
        std::fs::Permissions::from_mode(/* mode */ 0o755),
    )
    .unwrap();
    assert!(matches!(
        RecoveryEvidenceStore::open(&fixture.archive),
        Err(RecoveryEvidenceError::InvalidDirectory)
    ));
    assert_unknown_is_retained(&fixture).await;
    fixture.actor.shutdown().await.unwrap();
}
