#![cfg(unix)]

use std::fs;

use codex_hepta_types::Digest32;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::super::tests::lease;
use super::super::tests::trust;
use super::super::tests::withdrawal_scope;
use super::ArtifactOwnerHostError;
use super::LearningArtifactOwnerHost;
use super::MAX_DRAIN_RECORD_BYTES;
use crate::DatasetWithdrawalRegistry;
use crate::LearningArtifactOwnerService;
use crate::LearningArtifactOwnerServiceConfigV1;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;

fn configuration(directory: &tempfile::TempDir) -> LearningArtifactOwnerServiceConfigV1 {
    let key = SigningKey::from_bytes(&[9; 32]);
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(withdrawal_scope());
    let scope = withdrawals.scope_digest().fixture("scope");
    LearningArtifactOwnerServiceConfigV1 {
        root: directory.path().to_owned(),
        trust: trust(&key, scope),
        writer_lease: lease(&key, scope),
        required_current_head: None,
        withdrawal_registry: withdrawals,
        storage_binding: Digest32::of_bytes(b"drain-storage"),
        now: 20,
    }
}

fn open_host(config: &LearningArtifactOwnerServiceConfigV1) -> LearningArtifactOwnerHost {
    LearningArtifactOwnerHost::open(
        &config.root,
        config.trust.clone(),
        config.writer_lease.clone(),
        config.now,
    )
    .fixture("open fenced owner")
}

#[test]
fn restored_host_drain_is_idempotent_and_stops_current_service_on_reopen() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let host = open_host(&config);
    assert!(
        !host
            .has_durable_drain(config.storage_binding)
            .fixture("no drain")
    );
    host.persist_durable_drain(config.storage_binding)
        .fixture("persist host drain");
    let path = directory.path().join("writer/DRAIN.v1");
    let bytes = fs::read(&path).fixture("read host drain");
    assert!(
        host.has_durable_drain(config.storage_binding)
            .fixture("host drain")
    );
    host.persist_durable_drain(config.storage_binding)
        .fixture("retry host drain");
    assert_eq!(fs::read(&path).fixture("read retry"), bytes);
    let foreign = Digest32::of_bytes(b"foreign-storage");
    assert!(matches!(
        host.has_durable_drain(foreign),
        Err(ArtifactOwnerHostError::IdentityConflict)
    ));
    assert!(matches!(
        host.persist_durable_drain(foreign),
        Err(ArtifactOwnerHostError::IdentityConflict)
    ));
    assert_eq!(fs::read(&path).fixture("read rejected retry"), bytes);
    drop(host);

    let service = LearningArtifactOwnerService::open(config).fixture("reopen current service");
    assert!(service.durable_drain_requested());
    assert!(service.is_drained());
}

#[test]
fn restored_host_reconciles_current_service_drain_without_rewriting_it() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let mut service =
        LearningArtifactOwnerService::open(config.clone()).fixture("open current service");
    service
        .begin_drain_durable()
        .fixture("persist current drain");
    let path = directory.path().join("writer/DRAIN.v1");
    let bytes = fs::read(&path).fixture("read current drain");
    drop(service);

    let host = open_host(&config);
    assert!(
        host.has_durable_drain(config.storage_binding)
            .fixture("current drain")
    );
    host.persist_durable_drain(config.storage_binding)
        .fixture("reconcile exact current drain");
    assert_eq!(fs::read(&path).fixture("read reconciled drain"), bytes);
}

#[test]
fn restored_host_rejects_truncated_and_oversized_records_without_overwrite() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let host = open_host(&config);
    host.persist_durable_drain(config.storage_binding)
        .fixture("persist host drain");
    let path = directory.path().join("writer/DRAIN.v1");
    let bytes = fs::read(&path).fixture("read drain");
    let truncated = &bytes[..bytes.len() - 1];
    fs::write(&path, truncated).fixture("truncate fixture");
    assert!(matches!(
        host.has_durable_drain(config.storage_binding),
        Err(ArtifactOwnerHostError::IdentityConflict)
    ));
    assert!(matches!(
        host.persist_durable_drain(config.storage_binding),
        Err(ArtifactOwnerHostError::IdentityConflict)
    ));
    assert_eq!(fs::read(&path).fixture("read rejected record"), truncated);

    let oversized = vec![b'x'; MAX_DRAIN_RECORD_BYTES + 1];
    fs::write(&path, &oversized).fixture("oversize fixture");
    assert!(matches!(
        host.has_durable_drain(config.storage_binding),
        Err(ArtifactOwnerHostError::Capacity)
    ));
    assert!(host.persist_durable_drain(config.storage_binding).is_err());
    assert_eq!(fs::read(&path).fixture("read oversized record"), oversized);
}

#[test]
fn restored_host_rejects_symlinked_and_hardlinked_drain_records() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let host = open_host(&config);
    host.persist_durable_drain(config.storage_binding)
        .fixture("persist host drain");
    let path = directory.path().join("writer/DRAIN.v1");
    let moved = directory.path().join("writer/saved-drain");
    fs::rename(&path, &moved).fixture("move fixture");
    let bytes = fs::read(&moved).fixture("read saved fixture");
    std::os::unix::fs::symlink(&moved, &path).fixture("symlink fixture");
    assert!(host.has_durable_drain(config.storage_binding).is_err());
    assert!(host.persist_durable_drain(config.storage_binding).is_err());
    assert_eq!(fs::read(&moved).fixture("read symlink target"), bytes);
    fs::remove_file(&path).fixture("remove fixture symlink");
    fs::hard_link(&moved, &path).fixture("hardlink fixture");
    assert!(host.has_durable_drain(config.storage_binding).is_err());
    assert!(host.persist_durable_drain(config.storage_binding).is_err());
    assert_eq!(fs::read(&moved).fixture("read hardlink target"), bytes);
}
