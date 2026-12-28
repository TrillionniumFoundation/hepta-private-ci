//! Actual owner-store restart and failure behavior for installed source floors.

use super::*;

use std::collections::BTreeMap;
use std::fs::OpenOptions;
use std::io::Write;
#[cfg(unix)]
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;

use crate::DatasetWithdrawalNoticeV1;

const FLOOR_PREFIX: &str = "withdrawal-frontier-v1-";
const MARKER: &str = "WITHDRAWAL-FRONTIER.v1";

fn extend(frontier: &DatasetWithdrawalRegistry, label: &str) -> DatasetWithdrawalRegistry {
    let mut next = frontier.clone();
    next.append(DatasetWithdrawalNoticeV1 {
        notice_id: id(label),
        dataset_digest: digest(&format!("dataset-{label}")),
        source_tombstone_digest: digest(&format!("tombstone-{label}")),
        authority_id: id("source-authority"),
        credential_chain_digest: digest("source-credential"),
        signing_key_digest: digest("source-key"),
        authority_epoch: 1,
        issued_at: 20,
    })
    .fixture("source withdrawal");
    next
}

fn writer_bytes(directory: &TempDir) -> BTreeMap<PathBuf, Vec<u8>> {
    fs::read_dir(directory.path().join("writer"))
        .fixture("writer directory")
        .map(|entry| {
            let path = entry.fixture("writer entry").path();
            let bytes = fs::read(&path).fixture("writer bytes");
            (path, bytes)
        })
        .collect()
}

fn floor_path(directory: &TempDir, frontier: &DatasetWithdrawalRegistry) -> PathBuf {
    let count = frontier.snapshot().records().len();
    let head = frontier.head_digest();
    directory
        .path()
        .join("writer")
        .join(format!("{FLOOR_PREFIX}{count:08}-{head}.floor"))
}

fn write_private(path: &Path, bytes: &[u8]) {
    let mut options = OpenOptions::new();
    options.write(true).create(true).truncate(true);
    #[cfg(unix)]
    options.mode(0o600);
    let mut file = options.open(path).fixture("private fixture file");
    file.write_all(bytes).fixture("fixture bytes");
    file.sync_all().fixture("fixture sync");
}

#[test]
fn retained_frontier_rejects_stale_and_forked_restarts_and_accepts_exact_extensions() {
    let directory = artifact_test_dir();
    let initial = configuration(&directory);
    let first = extend(&initial.withdrawal_registry, "notice-a");
    let mut service = LearningArtifactOwnerService::open(initial.clone()).fixture("owner");
    service
        .install_withdrawal_frontier(first.clone())
        .fixture("retain exact source prefix");
    drop(service);
    let before = writer_bytes(&directory);
    assert!(LearningArtifactOwnerService::open(initial.clone()).is_err());
    let mut forked = initial.clone();
    forked.withdrawal_registry = extend(&initial.withdrawal_registry, "notice-fork");
    assert!(LearningArtifactOwnerService::open(forked).is_err());
    assert_eq!(writer_bytes(&directory), before);

    let mut exact = initial.clone();
    exact.withdrawal_registry = first.clone();
    let reopened = LearningArtifactOwnerService::open(exact.clone()).fixture("exact restart");
    assert_eq!(reopened.withdrawal_registry().snapshot(), first.snapshot());
    drop(reopened);
    assert_eq!(writer_bytes(&directory), before);

    let second = extend(&first, "notice-b");
    let mut extended = initial;
    extended.withdrawal_registry = second.clone();
    let reopened = LearningArtifactOwnerService::open(extended).fixture("newer source prefix");
    assert_eq!(reopened.withdrawal_registry().snapshot(), second.snapshot());
    drop(reopened);
    assert!(LearningArtifactOwnerService::open(exact).is_err());
}

#[test]
fn initial_nonempty_frontier_is_retained_before_owner_admission() {
    let directory = artifact_test_dir();
    let initial = configuration(&directory);
    let mut config = initial.clone();
    config.withdrawal_registry = extend(&initial.withdrawal_registry, "initial-notice");
    let expected = config.withdrawal_registry.snapshot();
    let service = LearningArtifactOwnerService::open(config.clone()).fixture("initial prefix");
    assert_eq!(service.withdrawal_registry().snapshot(), expected);
    assert!(service.status(/*now*/ 20).ready);
    drop(service);
    assert!(LearningArtifactOwnerService::open(initial).is_err());
    let reopened = LearningArtifactOwnerService::open(config).fixture("retained initial prefix");
    assert_eq!(reopened.withdrawal_registry().snapshot(), expected);
}

