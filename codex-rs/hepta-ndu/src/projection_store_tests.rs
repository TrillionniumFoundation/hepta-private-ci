use super::MAX_BACKUP_BYTES;
use crate::NduProjectionJournalV1;
use crate::projection_journal::MAX_RECORDS;
use std::fmt::Debug;
use std::fs;
use std::fs::File;
use std::io;
use std::io::Write;
use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

#[cfg(unix)]
use std::os::unix::fs::symlink;

use codex_hepta_types::Digest32;

use super::FsProjectionPersistenceV1;
use super::JOURNAL_FILE;
use super::LOCK_FILE;
use super::NduProjectionStoreError;
use super::NduProjectionStoreV1;
use super::ProjectionPersistenceV1;
use super::TEMP_FILE;
use crate::NduProjectionJournalError;
use crate::NduProjectionKindV1;

static NONCE: AtomicU64 = AtomicU64::new(1);

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum FaultStage {
    Write,
    FileSync,
    Rename,
    RenameAfterCommit,
    DirectorySync,
}

struct FaultPersistence {
    stage: FaultStage,
    real: FsProjectionPersistenceV1,
}

impl ProjectionPersistenceV1 for FaultPersistence {
    fn write_temp(&self, path: &Path, bytes: &[u8]) -> io::Result<()> {
        if self.stage == FaultStage::Write {
            return Err(io::Error::other("injected NDU temp-write failure"));
        }
        self.real.write_temp(path, bytes)
    }

    fn sync_temp(&self, path: &Path) -> io::Result<()> {
        if self.stage == FaultStage::FileSync {
            return Err(io::Error::other("injected NDU file-sync failure"));
        }
        self.real.sync_temp(path)
    }

    fn rename(&self, from: &Path, to: &Path) -> io::Result<()> {
        if self.stage == FaultStage::Rename {
            return Err(io::Error::other("injected NDU rename failure"));
        }
        self.real.rename(from, to)?;
        if self.stage == FaultStage::RenameAfterCommit {
            return Err(io::Error::other("injected lost rename acknowledgement"));
        }
        Ok(())
    }

    fn sync_parent(&self, root: &Path) -> io::Result<()> {
        if self.stage == FaultStage::DirectorySync {
            return Err(io::Error::other(
                "injected NDU parent-directory-sync failure",
            ));
        }
        self.real.sync_parent(root)
    }
}

fn must<T, E: Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn create_fixture_file(path: impl AsRef<Path>) -> io::Result<File> {
    fs::OpenOptions::new()
        .write(true)
        .create(true)
        .truncate(true)
        .mode(0o600)
        .open(path)
}

fn write_fixture_file(path: impl AsRef<Path>, bytes: impl AsRef<[u8]>) -> io::Result<()> {
    create_fixture_file(path)?.write_all(bytes.as_ref())
}

struct TempRoot(PathBuf);

impl TempRoot {
    fn new(label: &str) -> io::Result<Self> {
        let nonce = NONCE.fetch_add(1, Ordering::Relaxed);
        let path =
            std::env::temp_dir().join(format!("hepta-ndu-{label}-{}-{nonce}", std::process::id()));
        fs::DirBuilder::new().mode(0o700).create(&path)?;
        Ok(Self(path))
    }
}

