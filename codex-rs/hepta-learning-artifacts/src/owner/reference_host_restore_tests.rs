use super::*;
use crate::DatasetWithdrawalNoticeV1;

fn append_withdrawal(frontier: &mut DatasetWithdrawalRegistry, name: &str) {
    frontier
        .append(DatasetWithdrawalNoticeV1 {
            notice_id: id(name),
            dataset_digest: digest(name),
            source_tombstone_digest: digest("source-tombstone"),
            authority_id: id("dataset-authority"),
            credential_chain_digest: digest("credential"),
            signing_key_digest: digest("fixture-key"),
            authority_epoch: 1,
            issued_at: 10,
        })
        .fixture("authenticated fixture withdrawal");
}

fn backup_fixture(directory: &TestDir) -> (LearningArtifactOwnerServiceConfigV1, PathBuf) {
    let config = service_config(directory);
    let mut service =
        LearningArtifactOwnerService::open_durable(config.clone()).fixture("durable source owner");
    let mut frontier = service.withdrawal_registry().clone();
    append_withdrawal(&mut frontier, "withdrawn-before-backup");
    service
        .install_withdrawal_frontier(frontier.clone())
        .fixture("persist real withdrawal floor");
    fs::write(config.root.join("a-first"), b"snapshot-member")
        .fixture("first sorted snapshot member");
    backup_owner_root_v1(&service, directory.0.join("backups"), id("snapshot"))
        .fixture("coherent snapshot");
    let mut config = config;
    config.withdrawal_registry = frontier;
    (config, directory.0.join("backups/snapshot"))
}

fn expect_restore_closed(config: &LearningArtifactOwnerServiceConfigV1) {
    assert!(matches!(
        LearningArtifactOwnerService::open(config.clone()),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::RestoreIncomplete
        ))
    ));
    assert!(matches!(
        LearningArtifactOwnerService::open_durable(config.clone()),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::RestoreIncomplete
        ))
    ));
}

#[test]
fn interrupted_restore_is_closed_at_each_actual_copy_boundary_for_both_open_entries() {
    let directory = TestDir::new();
    let (config, backup) = backup_fixture(&directory);
    for stop in ["intent", "manifest", "file", "verified"] {
        let target = directory.0.join(format!("partial-{stop}"));
        let mut visited = false;
        let result = crate::owner::restore_owner_root_with_test_boundary(
            &backup,
            &target,
            |phase, count| {
                if phase == stop && (phase != "file" || count == 1) {
                    visited = true;
                    return Err(ArtifactOwnerReconciliationError::Io(std::io::Error::other(
                        "injected interruption after real durable boundary",
                    )));
                }
                Ok(())
            },
        );
        assert!(visited, "actual copy boundary was not reached");
        assert!(result.is_err());
        assert!(target.join("RESTORE.intent").is_file());
        assert!(!target.join("RESTORE.complete").exists());
        if stop == "file" {
            assert_eq!(
                fs::read(target.join("a-first")).fixture("first actual copied member"),
                b"snapshot-member"
            );
            assert!(!target.join("writer/withdrawal-floor-v1").exists());
        }
        let mut reopen = config.clone();
        reopen.root = target.clone();
        expect_restore_closed(&reopen);
        fs::write(target.join("RESTORE.intent"), b"truncated")
            .fixture("uncertain partial intent bytes");
        expect_restore_closed(&reopen);
    }
}

#[test]
fn copied_snapshot_corruption_never_publishes_completion_or_admits_an_owner() {
    let directory = TestDir::new();
    let (mut config, backup) = backup_fixture(&directory);
    let target = directory.0.join("corrupt-copy");
    let mut corrupted = false;
    let result =
        crate::owner::restore_owner_root_with_test_boundary(&backup, &target, |phase, count| {
            if phase == "file" && count == 1 {
                fs::write(target.join("a-first"), b"mutated!-member")
                    .fixture("corrupt real copied bytes");
                corrupted = true;
            }
            Ok(())
        });
    assert!(corrupted);
    assert!(matches!(
        result,
        Err(ArtifactOwnerReconciliationError::CorruptBackup)
    ));
    assert!(!target.join("RESTORE.complete").exists());
    config.root = target;
    expect_restore_closed(&config);
}

#[test]
fn completed_restore_binds_original_floor_and_allows_only_its_legitimate_extension() {
    let directory = TestDir::new();
    let (mut config, backup) = backup_fixture(&directory);
    let target = directory.0.join("complete-restore");
    let mut reached_completion = false;
    let result =
        crate::owner::restore_owner_root_with_test_boundary(&backup, &target, |phase, _| {
            if phase == "complete" {
                reached_completion = true;
                return Err(ArtifactOwnerReconciliationError::Io(std::io::Error::other(
                    "lost response after durable completion",
                )));
            }
            Ok(())
        });
    assert!(reached_completion);
    assert!(result.is_err());
    assert!(target.join("RESTORE.complete").is_file());
    config.root = target.clone();
    let mut stale = config.clone();
    stale.withdrawal_registry = DatasetWithdrawalRegistry::new_scoped(scope());
    assert!(LearningArtifactOwnerService::open(stale).is_err());
    let mut restored = LearningArtifactOwnerService::open(config.clone())
        .fixture("exact complete restore through ordinary open");
    assert_eq!(
        restored.withdrawal_registry().head_digest(),
        config.withdrawal_registry.head_digest()
    );
    append_withdrawal(&mut config.withdrawal_registry, "withdrawn-after-restore");
    restored
        .install_withdrawal_frontier(config.withdrawal_registry.clone())
        .fixture("legitimate later floor extension");
    drop(restored);
    let reopened = LearningArtifactOwnerService::open_durable(config.clone())
        .fixture("extended restored floor");
    // A restored owner can be backed up and restored again; old restore control
    // metadata is replaced by the next snapshot's exact new binding.
    let next = directory.0.join("next-backups");
    backup_owner_root_v1(&reopened, &next, id("next")).fixture("backup restored owner");
    drop(reopened);
    let second = directory.0.join("second-restore");
    restore_owner_root_v1(next.join("next"), &second).fixture("restore next exact snapshot");
    let mut second_config = config.clone();
    second_config.root = second;
    drop(
        LearningArtifactOwnerService::open(second_config).fixture("second restore remains usable"),
    );
    fs::remove_file(target.join("writer/withdrawal-floor-v1/0001.v1"))
        .fixture("remove required original floor record");
    expect_restore_closed(&config);
}