#[test]
fn parallel_owner_open_cannot_install_a_frontier_outside_the_writer_fence() {
    let directory = artifact_test_dir();
    let initial = configuration(&directory);
    let service = LearningArtifactOwnerService::open(initial.clone()).fixture("owner");
    let before = writer_bytes(&directory);
    let mut next = initial.clone();
    next.withdrawal_registry = extend(&initial.withdrawal_registry, "notice-a");
    assert!(LearningArtifactOwnerService::open(next.clone()).is_err());
    assert_eq!(writer_bytes(&directory), before);
    assert_eq!(
        service.withdrawal_registry().snapshot(),
        initial.withdrawal_registry.snapshot()
    );
    drop(service);
    let replacement = LearningArtifactOwnerService::open(next.clone()).fixture("new fenced owner");
    assert_eq!(
        replacement.withdrawal_registry().snapshot(),
        next.withdrawal_registry.snapshot()
    );
}

#[test]
fn exact_installation_replay_preserves_bytes_and_invalid_memory_prefix_keeps_owner_ready() {
    let directory = artifact_test_dir();
    let initial = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(initial.clone()).fixture("owner");
    let first = extend(&initial.withdrawal_registry, "notice-a");
    service
        .install_withdrawal_frontier(first.clone())
        .fixture("first installation");
    let before = writer_bytes(&directory);
    let status = service.status(/*now*/ 20);
    service
        .install_withdrawal_frontier(first.clone())
        .fixture("exact retry");
    assert!(matches!(
        service.install_withdrawal_frontier(initial.withdrawal_registry.clone()),
        Err(LearningArtifactOwnerServiceError::WithdrawalFrontierConflict)
    ));
    let fork = extend(&initial.withdrawal_registry, "notice-fork");
    assert!(matches!(
        service.install_withdrawal_frontier(fork),
        Err(LearningArtifactOwnerServiceError::WithdrawalFrontierConflict)
    ));
    assert_eq!(service.withdrawal_registry().snapshot(), first.snapshot());
    assert_eq!(service.status(/*now*/ 20), status);
    assert_eq!(writer_bytes(&directory), before);
}

