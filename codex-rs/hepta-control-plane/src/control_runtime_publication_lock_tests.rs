use super::*;
use pretty_assertions::assert_eq;
use std::process::Command;
use std::process::ExitStatus;

const CHILD_TEST: &str = "HEPTA_PUBLICATION_LOCK_C3_CHILD_TEST";
const CHILD_DIRECTORY: &str = "HEPTA_PUBLICATION_LOCK_C3_DIRECTORY";
const CRASH_EXIT_CODE: i32 = 23;

fn owner_id() -> StableId {
    StableId::new("control.runtime.lock-regression").expect("owner id")
}

fn publication(
    expected: ControlRuntimePublicationHeadV1,
    payload: &[u8],
) -> ControlRuntimePublicationV1 {
    ControlRuntimePublicationV1::new(
        expected,
        ControlRuntimePublicationRequestV1 {
            owner_id: owner_id(),
            policy_epoch: 1,
            kind: ControlRuntimePublicationKindV1::DecisionCommitted,
            subject_digest: Digest32::of_bytes(payload),
            payload: payload.to_vec(),
            journal_head: PlannerJournalHeadV1::empty(),
            occurred_at_micros: 10,
        },
    )
    .expect("publication")
}

fn child_directory(test_name: &str) -> Option<PathBuf> {
    if std::env::var(CHILD_TEST).ok().as_deref() == Some(test_name) {
        Some(PathBuf::from(
            std::env::var_os(CHILD_DIRECTORY).expect("child directory"),
        ))
    } else {
        None
    }
}

fn run_child(test_name: &str, directory: &Path) -> ExitStatus {
    Command::new(std::env::current_exe().expect("test executable"))
        .args([
            "--exact",
            &format!("control_runtime_publication::lock_tests::{test_name}"),
            "--nocapture",
            "--test-threads=1",
        ])
        .env(CHILD_TEST, test_name)
        .env(CHILD_DIRECTORY, directory)
        .status()
        .expect("run lock regression child")
}

#[test]
fn file_publisher_rejects_second_process_and_reacquires_persistent_lock() {
    const TEST_NAME: &str = "file_publisher_rejects_second_process_and_reacquires_persistent_lock";
    if let Some(directory) = child_directory(TEST_NAME) {
        let path = directory.join("publication.log");
        let mut publisher = FileControlRuntimeDecisionPublisherV1::new(&path, owner_id());
        let expected = ControlRuntimePublicationHeadV1::empty();
        assert_eq!(
            publisher.compare_and_publish(expected, &publication(expected, b"contender")),
            Err(ControlRuntimePublicationErrorV1::Busy)
        );
        assert!(!path.exists());
        return;
    }

    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("publication.log");
    let lock_path = path.with_extension("lock");
    let guard = FileLockGuard::acquire(&lock_path).expect("first writer lock");
    #[cfg(unix)]
    let original_identity = {
        use std::os::unix::fs::MetadataExt;
        let metadata = fs::metadata(&lock_path).expect("lock metadata");
        (metadata.dev(), metadata.ino())
    };
    assert!(run_child(TEST_NAME, directory.path()).success());
    assert!(!path.exists());
    drop(guard);
    assert!(lock_path.is_file(), "release must preserve the lock inode");

    let expected = ControlRuntimePublicationHeadV1::empty();
    let record = publication(expected, b"after release");
    let mut publisher = FileControlRuntimeDecisionPublisherV1::new(&path, owner_id());
    publisher
        .compare_and_publish(expected, &record)
        .expect("reacquire existing unlocked inode");
    assert_eq!(
        publisher.load_records(&owner_id()).expect("load"),
        vec![record]
    );
    assert!(lock_path.is_file());
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        let metadata = fs::metadata(&lock_path).expect("persistent lock metadata");
        assert_eq!((metadata.dev(), metadata.ino()), original_identity);
    }
}