#[test]
fn completion_and_manifest_replacement_cannot_relabel_a_restored_snapshot() {
    let directory = TestDir::new();
    let (config, backup) = backup_fixture(&directory);
    for name in ["RESTORE.intent", "RESTORE.manifest", "RESTORE.complete"] {
        let target = directory.0.join(name.replace('.', "-"));
        restore_owner_root_v1(&backup, &target).fixture("valid restore");
        let mut bytes = fs::read(target.join(name)).fixture("actual bound record");
        bytes[0] ^= 1;
        fs::write(target.join(name), bytes).fixture("mismatched record fixture");
        let mut reopen = config.clone();
        reopen.root = target;
        expect_restore_closed(&reopen);
    }
    let legacy = directory.0.join("legacy-marker");
    crate::provision_private_root_v1(&legacy).fixture("legacy root");
    fs::create_dir(legacy.join("host")).fixture("legacy host");
    fs::write(
        legacy.join("host/RESTORE.complete"),
        b"HEPTA-LEARNING-ARTIFACTD-RESTORE-V1\n",
    )
    .fixture("old marker has no new snapshot binding");
    let mut reopen = config;
    reopen.root = legacy;
    expect_restore_closed(&reopen);
}

#[test]
fn shared_backup_directory_never_aliases_two_owners_with_the_same_request_id() {
    let first = TestDir::new();
    let second = TestDir::new();
    let first_owner = LearningArtifactOwnerService::open_durable(service_config(&first))
        .fixture("first real owner");
    let second_owner = LearningArtifactOwnerService::open_durable(service_config(&second))
        .fixture("second real owner");
    let shared = first.0.join("shared-backups");
    let receipt =
        backup_owner_root_v1(&first_owner, &shared, id("snapshot")).fixture("first owner snapshot");
    let original = fs::read(shared.join("snapshot/BACKUP.manifest")).fixture("original manifest");
    assert!(matches!(
        backup_owner_root_v1(&second_owner, &shared, id("snapshot")),
        Err(ArtifactOwnerReconciliationError::OwnerIdentityMismatch)
    ));
    assert_eq!(
        fs::read(shared.join("snapshot/BACKUP.manifest")).fixture("unchanged original snapshot"),
        original
    );
    assert_eq!(
        backup_owner_root_v1(&first_owner, &shared, id("snapshot")).fixture("exact owner retry"),
        receipt
    );
    let other = backup_owner_root_v1(&second_owner, &shared, id("other"))
        .fixture("distinct second-owner snapshot");
    assert_ne!(receipt.owner_identity_digest, other.owner_identity_digest);
    assert!(!receipt.authority.grants_any());
    assert!(!other.authority.grants_any());
}

#[test]
fn visible_backup_completion_requires_successful_directory_resynchronization() {
    let directory = TestDir::new();
    let owner = LearningArtifactOwnerService::open_durable(service_config(&directory))
        .fixture("real durable owner");
    let backups = directory.0.join("backups");
    let destination = backups.join("uncertain-snapshot");
    let complete = destination.join("BACKUP.complete");
    crate::durability::fail_directory_sync_once_after_file_exists(&destination, &complete);
    assert!(matches!(
        backup_owner_root_v1(&owner, &backups, id("uncertain-snapshot")),
        Err(ArtifactOwnerReconciliationError::Durability(
            crate::HostDurabilityError::Indeterminate(_)
        ))
    ));
    assert!(
        complete.is_file(),
        "completion is visible after failed directory sync"
    );
    let manifest = fs::read(destination.join("BACKUP.manifest"))
        .fixture("retain exact manifest after uncertain completion");
    let completion = fs::read(&complete).fixture("retain visible completion");

    crate::durability::fail_directory_sync_once_after_file_exists(&destination, &complete);
    assert!(
        matches!(
            backup_owner_root_v1(&owner, &backups, id("uncertain-snapshot")),
            Err(ArtifactOwnerReconciliationError::Durability(
                crate::HostDurabilityError::Indeterminate(_)
            ))
        ),
        "visible bytes cannot acknowledge a backup while resynchronization still fails"
    );
    assert_eq!(
        fs::read(&complete).fixture("completion never rewritten"),
        completion
    );

    let receipt = backup_owner_root_v1(&owner, &backups, id("uncertain-snapshot"))
        .fixture("exact backup succeeds after synchronization recovers");
    assert_eq!(receipt.manifest_digest, Digest32::of_bytes(&manifest));
    assert_eq!(
        fs::read(destination.join("BACKUP.manifest")).fixture("manifest never rewritten"),
        manifest
    );
    assert!(!receipt.authority.grants_any());
}
