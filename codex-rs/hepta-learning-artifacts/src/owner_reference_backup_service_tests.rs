use std::fs;
use std::path::Path;

use codex_hepta_types::AuthorityPosture;

use super::configuration;
use super::id;
use super::publish_request;
use crate::FsOwnerDurableStoreV1;
use crate::HostDurabilityError;
use crate::LearningArtifactOwnerService;
use crate::OwnerDurableStoreV1;
use crate::backup_owner_root_v1;
use crate::durable_write_new_v1;
use crate::migrate_owner_root_v1;
use crate::restore_owner_root_v1;
use crate::test_support::artifact_test_dir;

type TestResult = Result<(), Box<dyn std::error::Error>>;

#[test]
fn backup_roundtrip_restores_current_without_granting_authority() -> TestResult {
    let directory = artifact_test_dir();
    let mut config = configuration(&directory);
    let mut owner = LearningArtifactOwnerService::open(config.clone())?;
    let request = publish_request(&owner);
    let published = owner.publish(request.clone())?;
    migrate_owner_root_v1(&mut owner)?;
    let copies = artifact_test_dir();
    let base = fs::canonicalize(copies.path())?;
    let backup_root = base.join("backups");
    let receipt = backup_owner_root_v1(&mut owner, &backup_root, id("roundtrip"))?;
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    assert!(LearningArtifactOwnerService::open(config.clone()).is_err());
    assert_eq!(
        backup_owner_root_v1(&mut owner, &backup_root, id("roundtrip"))?,
        receipt
    );
    let target = base.join("restored");
    assert_eq!(
        restore_owner_root_v1(backup_root.join("roundtrip"), &target)?,
        receipt
    );
    config.root = target.clone();
    config.required_current_head = Some(request.signed_current_head.clone());
    config.now = 21;
    let restored = LearningArtifactOwnerService::open(config)?;
    assert_eq!(
        restored.registry().snapshot().head_digest,
        published.registry_head_digest
    );
    assert_eq!(
        restored.acknowledged_publication_receipt(&request)?,
        Some(published)
    );
    assert!(restored.status(/*now*/ 21).ready);
    assert_eq!(
        fs::read(target.join("host/schema-v1"))?,
        b"HEPTA-LEARNING-ARTIFACTD-SCHEMA-V1\nversion=1\n"
    );
    assert!(
        target
            .join("host/restore-receipts")
            .join(format!("{}.receipt", receipt.manifest_digest))
            .is_file()
    );
    Ok(())
}

#[test]
fn backup_reuse_requires_current_source_bytes() -> TestResult {
    let directory = artifact_test_dir();
    let mut owner = LearningArtifactOwnerService::open(configuration(&directory))?;
    let copies = artifact_test_dir();
    let backup_root = fs::canonicalize(copies.path())?.join("backups");
    let first = backup_owner_root_v1(&mut owner, &backup_root, id("snapshot"))?;
    let store = FsOwnerDurableStoreV1::from_owner(&owner)?;
    store.write_new(Path::new("host/later-evidence"), b"new immutable evidence")?;
    assert!(backup_owner_root_v1(&mut owner, &backup_root, id("snapshot")).is_err());
    assert_eq!(first.authority, AuthorityPosture::DENY_ALL);
    Ok(())
}

#[test]
fn backup_restore_rejects_existing_empty_target() -> TestResult {
    let directory = artifact_test_dir();
    let mut owner = LearningArtifactOwnerService::open(configuration(&directory))?;
    let copies = artifact_test_dir();
    let base = fs::canonicalize(copies.path())?;
    backup_owner_root_v1(&mut owner, base.join("backups"), id("snapshot"))?;
    let target = base.join("existing");
    fs::create_dir(&target)?;
    assert!(matches!(
        restore_owner_root_v1(base.join("backups/snapshot"), &target),
        Err(crate::ArtifactOwnerReconciliationError::Durability(
            HostDurabilityError::ExistingTarget
        ))
    ));
    assert_eq!(fs::read_dir(target)?.count(), 0);
    Ok(())
}

#[test]
fn backup_rejects_unlisted_and_changed_archive_bytes() -> TestResult {
    let directory = artifact_test_dir();
    let mut owner = LearningArtifactOwnerService::open(configuration(&directory))?;
    migrate_owner_root_v1(&mut owner)?;
    let copies = artifact_test_dir();
    let base = fs::canonicalize(copies.path())?;
    backup_owner_root_v1(&mut owner, base.join("backups"), id("snapshot"))?;
    let backup = base.join("backups/snapshot");
    let extra = backup.join("unlisted");
    durable_write_new_v1(&extra, b"not in manifest")?;
    let first_target = base.join("unlisted-target");
    assert!(restore_owner_root_v1(&backup, &first_target).is_err());
    assert!(!first_target.exists());
    fs::remove_file(extra)?;
    fs::write(backup.join("host/schema-v1"), b"changed snapshot")?;
    let second_target = base.join("changed-target");
    assert!(restore_owner_root_v1(&backup, &second_target).is_err());
    assert!(!second_target.exists());
    Ok(())
}

#[test]
fn backup_schema_annotation_keeps_unknown_marker() -> TestResult {
    let directory = artifact_test_dir();
    let mut owner = LearningArtifactOwnerService::open(configuration(&directory))?;
    migrate_owner_root_v1(&mut owner)?;
    migrate_owner_root_v1(&mut owner)?;
    let marker = directory.path().join("host/schema-v1");
    fs::write(&marker, b"unknown")?;
    assert!(migrate_owner_root_v1(&mut owner).is_err());
    assert_eq!(fs::read(marker)?, b"unknown");
    Ok(())
}