#[test]
fn file_publisher_recovers_after_lock_holder_process_exit() {
    const TEST_NAME: &str = "file_publisher_recovers_after_lock_holder_process_exit";
    if let Some(directory) = child_directory(TEST_NAME) {
        let path = directory.join("publication.log");
        let _guard = FileLockGuard::acquire(&path.with_extension("lock"))
            .expect("child acquires writer lock");
        // Exit without Rust destructors: the OS, not a Drop-time unlink, must release the lock.
        std::process::exit(/*code*/ CRASH_EXIT_CODE);
    }

    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("publication.log");
    let lock_path = path.with_extension("lock");
    assert_eq!(
        run_child(TEST_NAME, directory.path()).code(),
        Some(CRASH_EXIT_CODE)
    );
    assert!(lock_path.is_file());
    #[cfg(unix)]
    let original_identity = {
        use std::os::unix::fs::MetadataExt;
        let metadata = fs::metadata(&lock_path).expect("crashed owner's lock inode");
        (metadata.dev(), metadata.ino())
    };

    let expected = ControlRuntimePublicationHeadV1::empty();
    let record = publication(expected, b"after process exit");
    let mut publisher = FileControlRuntimeDecisionPublisherV1::new(&path, owner_id());
    publisher
        .compare_and_publish(expected, &record)
        .expect("OS releases crashed owner's lock");
    assert_eq!(
        publisher.load_records(&owner_id()).expect("load"),
        vec![record]
    );
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        let metadata = fs::metadata(&lock_path).expect("same lock inode after recovery");
        assert_eq!((metadata.dev(), metadata.ino()), original_identity);
    }
}

#[test]
fn file_publisher_idempotent_retry_preserves_log_and_backup_bytes() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("publication.log");
    let mut publisher = FileControlRuntimeDecisionPublisherV1::new(&path, owner_id());
    let initial = ControlRuntimePublicationHeadV1::empty();
    let first = publication(initial, b"first");
    publisher
        .compare_and_publish(initial, &first)
        .expect("first publication");
    let second = publication(first.head(), b"second");
    let committed = publisher
        .compare_and_publish(first.head(), &second)
        .expect("second publication");
    let before = (
        fs::read(&path).expect("read log"),
        fs::read(publisher.backup_path()).expect("read backup"),
    );

    assert_eq!(
        publisher
            .compare_and_publish(first.head(), &second)
            .expect("identical durable retry"),
        committed
    );
    assert_eq!(
        (
            fs::read(&path).expect("read retried log"),
            fs::read(publisher.backup_path()).expect("read retried backup"),
        ),
        before
    );
    assert_eq!(
        publisher.load_records(&owner_id()).expect("load"),
        vec![first, second]
    );
}

#[test]
fn file_publisher_rejects_directory_at_lock_path() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("publication.log");
    fs::create_dir(path.with_extension("lock")).expect("directory lock obstacle");
    let mut publisher = FileControlRuntimeDecisionPublisherV1::new(&path, owner_id());
    let expected = ControlRuntimePublicationHeadV1::empty();
    assert_eq!(
        publisher.compare_and_publish(expected, &publication(expected, b"denied")),
        Err(ControlRuntimePublicationErrorV1::Busy)
    );
    assert!(!path.exists());
}

#[cfg(unix)]
#[test]
fn file_publisher_rejects_symlink_and_hard_link_lock_paths() {
    use std::os::unix::fs::OpenOptionsExt;
    use std::os::unix::fs::symlink;

    let directory = tempfile::tempdir().expect("tempdir");
    let outside = directory.path().join("other-file");
    let mut fixture = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(&outside)
        .expect("fixture");
    fixture.write_all(b"unchanged").expect("write fixture");
    drop(fixture);
    for name in ["symlink", "hard-link"] {
        let path = directory.path().join(format!("{name}.log"));
        let lock_path = path.with_extension("lock");
        if name == "symlink" {
            symlink(&outside, &lock_path).expect("symlink lock");
        } else {
            fs::hard_link(&outside, &lock_path).expect("hard link lock");
        }
        let mut publisher = FileControlRuntimeDecisionPublisherV1::new(&path, owner_id());
        let expected = ControlRuntimePublicationHeadV1::empty();
        assert_eq!(
            publisher.compare_and_publish(expected, &publication(expected, b"denied")),
            Err(ControlRuntimePublicationErrorV1::Busy)
        );
        assert!(!path.exists());
        assert_eq!(fs::read(&outside).expect("read fixture"), b"unchanged");
    }
}

#[cfg(unix)]
#[test]
fn file_publisher_rejects_nonprivate_existing_lock_permissions() {
    use std::os::unix::fs::PermissionsExt;

    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("publication.log");
    let lock_path = path.with_extension("lock");
    drop(FileLockGuard::acquire(&lock_path).expect("create private lock"));
    fs::set_permissions(&lock_path, fs::Permissions::from_mode(/*mode*/ 0o644))
        .expect("make lock nonprivate");
    let mut publisher = FileControlRuntimeDecisionPublisherV1::new(&path, owner_id());
    let expected = ControlRuntimePublicationHeadV1::empty();
    assert_eq!(
        publisher.compare_and_publish(expected, &publication(expected, b"denied")),
        Err(ControlRuntimePublicationErrorV1::Busy)
    );
    assert!(lock_path.is_file());
    assert!(!path.exists());
}

const EXPECTED_LOCK_MAGIC: &[u8] = b"HEPTA-CONTROL-PUBLICATION-LOCK-V1\n";

