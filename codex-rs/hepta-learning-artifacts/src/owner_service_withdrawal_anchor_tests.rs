use super::*;

use std::collections::BTreeMap;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::PermissionsExt;

use pretty_assertions::assert_eq;

use crate::DatasetWithdrawalNoticeV1;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;

fn config(directory: &tempfile::TempDir) -> LearningArtifactOwnerServiceConfigV1 {
    super::super::tests::configuration(directory)
}

fn extension(before: &DatasetWithdrawalRegistry) -> DatasetWithdrawalRegistry {
    let mut next = before.clone();
    let index = before.snapshot().records().len();
    next.append(DatasetWithdrawalNoticeV1 {
        notice_id: StableId::new(format!("anchor-notice-{index}")).fixture("notice identity"),
        dataset_digest: Digest32::of_bytes(format!("dataset-{index}").as_bytes()),
        source_tombstone_digest: Digest32::of_bytes(b"tombstone"),
        authority_id: StableId::new("dataset-authority".to_owned()).fixture("authority"),
        credential_chain_digest: Digest32::of_bytes(b"credential"),
        signing_key_digest: Digest32::of_bytes(b"key"),
        authority_epoch: 1,
        issued_at: 20,
    })
    .fixture("independently authenticated fixture extension");
    next
}

// Include directory presence, inode, mode, link count and complete regular
// bytes. Read timestamps are not persistent protocol state.
fn state(root: &Path) -> BTreeMap<PathBuf, (u64, u32, u64, Option<Vec<u8>>)> {
    let mut pending = vec![root.to_owned()];
    let mut result = BTreeMap::new();
    while let Some(path) = pending.pop() {
        let metadata = fs::symlink_metadata(&path).fixture("retained store metadata");
        let bytes = if metadata.is_dir() {
            for entry in fs::read_dir(&path).fixture("retained directory") {
                pending.push(entry.fixture("retained entry").path());
            }
            None
        } else {
            Some(fs::read(&path).fixture("retained complete bytes"))
        };
        result.insert(
            path.strip_prefix(root)
                .fixture("relative store path")
                .to_owned(),
            (metadata.ino(), metadata.mode(), metadata.nlink(), bytes),
        );
    }
    result
}

fn private_new(path: &Path, bytes: &[u8]) {
    let mut file = OpenOptions::new()
        .write(/*write*/ true)
        .create_new(/*create_new*/ true)
        .mode(/*mode*/ 0o600)
        .open(path)
        .fixture("private injected protocol record");
    file.write_all(bytes).fixture("complete injected bytes");
    file.sync_all().fixture("sync injected bytes");
}

fn require_loss_error(
    result: Result<LearningArtifactOwnerService, LearningArtifactOwnerServiceError>,
    lost: &str,
) {
    if lost == "current" {
        assert!(matches!(
            result,
            Err(LearningArtifactOwnerServiceError::Host(
                ArtifactOwnerHostError::CheckpointMissing
            ))
        ));
    } else {
        assert!(matches!(result,
            Err(LearningArtifactOwnerServiceError::ControlIo(error)) if error.kind() == io::ErrorKind::NotFound));
    }
}

#[test]
fn explicit_adoption_is_distinct_from_require_existing_reopen() {
    let directory = artifact_test_dir();
    let mut config = config(&directory);
    let fresh = state(directory.path());
    assert!(
        matches!(LearningArtifactOwnerService::open_with_anchored_withdrawals(config.clone()),
        Err(LearningArtifactOwnerServiceError::ControlIo(error)) if error.kind() == io::ErrorKind::NotFound)
    );
    assert_eq!(state(directory.path()), fresh);

    let mut legacy =
        LearningArtifactOwnerService::open(config.clone()).fixture("unmarked compatibility owner");
    config.withdrawal_registry = extension(legacy.withdrawal_registry());
    legacy
        .install_withdrawal_frontier(config.withdrawal_registry.clone())
        .fixture("original CURRENT advances");
    assert!(!legacy.withdrawal_frontier_is_durable());
    drop(legacy);
    assert!(!directory.path().join("writer").join(MARKER).exists());

    let mut service = LearningArtifactOwnerService::enable_anchored_withdrawals(config.clone())
        .fixture("explicit adoption of complete authenticated CURRENT");
    let marker_path = directory.path().join("writer").join(MARKER);
    let marker = fs::read(&marker_path).fixture("durable independent enablement");
    config.withdrawal_registry = extension(service.withdrawal_registry());
    service
        .install_withdrawal_frontier(config.withdrawal_registry.clone())
        .fixture("later anchored extension");
    assert!(service.withdrawal_frontier_is_durable());
    drop(service);
    let reopened = LearningArtifactOwnerService::open_with_anchored_withdrawals(config.clone())
        .fixture("strict cold reopen");
    assert_eq!(
        reopened.withdrawal_registry().snapshot(),
        config.withdrawal_registry.snapshot()
    );
    assert_eq!(
        fs::read(&marker_path).fixture("immutable initial prefix marker"),
        marker
    );
    drop(reopened);
    let compatibility = LearningArtifactOwnerService::open(config)
        .fixture("marked compatibility API remains anchored");
    assert!(compatibility.withdrawal_frontier_is_durable());
    assert_eq!(
        fs::read(marker_path).fixture("no marker replacement"),
        marker
    );
}