#[test]
fn partial_floor_closes_admission_without_advancing_memory_or_overwriting_history() {
    let directory = artifact_test_dir();
    let initial = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(initial.clone()).fixture("owner");
    let publication = publish_request(&service);
    service
        .publish(publication.clone())
        .fixture("real publication");
    let view = service
        .current_registry_view(/*now*/ 20)
        .fixture("current view");
    let next = extend(service.withdrawal_registry(), "notice-a");
    write_private(&floor_path(&directory, &next), b"partial floor");
    let before = writer_bytes(&directory);
    assert!(service.install_withdrawal_frontier(next.clone()).is_err());
    assert_eq!(
        service.withdrawal_registry().snapshot(),
        initial.withdrawal_registry.snapshot()
    );
    let status = service.status(/*now*/ 20);
    assert!(status.draining);
    assert!(!status.ready);
    assert!(matches!(
        service.current_registry_view(/*now*/ 20),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    assert!(matches!(
        service.revalidate_current_registry_view(&view, /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    assert!(matches!(
        service.publish(publication),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    assert_eq!(writer_bytes(&directory), before);
    drop(service);
    let mut restart = initial;
    restart.withdrawal_registry = next;
    assert!(LearningArtifactOwnerService::open(restart).is_err());
    assert_eq!(writer_bytes(&directory), before);
}

#[test]
fn restart_rejects_a_lost_marker_or_lost_floor_namespace_without_initializing_it() {
    for lose_marker in [false, true] {
        let directory = artifact_test_dir();
        let config = configuration(&directory);
        let service = LearningArtifactOwnerService::open(config.clone()).fixture("owner");
        drop(service);
        let path = if lose_marker {
            directory.path().join("writer").join(MARKER)
        } else {
            floor_path(&directory, &config.withdrawal_registry)
        };
        fs::remove_file(path).fixture("simulate missing namespace member");
        let before = writer_bytes(&directory);
        assert!(LearningArtifactOwnerService::open(config).is_err());
        assert_eq!(writer_bytes(&directory), before);
    }
}

#[test]
fn restart_validates_prior_exact_prefixes_even_when_latest_floor_matches() {
    let directory = artifact_test_dir();
    let mut config = configuration(&directory);
    let first = extend(&config.withdrawal_registry, "notice-a");
    let second = extend(&first, "notice-b");
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("owner");
    service
        .install_withdrawal_frontier(first.clone())
        .fixture("first");
    service
        .install_withdrawal_frontier(second.clone())
        .fixture("second");
    drop(service);
    let prior = floor_path(&directory, &first);
    let original = fs::read(&prior).fixture("prior bytes");
    let changed = String::from_utf8(original)
        .fixture("canonical UTF-8")
        .replace(
            &first.head_digest().to_string(),
            &digest("wrong-prefix").to_string(),
        );
    write_private(&prior, changed.as_bytes());
    config.withdrawal_registry = second;
    let before = writer_bytes(&directory);
    assert!(LearningArtifactOwnerService::open(config).is_err());
    assert_eq!(writer_bytes(&directory), before);
}

#[test]
fn retained_frontier_is_bound_to_the_original_storage_owner() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let service = LearningArtifactOwnerService::open(config.clone()).fixture("owner");
    drop(service);
    let before = writer_bytes(&directory);
    let mut changed = config;
    changed.storage_binding = digest("different-storage-binding");
    assert!(LearningArtifactOwnerService::open(changed).is_err());
    assert_eq!(writer_bytes(&directory), before);
}

#[test]
fn current_pointer_rejects_a_lost_latest_floor_even_with_older_floors_present() {
    let directory = artifact_test_dir();
    let initial = configuration(&directory);
    let next = extend(&initial.withdrawal_registry, "notice-a");
    let mut service = LearningArtifactOwnerService::open(initial.clone()).fixture("owner");
    service
        .install_withdrawal_frontier(next.clone())
        .fixture("retained next prefix");
    drop(service);
    fs::remove_file(floor_path(&directory, &next)).fixture("lose latest floor only");
    let before = writer_bytes(&directory);
    assert!(LearningArtifactOwnerService::open(initial.clone()).is_err());
    let mut config = initial;
    config.withdrawal_registry = next;
    assert!(LearningArtifactOwnerService::open(config).is_err());
    assert_eq!(writer_bytes(&directory), before);
}

#[test]
fn restart_transition_states_require_complete_exact_source_and_retained_floor() {
    for transition in [
        "floor",
        "partial-floor",
        "staging",
        "partial-staging",
        "pointer",
        "partial-pointer",
        "orphan-staging",
    ] {
        let directory = artifact_test_dir();
        let initial = configuration(&directory);
        let next = extend(&initial.withdrawal_registry, "notice-a");
        let mut service = LearningArtifactOwnerService::open(initial.clone()).fixture("owner");
        let current = directory.path().join("writer").join(MARKER);
        let old_pointer = fs::read(&current).fixture("old exact pointer");
        service
            .install_withdrawal_frontier(next.clone())
            .fixture("actual durable extension");
        let new_pointer = fs::read(&current).fixture("new exact pointer");
        drop(service);
        // Construct file states at the durable transition boundaries. This is
        // an actual reopen test, not a physical fsync/power-loss experiment.
        if transition != "pointer" {
            write_private(&current, &old_pointer);
        }
        let pending = directory.path().join("writer").join(format!(
            ".withdrawal-frontier-current-v1-{}.next",
            next.head_digest()
        ));
        match transition {
            "staging" | "orphan-staging" => write_private(&pending, &new_pointer),
            "partial-staging" => write_private(&pending, b"partial pointer"),
            "partial-floor" => write_private(&floor_path(&directory, &next), b"partial floor"),
            "partial-pointer" => write_private(&current, b"partial current pointer"),
            "floor" | "pointer" => {}
            _ => unreachable!(),
        }
        if transition == "orphan-staging" {
            fs::remove_file(floor_path(&directory, &next)).fixture("lose pending floor");
        }
        let before = writer_bytes(&directory);
        assert!(
            LearningArtifactOwnerService::open(initial.clone()).is_err(),
            "{transition}"
        );
        assert_eq!(writer_bytes(&directory), before);
        let mut config = initial;
        config.withdrawal_registry = next.clone();
        let reopened = LearningArtifactOwnerService::open(config);
        if matches!(
            transition,
            "partial-floor" | "partial-staging" | "partial-pointer" | "orphan-staging"
        ) {
            assert!(reopened.is_err(), "{transition}");
            assert_eq!(writer_bytes(&directory), before);
        } else {
            let reopened = reopened.fixture("exact owner reconciliation");
            assert_eq!(reopened.withdrawal_registry().snapshot(), next.snapshot());
            assert_eq!(fs::read(current).fixture("reconciled pointer"), new_pointer);
            assert!(!pending.exists());
        }
    }
}

#[cfg(unix)]
#[test]
fn linked_frontier_records_fail_reopen_without_readopting_the_source() {
    for symbolic in [false, true] {
        let directory = artifact_test_dir();
        let config = configuration(&directory);
        let service = LearningArtifactOwnerService::open(config.clone()).fixture("owner");
        drop(service);
        let path = floor_path(&directory, &config.withdrawal_registry);
        let outside = artifact_test_dir();
        let target = outside.path().join("retained-floor");
        let bytes = fs::read(&path).fixture("real floor bytes");
        write_private(&target, &bytes);
        fs::remove_file(&path).fixture("replace fixture path");
        if symbolic {
            std::os::unix::fs::symlink(&target, &path).fixture("symlink fixture");
        } else {
            fs::hard_link(&target, &path).fixture("hard-link fixture");
        }
        assert!(LearningArtifactOwnerService::open(config).is_err());
        assert_eq!(fs::read(target).fixture("unchanged linked bytes"), bytes);
    }
}