impl Drop for TempRoot {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

#[test]
fn durable_writer_round_trips_selected_and_revoked_state() -> Result<(), Box<dyn std::error::Error>>
{
    let root = TempRoot::new("roundtrip")?;
    let objective = digest("objective");
    let subject = digest("subject");
    let projection = digest("projection");

    {
        let mut store = (NduProjectionStoreV1::open(&root.0))?;
        (store.append_projection(
            NduProjectionKindV1::Preference,
            digest("projection-id"),
            objective,
            subject,
            projection,
        ))?;
        (store.select_projection(digest("selection-id"), objective, subject, projection))?;
        assert_eq!(
            (store.selected_projection_digest(objective, subject))?,
            Some(projection)
        );
    }

    {
        let mut store = (NduProjectionStoreV1::open(&root.0))?;
        assert_eq!(
            (store.selected_projection_digest(objective, subject))?,
            Some(projection)
        );
        (store.revoke_projection(digest("revocation-id"), objective, subject, projection))?;
        assert_eq!(
            (store.selected_projection_digest(objective, subject))?,
            None
        );
    }

    let store = (NduProjectionStoreV1::open(&root.0))?;
    assert_eq!(
        (store.selected_projection_digest(objective, subject))?,
        None
    );
    assert_eq!((store.entries())?.len(), 3);
    Ok(())
}

#[test]
fn backup_restore_is_validated_before_replacing_live_state()
-> Result<(), Box<dyn std::error::Error>> {
    let source_root = TempRoot::new("backup-source")?;
    let target_root = TempRoot::new("backup-target")?;
    let objective = digest("objective");
    let subject = digest("subject");
    let projection = digest("projection");

    let backup = {
        let mut source = (NduProjectionStoreV1::open(&source_root.0))?;
        (source.append_projection(
            NduProjectionKindV1::Utility,
            digest("projection-id"),
            objective,
            subject,
            projection,
        ))?;
        (source.select_projection(digest("selection-id"), objective, subject, projection))?;
        (source.backup_bytes())?
    };

    let mut target = (NduProjectionStoreV1::open(&target_root.0))?;
    (target.restore_backup(&backup))?;
    assert_eq!(
        (target.selected_projection_digest(objective, subject))?,
        Some(projection)
    );

    let mut tampered = backup;
    let last = tampered.len() - 1;
    tampered[last] ^= 1;
    assert_eq!(
        target
            .restore_backup(&tampered)
            .expect_err("tampered backup must not replace live state"),
        NduProjectionStoreError::Journal(NduProjectionJournalError::CorruptEntryDigest)
    );
    assert_eq!(
        (target.selected_projection_digest(objective, subject))?,
        Some(projection)
    );
    Ok(())
}

#[test]
fn older_valid_backup_cannot_remove_a_later_revocation() -> Result<(), Box<dyn std::error::Error>> {
    let root = TempRoot::new("backup-regression")?;
    let objective = digest("objective");
    let subject = digest("subject");
    let projection = digest("projection");
    let mut store = (NduProjectionStoreV1::open(&root.0))?;
    (store.append_projection(
        NduProjectionKindV1::Preference,
        digest("projection-id"),
        objective,
        subject,
        projection,
    ))?;
    (store.select_projection(digest("selection-id"), objective, subject, projection))?;
    let old_backup = (store.backup_bytes())?;
    (store.revoke_projection(digest("revocation-id"), objective, subject, projection))?;
    assert_eq!(
        (store.selected_projection_digest(objective, subject))?,
        None
    );

    assert_eq!(
        store
            .restore_backup(&old_backup)
            .expect_err("backup rollback must not resurrect selection"),
        NduProjectionStoreError::BackupRegression
    );
    assert_eq!(
        (store.selected_projection_digest(objective, subject))?,
        None
    );
    Ok(())
}

#[test]
fn stale_uncommitted_temp_image_is_discarded_before_recovery()
-> Result<(), Box<dyn std::error::Error>> {
    let root = TempRoot::new("stale-temp")?;
    let mut temp = create_fixture_file(root.0.join(TEMP_FILE)).expect("create stale temp image");
    temp.write_all(b"uncommitted garbage")
        .expect("write stale temp image");
    temp.sync_all().expect("sync stale temp fixture");
    drop(temp);

    let store = (NduProjectionStoreV1::open(&root.0))?;
    assert!((store.entries())?.is_empty());
    assert!(!root.0.join(TEMP_FILE).exists());
    Ok(())
}

#[test]
fn concurrent_writer_is_rejected_while_owner_lock_is_live() -> Result<(), Box<dyn std::error::Error>>
{
    let root = TempRoot::new("writer-lock")?;
    let owner = (NduProjectionStoreV1::open(&root.0))?;
    let error = NduProjectionStoreV1::open(&root.0)
        .err()
        .expect("second writer must reject");
    assert_eq!(error, NduProjectionStoreError::Busy);
    drop(owner);
    (NduProjectionStoreV1::open(&root.0))?;
    Ok(())
}

#[test]
fn persistence_failpoints_reconcile_at_real_durability_boundaries()
-> Result<(), Box<dyn std::error::Error>> {
    for stage in [
        FaultStage::Write,
        FaultStage::FileSync,
        FaultStage::Rename,
        FaultStage::RenameAfterCommit,
        FaultStage::DirectorySync,
    ] {
        let root = TempRoot::new(match stage {
            FaultStage::Write => "fail-write",
            FaultStage::FileSync => "fail-file-sync",
            FaultStage::Rename => "fail-rename",
            FaultStage::RenameAfterCommit => "fail-rename-after-commit",
            FaultStage::DirectorySync => "fail-directory-sync",
        })?;
        {
            let store = (NduProjectionStoreV1::open(&root.0))?;
            drop(store);
        }

        let persistence = Arc::new(FaultPersistence {
            stage,
            real: FsProjectionPersistenceV1,
        });
        let mut store = (NduProjectionStoreV1::open_with_persistence(&root.0, persistence))?;
        let objective = digest("objective");
        let subject = digest("subject");
        let projection = digest("projection");

        let error = store
            .append_projection(
                NduProjectionKindV1::Preference,
                digest("projection-id"),
                objective,
                subject,
                projection,
            )
            .expect_err("injected persistence failure must surface");

        if matches!(
            stage,
            FaultStage::Rename | FaultStage::RenameAfterCommit | FaultStage::DirectorySync
        ) {
            assert_eq!(error, NduProjectionStoreError::Indeterminate);
            assert!(store.is_indeterminate());
            assert_eq!(
                store
                    .entries()
                    .expect_err("indeterminate handle must fail closed"),
                NduProjectionStoreError::Indeterminate
            );
        } else {
            assert_eq!(error, NduProjectionStoreError::Io(io::ErrorKind::Other));
            assert!(!store.is_indeterminate());
            assert!((store.entries())?.is_empty());
        }

        drop(store);
        let reopened = (NduProjectionStoreV1::open(&root.0))?;
        assert!(!reopened.is_indeterminate());
        if matches!(
            stage,
            FaultStage::RenameAfterCommit | FaultStage::DirectorySync
        ) {
            assert_eq!((reopened.entries())?.len(), 1);
        } else {
            assert!((reopened.entries())?.is_empty());
        }
    }
    Ok(())
}

#[cfg(unix)]
#[test]
fn symlinked_root_lock_and_journal_paths_fail_closed() -> Result<(), Box<dyn std::error::Error>> {
    let target_root = TempRoot::new("symlink-target")?;
    let target_file = target_root.0.join("outside-file");
    create_fixture_file(&target_file).expect("create symlink target");

    let root_link = std::env::temp_dir().join(format!(
        "hepta-ndu-root-link-{}-{}",
        std::process::id(),
        NONCE.fetch_add(1, Ordering::Relaxed)
    ));
    symlink(&target_root.0, &root_link).expect("create root symlink");
    assert_eq!(
        NduProjectionStoreV1::open(&root_link)
            .err()
            .expect("symlinked root must reject"),
        NduProjectionStoreError::Symlink
    );
    fs::remove_file(&root_link).expect("remove root symlink");

    let lock_root = TempRoot::new("symlink-lock")?;
    symlink(&target_file, lock_root.0.join(LOCK_FILE)).expect("create lock symlink");
    assert_eq!(
        NduProjectionStoreV1::open(&lock_root.0)
            .err()
            .expect("symlinked lock must reject"),
        NduProjectionStoreError::Symlink
    );

    let journal_root = TempRoot::new("symlink-journal")?;
    {
        let store = (NduProjectionStoreV1::open(&journal_root.0))?;
        drop(store);
    }
    fs::remove_file(journal_root.0.join(JOURNAL_FILE)).expect("remove journal fixture");
    symlink(&target_file, journal_root.0.join(JOURNAL_FILE)).expect("create journal symlink");
    assert_eq!(
        NduProjectionStoreV1::open(&journal_root.0)
            .err()
            .expect("symlinked journal must reject"),
        NduProjectionStoreError::Symlink
    );
    Ok(())
}

#[test]
fn oversized_sparse_image_is_rejected_before_unbounded_read() {
    let root = must(TempRoot::new("oversized-image"));
    let file = create_fixture_file(root.0.join(JOURNAL_FILE)).expect("create oversized fixture");
    let oversized = u64::try_from(MAX_BACKUP_BYTES)
        .expect("backup bound fits u64")
        .saturating_add(1);
    file.set_len(oversized).expect("extend sparse fixture");
    drop(file);

    assert_eq!(
        NduProjectionStoreV1::open(&root.0)
            .err()
            .expect("oversized image must reject"),
        NduProjectionStoreError::BackupTooLarge
    );
}

#[test]
fn full_capacity_envelope_preserves_revocation_and_restart_recovery() {
    let root = must(TempRoot::new("revocation-capacity"));
    let objective = digest("capacity-objective");
    let subject = digest("capacity-subject");
    let mut journal = NduProjectionJournalV1::new();

    for index in 0..(MAX_RECORDS / 2) {
        must(journal.append_projection(
            NduProjectionKindV1::Preference,
            digest(&format!("capacity-identity-{index}")),
            objective,
            subject,
            digest(&format!("capacity-projection-{index}")),
        ));
    }
    let mut file = create_fixture_file(root.0.join(JOURNAL_FILE)).expect("create capacity fixture");
    file.write_all(&journal.export_bytes())
        .expect("write capacity fixture");
    file.sync_all().expect("sync capacity fixture");
    drop(file);

    let first_projection = digest("capacity-projection-0");
    {
        let mut store = must(NduProjectionStoreV1::open(&root.0));
        assert_eq!(must(store.entries()).len(), MAX_RECORDS / 2);
        assert_eq!(
            store
                .select_projection_if_current(
                    digest("capacity-selection"),
                    objective,
                    subject,
                    None,
                    first_projection,
                )
                .expect_err("ordinary selection cannot consume reserved revocation capacity"),
            NduProjectionStoreError::Journal(
                NduProjectionJournalError::RevocationCapacityExhausted
            )
        );
        must(store.revoke_projection(
            digest("capacity-revocation"),
            objective,
            subject,
            first_projection,
        ));
    }

    let mut reopened = must(NduProjectionStoreV1::open(&root.0));
    assert_eq!(must(reopened.entries()).len(), MAX_RECORDS / 2 + 1);
    must(journal.revoke_projection(
        digest("capacity-revocation"),
        objective,
        subject,
        first_projection,
    ));
    for index in 1..(MAX_RECORDS / 2 - 2) {
        must(journal.revoke_projection(
            digest(&format!("capacity-revocation-{index}")),
            objective,
            subject,
            digest(&format!("capacity-projection-{index}")),
        ));
    }
    // The prefix fixture is semantic history, not a claim of 2048 disk writes.
    must(reopened.restore_backup(&journal.export_bytes()));
    drop(reopened);
    for index in (MAX_RECORDS / 2 - 2)..(MAX_RECORDS / 2) {
        let mut store = must(NduProjectionStoreV1::open(&root.0));
        let identity = digest(&format!("capacity-revocation-{index}"));
        let projection = digest(&format!("capacity-projection-{index}"));
        let expected = must(journal.revoke_projection(identity, objective, subject, projection));
        assert_eq!(
            must(store.revoke_projection(identity, objective, subject, projection)),
            expected
        );
        // Exact retry is idempotent even after the last available slot is used.
        assert_eq!(
            must(store.revoke_projection(identity, objective, subject, projection)),
            expected
        );
    }
    let reopened = must(NduProjectionStoreV1::open(&root.0));
    assert_eq!(must(reopened.entries()).len(), MAX_RECORDS);
    assert_eq!(must(reopened.entries()), journal.entries());
    assert_eq!(
        must(reopened.selected_projection_digest(objective, subject)),
        None
    );
}

#[test]
#[cfg(unix)]
fn real_store_records_busy_restore_reopen_and_indeterminate_failures() {
    let before = crate::operational_metrics_snapshot_v1();
    let root = must(TempRoot::new("observed"));
    let mut store = must(NduProjectionStoreV1::open(&root.0));
    assert!(matches!(
        NduProjectionStoreV1::open(&root.0),
        Err(NduProjectionStoreError::Busy)
    ));
    assert!(store.restore_backup(b"truncated").is_err());
    drop(store);
    let missing = root.0.join("missing");
    assert!(NduProjectionStoreV1::open(missing).is_err());
    let mut store = must(NduProjectionStoreV1::open_with_persistence(
        &root.0,
        Arc::new(FaultPersistence {
            stage: FaultStage::DirectorySync,
            real: FsProjectionPersistenceV1,
        }),
    ));
    assert_eq!(
        store.append_projection(
            NduProjectionKindV1::Preference,
            digest("observed-id"),
            digest("objective"),
            digest("subject"),
            digest("projection")
        ),
        Err(NduProjectionStoreError::Indeterminate)
    );
    let after = crate::operational_metrics_snapshot_v1();
    assert!(after.store_busy > before.store_busy);
    assert!(after.restore_failures > before.restore_failures);
    assert!(after.reopen_failures > before.reopen_failures);
    assert!(after.store_indeterminate > before.store_indeterminate);
}

#[cfg(unix)]
#[test]
fn durable_constructor_rejects_unsafe_mode_and_hardlinked_lock() {
    use std::os::unix::fs::PermissionsExt;
    let root = must(TempRoot::new("unsafe-mode"));
    must(fs::set_permissions(
        &root.0,
        fs::Permissions::from_mode(0o777),
    ));
    assert!(matches!(
        NduProjectionStoreV1::open_durable(&root.0),
        Err(NduProjectionStoreError::UnsafeOwnerPath)
    ));
    must(fs::set_permissions(
        &root.0,
        fs::Permissions::from_mode(0o700),
    ));
    must(create_fixture_file(root.0.join(LOCK_FILE)));
    must(fs::hard_link(root.0.join(LOCK_FILE), root.0.join("alias")));
    assert!(NduProjectionStoreV1::open_durable(&root.0).is_err());
}

#[cfg(unix)]
#[test]
fn replaced_directory_or_lock_fences_authoritative_state() {
    let parent = must(TempRoot::new("identity"));
    let root = parent.0.join("owner");
    must(fs::DirBuilder::new().mode(0o700).create(&root));
    let store = must(NduProjectionStoreV1::open_durable(&root));
    assert!(store.storage_ready());
    must(fs::rename(&root, parent.0.join("old")));
    must(fs::DirBuilder::new().mode(0o700).create(&root));
    must(create_fixture_file(root.join(LOCK_FILE)));
    assert!(!store.storage_ready());
    assert_eq!(
        store.backup_bytes(),
        Err(NduProjectionStoreError::OwnershipChanged)
    );
    drop(store);
    let store = must(NduProjectionStoreV1::open_durable(&root));
    must(fs::rename(root.join(LOCK_FILE), root.join("old-lock")));
    must(create_fixture_file(root.join(LOCK_FILE)));
    assert_eq!(
        store.entries(),
        Err(NduProjectionStoreError::OwnershipChanged)
    );
}

#[cfg(unix)]
#[test]
fn permission_change_after_open_blocks_before_write() {
    use std::os::unix::fs::PermissionsExt;
    let root = must(TempRoot::new("permission-change"));
    let mut store = must(NduProjectionStoreV1::open_durable(&root.0));
    let before = must(store.backup_bytes());
    must(fs::set_permissions(
        &root.0,
        fs::Permissions::from_mode(0o777),
    ));
    assert!(
        store
            .append_projection(
                NduProjectionKindV1::Utility,
                digest("id"),
                digest("objective"),
                digest("subject"),
                digest("payload")
            )
            .is_err()
    );
    assert!(!store.storage_ready());
    must(fs::set_permissions(
        &root.0,
        fs::Permissions::from_mode(0o700),
    ));
    assert_eq!(must(store.backup_bytes()), before);
}

#[test]
fn exact_replay_and_identical_restore_do_not_rewrite_snapshot() {
    let root = must(TempRoot::new("replay-no-write"));
    let mut store = must(NduProjectionStoreV1::open_durable(&root.0));
    let entry = must(store.append_projection(
        NduProjectionKindV1::Utility,
        digest("id"),
        digest("objective"),
        digest("subject"),
        digest("payload"),
    ));
    let before = must(store.backup_bytes());
    store.persistence = Arc::new(FaultPersistence {
        stage: FaultStage::Write,
        real: FsProjectionPersistenceV1,
    });
    assert_eq!(
        must(store.append_projection(
            NduProjectionKindV1::Utility,
            digest("id"),
            digest("objective"),
            digest("subject"),
            digest("payload")
        )),
        entry
    );
    must(store.restore_backup(&before));
    assert_eq!(must(store.backup_bytes()), before);
    assert!(store.storage_ready());
}

#[test]
fn bounded_mutational_fuzz_rejects_every_single_bit_record_corruption() {
    let root = must(TempRoot::new("fuzz-image"));
    let mut store = must(NduProjectionStoreV1::open_durable(&root.0));
    must(store.append_projection(
        NduProjectionKindV1::Utility,
        digest("identity"),
        digest("objective"),
        digest("subject"),
        digest("payload"),
    ));
    let bytes = must(store.backup_bytes());
    for index in 0..bytes.len() {
        for bit in 0..8 {
            let mut changed = bytes.clone();
            changed[index] ^= 1 << bit;
            assert!(
                NduProjectionJournalV1::reopen(&changed).is_err(),
                "corruption accepted at {index}:{bit}"
            );
        }
    }
    assert_eq!(must(store.backup_bytes()), bytes);
}

#[test]
fn live_image_loss_rejects_cached_reads_retries_and_new_writes() {
    for damage in 0..4 {
        for boundary in 0..6 {
            let root = must(TempRoot::new("live-image-loss"));
            let mut store = must(NduProjectionStoreV1::open(&root.0));
            must(store.append_projection(
                NduProjectionKindV1::Preference,
                digest("id"),
                digest("objective"),
                digest("subject"),
                digest("payload"),
            ));
            let original = must(store.backup_bytes());
            let mut damaged = original.clone();
            match damage {
                0 => {
                    damaged.truncate(damaged.len() - 1);
                }
                1 => {
                    damaged[20] ^= 1;
                }
                2 => {
                    damaged.push(0);
                }
                _ => {
                    let mut replacement = NduProjectionJournalV1::new();
                    must(replacement.append_projection(
                        NduProjectionKindV1::Preference,
                        digest("other-id"),
                        digest("objective"),
                        digest("subject"),
                        digest("payload"),
                    ));
                    damaged = replacement.export_bytes();
                }
            }
            write_fixture_file(root.0.join(JOURNAL_FILE), &damaged).expect("inject storage damage");
            let rejected = match boundary {
                0 => store.entries().is_err(),
                1 => store
                    .selected_projection_digest(digest("objective"), digest("subject"))
                    .is_err(),
                2 => store.backup_bytes().is_err(),
                3 => store
                    .append_projection(
                        NduProjectionKindV1::Preference,
                        digest("id"),
                        digest("objective"),
                        digest("subject"),
                        digest("payload"),
                    )
                    .is_err(),
                4 => store
                    .append_projection(
                        NduProjectionKindV1::Preference,
                        digest("new-id"),
                        digest("objective"),
                        digest("subject"),
                        digest("new-payload"),
                    )
                    .is_err(),
                _ => store.restore_backup(&original).is_err(),
            };
            assert!(rejected, "damage={damage}, boundary={boundary}");
            assert_eq!(
                fs::read(root.0.join(JOURNAL_FILE)).expect("read damaged image"),
                damaged
            );
            write_fixture_file(root.0.join(JOURNAL_FILE), original)
                .expect("restore bytes externally");
            assert!(!store.storage_ready(), "corruption must latch until reopen");
            assert!(store.is_indeterminate());
        }
    }
}

#[cfg(unix)]
#[test]
fn missing_symlink_and_fifo_live_images_poison_without_blocking() {
    use std::os::unix::fs::FileTypeExt;

    for damage in 0..3 {
        let root = must(TempRoot::new("live-image-kind"));
        let store = must(NduProjectionStoreV1::open(&root.0));
        let original = must(store.backup_bytes());
        let path = root.0.join(JOURNAL_FILE);
        fs::remove_file(&path).expect("remove image");
        match damage {
            0 => {}
            1 => symlink(root.0.join("missing-target"), &path).expect("symlink image"),
            _ => {
                // rustix does not expose mknodat on Apple targets. Preserve the
                // same FIFO fixture through the system's mkfifo utility.
                #[cfg(target_vendor = "apple")]
                {
                    let status = std::process::Command::new("/usr/bin/mkfifo")
                        .args(["-m", "600"])
                        .arg(&path)
                        .status()
                        .expect("create FIFO fixture");
                    assert!(status.success(), "FIFO fixture creation failed");
                }
                #[cfg(not(target_vendor = "apple"))]
                {
                    rustix::fs::mknodat(
                        rustix::fs::CWD,
                        &path,
                        rustix::fs::FileType::Fifo,
                        rustix::fs::Mode::RUSR | rustix::fs::Mode::WUSR,
                        0,
                    )
                    .expect("fifo image");
                }
                assert!(
                    fs::symlink_metadata(&path)
                        .expect("stat fifo image")
                        .file_type()
                        .is_fifo(),
                    "replacement must be a FIFO"
                );
            }
        }
        assert!(store.entries().is_err());
        assert!(store.is_indeterminate());
        if damage != 0 {
            fs::remove_file(&path).expect("remove replacement");
        }
        write_fixture_file(&path, original).expect("restore image");
        assert!(!store.storage_ready());
    }
}

#[test]
fn full_image_verification_observation_at_capacity() {
    let root = must(TempRoot::new("live-image-cost"));
    let mut journal = NduProjectionJournalV1::new();
    for index in 0..(MAX_RECORDS / 2) {
        let identity = digest(&format!("projection-{index}"));
        let subject = digest(&format!("subject-{index}"));
        let projection = digest(&format!("payload-{index}"));
        must(journal.append_projection(
            NduProjectionKindV1::Preference,
            identity,
            digest("objective"),
            subject,
            projection,
        ));
        must(journal.revoke_projection(
            digest(&format!("revoke-{index}")),
            digest("objective"),
            subject,
            projection,
        ));
    }
    let bytes = journal.export_bytes();
    write_fixture_file(root.0.join(JOURNAL_FILE), &bytes).expect("write full image");
    let store = must(NduProjectionStoreV1::open(&root.0));
    let start = std::time::Instant::now();
    for _ in 0..20 {
        assert_eq!(must(store.entries()).len(), MAX_RECORDS);
    }
    eprintln!(
        "NDU full-image check: bytes={}, records={}, 20_reads_micros={}",
        bytes.len(),
        MAX_RECORDS,
        start.elapsed().as_micros()
    );
}