#[test]
fn missing_marker_namespace_current_and_acknowledged_tail_are_not_reinitialized() {
    for lost in ["marker", "namespace", "current", "tail"] {
        let directory = artifact_test_dir();
        let mut config = config(&directory);
        let mut service = LearningArtifactOwnerService::enable_anchored_withdrawals(config.clone())
            .fixture("enabled owner");
        config.withdrawal_registry = extension(&extension(service.withdrawal_registry()));
        service
            .install_withdrawal_frontier(config.withdrawal_registry.clone())
            .fixture("acknowledged floor and CURRENT");
        drop(service);
        match lost {
            "marker" => fs::remove_file(directory.path().join("writer").join(MARKER)),
            "namespace" => fs::remove_dir_all(directory.path().join("writer/withdrawal-floor-v1")),
            "current" => fs::remove_file(directory.path().join("withdrawal.CURRENT")),
            "tail" => fs::remove_file(directory.path().join("writer/withdrawal-floor-v1/0002.v1")),
            _ => unreachable!(),
        }
        .fixture("inject one specific historical loss");
        let damaged = state(directory.path());
        require_loss_error(
            LearningArtifactOwnerService::open_with_anchored_withdrawals(config.clone()),
            lost,
        );
        assert_eq!(state(directory.path()), damaged);
        if lost != "marker" {
            require_loss_error(LearningArtifactOwnerService::open(config.clone()), lost);
            assert_eq!(state(directory.path()), damaged);
            require_loss_error(
                LearningArtifactOwnerService::open_with_durable_withdrawals(config.clone()),
                lost,
            );
            assert_eq!(state(directory.path()), damaged);
            require_loss_error(
                LearningArtifactOwnerService::enable_anchored_withdrawals(config),
                lost,
            );
            assert_eq!(state(directory.path()), damaged);
        }
    }
}

#[test]
fn stale_supplied_frontier_and_rolled_back_adoption_prefix_fail_without_staging() {
    let directory = artifact_test_dir();
    let mut config = config(&directory);
    let original = config.clone();
    let mut legacy = LearningArtifactOwnerService::open(config.clone()).fixture("legacy owner");
    let initial_current =
        fs::read(directory.path().join("withdrawal.CURRENT")).fixture("original zero prefix");
    config.withdrawal_registry = extension(legacy.withdrawal_registry());
    legacy
        .install_withdrawal_frontier(config.withdrawal_registry.clone())
        .fixture("legacy withdrawal commit");
    drop(legacy);
    drop(
        LearningArtifactOwnerService::enable_anchored_withdrawals(config.clone())
            .fixture("adopt nonempty prefix"),
    );
    let before = state(directory.path());
    assert!(matches!(
        LearningArtifactOwnerService::open_with_anchored_withdrawals(original),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::CurrentHeadRollback
        ))
    ));
    assert_eq!(state(directory.path()), before);

    fs::write(directory.path().join("withdrawal.CURRENT"), initial_current)
        .fixture("roll back only CURRENT");
    let damaged = state(directory.path());
    assert!(
        matches!(LearningArtifactOwnerService::open_with_anchored_withdrawals(config),
        Err(LearningArtifactOwnerServiceError::ControlIo(error)) if error.kind() == io::ErrorKind::InvalidData)
    );
    assert_eq!(state(directory.path()), damaged);
}

#[path = "owner_service_withdrawal_anchor_recovery_tests.rs"]
mod recovery;