#[test]
fn file_publisher_lock_protocol_rejects_live_legacy_holder() {
    const TEST_NAME: &str = "file_publisher_lock_protocol_rejects_live_legacy_holder";
    if let Some(directory) = child_directory(TEST_NAME) {
        let path = directory.join("publication.log");
        let mut publisher = FileControlRuntimeDecisionPublisherV1::new(&path, owner_id());
        let expected = ControlRuntimePublicationHeadV1::empty();
        assert_eq!(
            publisher.compare_and_publish(expected, &publication(expected, b"legacy contender")),
            Err(ControlRuntimePublicationErrorV1::Busy)
        );
        assert!(!path.exists());
        return;
    }

    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("publication.log");
    let lock_path = path.with_extension("lock");
    let mut options = OpenOptions::new();
    options.write(true).create_new(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        // Model an old create-new writer with a private umask, without changing process umask.
        options.mode(0o600);
    }
    let legacy = options.open(&lock_path).expect("legacy sentinel holder");
    // Deliberately no OS lock: this is the old publication protocol.
    assert!(run_child(TEST_NAME, directory.path()).success());
    assert_eq!(
        fs::read(&lock_path).expect("legacy bytes"),
        Vec::<u8>::new()
    );
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        let opened = legacy.metadata().expect("held legacy inode");
        let named = fs::metadata(&lock_path).expect("named legacy inode");
        assert_eq!((opened.dev(), opened.ino()), (named.dev(), named.ino()));
    }
    drop(legacy);

    // Even after the holder exits, empty bytes cannot prove that adoption is safe.
    let mut publisher = FileControlRuntimeDecisionPublisherV1::new(&path, owner_id());
    let expected = ControlRuntimePublicationHeadV1::empty();
    assert_eq!(
        publisher.compare_and_publish(expected, &publication(expected, b"empty retry")),
        Err(ControlRuntimePublicationErrorV1::Busy)
    );
    assert_eq!(
        fs::read(&lock_path).expect("preserved sentinel"),
        Vec::<u8>::new()
    );
    assert!(!path.exists());
}

#[test]
fn file_publisher_lock_protocol_preserves_unknown_contents() {
    let directory = tempfile::tempdir().expect("tempdir");
    let cases = [
        Vec::new(),
        b"HEPTA-CONTROL-PUBLICATION-LOCK-V0\n".to_vec(),
        EXPECTED_LOCK_MAGIC[..EXPECTED_LOCK_MAGIC.len() - 1].to_vec(),
        vec![b'?'; EXPECTED_LOCK_MAGIC.len()],
        [EXPECTED_LOCK_MAGIC, b"unexpected suffix"].concat(),
        vec![b'x'; 4096],
    ];
    for (index, bytes) in cases.into_iter().enumerate() {
        let path = directory.path().join(format!("publication-{index}.log"));
        let lock_path = path.with_extension("lock");
        let mut options = OpenOptions::new();
        options.write(true).create_new(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            options.mode(0o600);
        }
        let mut file = options.open(&lock_path).expect("unknown lock fixture");
        file.write_all(&bytes).expect("write unknown lock bytes");
        file.sync_all().expect("sync fixture");
        drop(file);
        let mut publisher = FileControlRuntimeDecisionPublisherV1::new(&path, owner_id());
        let expected = ControlRuntimePublicationHeadV1::empty();
        assert_eq!(
            publisher.compare_and_publish(expected, &publication(expected, b"denied")),
            Err(ControlRuntimePublicationErrorV1::Busy)
        );
        assert_eq!(
            fs::read(&lock_path).expect("unchanged unknown bytes"),
            bytes
        );
        assert!(!path.exists());
        assert!(!publisher.backup_path().exists());
    }
}

#[test]
fn file_publisher_lock_protocol_initializes_durable_marker() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("publication.log");
    let lock_path = path.with_extension("lock");
    drop(FileLockGuard::acquire(&lock_path).expect("create versioned lock"));
    assert_eq!(
        fs::read(&lock_path).expect("durable marker"),
        EXPECTED_LOCK_MAGIC
    );
    let mut publisher = FileControlRuntimeDecisionPublisherV1::new(&path, owner_id());
    let expected = ControlRuntimePublicationHeadV1::empty();
    let record = publication(expected, b"reuse valid marker");
    publisher
        .compare_and_publish(expected, &record)
        .expect("recover valid marker");
    assert_eq!(
        publisher.load_records(&owner_id()).expect("load"),
        vec![record]
    );
    assert_eq!(
        fs::read(&lock_path).expect("preserved marker"),
        EXPECTED_LOCK_MAGIC
    );
}
