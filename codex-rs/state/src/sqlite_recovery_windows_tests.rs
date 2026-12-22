use super::super::ExistingSqliteRecoveryGuard;
use super::super::sqlite_sidecar_path;
use super::*;
use crate::runtime::test_support::unique_temp_dir;
use codex_utils_absolute_path::test_support::PathExt;
use codex_utils_path::create_private_state_child;
use codex_utils_path::create_private_state_directory;
use pretty_assertions::assert_eq;
use std::collections::BTreeMap;
use std::fs::FileTimes;
use std::io::Write;
use std::path::PathBuf;

struct Fixture {
    home: PathBuf,
    database: PathBuf,
    config: SqliteConfig,
}

impl Fixture {
    fn new(sidecars: &[&str]) -> anyhow::Result<Self> {
        let home = unique_temp_dir();
        let directory = create_private_state_directory(&home)?;
        let home = home.canonicalize()?;
        let database = home.join("recovery.sqlite3");
        let mut main = create_private_state_child(&directory, "recovery.sqlite3")?;
        main.write_all(b"original bounded database bytes")?;
        main.sync_all()?;
        for suffix in sidecars {
            let mut sidecar =
                create_private_state_child(&directory, &format!("recovery.sqlite3{suffix}"))?;
            sidecar.write_all(suffix.as_bytes())?;
            sidecar.sync_all()?;
        }
        let config = SqliteConfig::new_for_testing(home.as_path().abs());
        Ok(Self {
            home,
            database,
            config,
        })
    }

    fn bind(&self) -> Result<ExistingSqliteRecoveryGuard, SqliteRecoveryError> {
        self.config.bind_existing_recovery_database(&self.database)
    }

    fn bytes(&self) -> anyhow::Result<BTreeMap<PathBuf, Vec<u8>>> {
        std::fs::read_dir(&self.home)?
            .map(|entry| {
                let path = entry?.path();
                Ok((path.clone(), std::fs::read(path)?))
            })
            .collect()
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.home);
    }
}

#[tokio::test]
async fn complete_bundle_retains_handles_and_legacy_writers_stay_unavailable() -> anyhow::Result<()>
{
    let fixture = Fixture::new(&["-wal", "-shm", "-journal"])?;
    assert_ne!(fixture.config.home(), fixture.home.as_path());
    let before = fixture.bytes()?;
    let guard = fixture.bind()?;
    guard.verify_inspection_unchanged()?;
    assert_eq!(fixture.bytes()?, before);
    assert!(std::fs::rename(&fixture.home, fixture.home.with_extension("moved")).is_err());
    assert!(matches!(
        fixture.config.open_immutable_recovery_pool(&guard).await,
        Err(SqliteRecoveryError::Unavailable)
    ));
    assert!(matches!(
        fixture
            .config
            .open_identity_bound_durable_evidence_pool(guard.clone())
            .await,
        Err(SqliteRecoveryError::Unavailable)
    ));
    guard.verify_inspection_unchanged()?;
    assert_eq!(fixture.bytes()?, before);
    Ok(())
}

#[test]
fn byte_identical_replacement_does_not_rebind_the_retained_file() -> anyhow::Result<()> {
    let fixture = Fixture::new(&[])?;
    let guard = fixture.bind()?;
    let bytes = std::fs::read(&fixture.database)?;
    std::fs::rename(&fixture.database, fixture.home.join("original.sqlite3"))?;
    let directory = open_existing_private_state_directory(&fixture.home)?;
    let mut replacement = create_private_state_child(&directory, "recovery.sqlite3")?;
    replacement.write_all(&bytes)?;
    replacement.sync_all()?;
    assert_eq!(std::fs::read(&fixture.database)?, bytes);
    assert_ne!(
        FileSnapshot::validated(&replacement, ObjectKind::PrivateFile)?.file_id,
        guard.inner.database.snapshot.file_id,
    );
    assert_eq!(
        guard.inner.database.revalidate(),
        Err(SqliteRecoveryError::Indeterminate),
    );
    assert_eq!(
        guard.verify_inspection_unchanged(),
        Err(SqliteRecoveryError::Indeterminate),
    );
    Ok(())
}

#[test]
fn restored_metadata_does_not_hide_changed_retained_bytes() -> anyhow::Result<()> {
    let fixture = Fixture::new(&[])?;
    let guard = fixture.bind()?;
    let directory = open_existing_private_state_directory(&fixture.home)?;
    let mut writer =
        open_private_state_child(&directory, "recovery.sqlite3", PrivateFileAccess::Write)?;
    let original_time = writer.metadata()?.modified()?;
    let changed = vec![b'!'; guard.inner.database.snapshot.length as usize];
    writer.write_all(&changed)?;
    writer.sync_all()?;
    writer.set_times(FileTimes::new().set_modified(original_time))?;
    // The same native identity, size, creation time, attributes and restored
    // modification time still do not authenticate the retained content.
    assert_eq!(
        FileSnapshot::validated(&writer, ObjectKind::PrivateFile)?,
        guard.inner.database.snapshot,
    );
    assert_eq!(
        guard.inner.database.revalidate_content(),
        Err(SqliteRecoveryError::Indeterminate),
    );
    assert_eq!(std::fs::read(&fixture.database)?, changed);
    Ok(())
}

#[test]
fn every_file_role_rejects_hardlinks_without_repair() -> anyhow::Result<()> {
    for suffix in ["", "-wal", "-shm", "-journal"] {
        let fixture = Fixture::new(&["-wal", "-shm", "-journal"])?;
        let target = sqlite_sidecar_path(&fixture.database, suffix);
        std::fs::hard_link(&target, fixture.home.join("alias"))?;
        let before = fixture.bytes()?;
        assert!(matches!(
            fixture.bind(),
            Err(SqliteRecoveryError::Indeterminate)
        ));
        assert_eq!(fixture.bytes()?, before);
    }
    Ok(())
}

#[test]
fn absent_sidecars_cannot_appear_after_binding() -> anyhow::Result<()> {
    for (index, suffix) in ["-wal", "-shm", "-journal"].into_iter().enumerate() {
        let fixture = Fixture::new(&[])?;
        let guard = fixture.bind()?;
        let directory = open_existing_private_state_directory(&fixture.home)?;
        create_private_state_child(&directory, &format!("recovery.sqlite3{suffix}"))?;
        let before = fixture.bytes()?;
        assert_eq!(
            guard.inner.sidecars[index].revalidate(),
            Err(SqliteRecoveryError::Indeterminate),
        );
        assert_eq!(
            guard.verify_inspection_unchanged(),
            Err(SqliteRecoveryError::Indeterminate),
        );
        assert_eq!(fixture.bytes()?, before);
    }
    Ok(())
}

#[test]
fn parallel_guard_reads_restore_the_retained_cursor() -> anyhow::Result<()> {
    let fixture = Fixture::new(&[])?;
    let guard = fixture.bind()?;
    (&guard.inner.database.descriptor).seek(SeekFrom::Start(7))?;
    std::thread::scope(|scope| {
        let workers: Vec<_> = (0..4)
            .map(|_| {
                let guard = guard.clone();
                scope.spawn(move || {
                    for _ in 0..8 {
                        guard
                            .verify_inspection_unchanged()
                            .expect("unchanged bundle");
                    }
                })
            })
            .collect();
        for worker in workers {
            worker.join().expect("reader finishes");
        }
    });
    assert_eq!((&guard.inner.database.descriptor).stream_position()?, 7);
    let mut too_long = vec![0; guard.inner.database.snapshot.length as usize + 1];
    assert_eq!(
        guard
            .inner
            .database
            .read_exact_at(&mut too_long, 0)
            .unwrap_err()
            .kind(),
        io::ErrorKind::UnexpectedEof,
    );
    assert_eq!((&guard.inner.database.descriptor).stream_position()?, 7);
    Ok(())
}

#[test]
fn materialization_copies_exact_retained_bundle_and_never_overwrites() -> anyhow::Result<()> {
    let fixture = Fixture::new(&["-wal", "-shm", "-journal"])?;
    let before = fixture.bytes()?;
    let guard = fixture.bind()?;
    let candidate = fixture.home.join("candidate.sqlite3");
    fixture
        .config
        .materialize_identity_bound_recovery_copy(&guard, &candidate)?;
    for suffix in ["", "-wal", "-journal"] {
        assert_eq!(
            std::fs::read(sqlite_sidecar_path(&candidate, suffix))?,
            before[&sqlite_sidecar_path(&fixture.database, suffix)],
        );
    }
    assert!(!sqlite_sidecar_path(&candidate, "-shm").exists());
    for (path, bytes) in before {
        assert_eq!(std::fs::read(path)?, bytes);
    }
    let existing = fixture.bytes()?;
    // A fresh guard accounts for our legitimate creation of candidate entries.
    let guard = fixture.bind()?;
    assert!(
        fixture
            .config
            .materialize_identity_bound_recovery_copy(&guard, &candidate)
            .is_err()
    );
    assert_eq!(fixture.bytes()?, existing);
    Ok(())
}

#[test]
fn alternate_data_streams_are_not_admitted_as_sqlite_files() -> anyhow::Result<()> {
    let fixture = Fixture::new(&[])?;
    let original = std::fs::read(&fixture.database)?;
    let stream = fixture.home.join("recovery.sqlite3:hidden");
    std::fs::write(&stream, b"real NTFS named stream")?;
    assert!(matches!(
        fixture.config.bind_existing_recovery_database(&stream),
        Err(SqliteRecoveryError::Indeterminate)
    ));
    assert!(matches!(
        fixture.config.prepare_private_bootstrap_database(&stream),
        Err(SqliteRecoveryError::Indeterminate)
    ));
    let guard = fixture.bind()?;
    assert!(
        fixture
            .config
            .materialize_identity_bound_recovery_copy(&guard, &stream)
            .is_err()
    );
    // A nonexistent stream must also be rejected before creation; merely
    // refusing an existing stream could be the create-new collision guard.
    let missing_stream = fixture.home.join("recovery.sqlite3:not-created");
    assert!(matches!(
        File::open(&missing_stream),
        Err(error) if error.kind() == io::ErrorKind::NotFound
    ));
    assert_eq!(
        fixture
            .config
            .materialize_identity_bound_recovery_copy(&guard, &missing_stream),
        Err(SqliteRecoveryError::Indeterminate),
    );
    assert!(matches!(
        File::open(&missing_stream),
        Err(error) if error.kind() == io::ErrorKind::NotFound
    ));
    assert_eq!(std::fs::read(&stream)?, b"real NTFS named stream");
    assert_eq!(std::fs::read(&fixture.database)?, original);
    Ok(())
}

#[test]
fn partially_written_copy_is_registered_before_cleanup() -> anyhow::Result<()> {
    let fixture = Fixture::new(&[])?;
    let before = fixture.bytes()?;
    let parent = open_existing_private_state_directory(&fixture.home)?;
    let candidate = fixture.home.join("partial.sqlite3");
    let mut created = CreatedFiles::new(&parent);
    let file = created.create(&candidate)?;
    file.write_all(b"partial data before a failed stage")?;
    assert_eq!(created.files.len(), 1);
    assert_eq!(
        std::fs::read(&candidate)?,
        b"partial data before a failed stage"
    );
    created.cleanup()?;
    assert_eq!(fixture.bytes()?, before);
    Ok(())
}

#[test]
fn failed_copy_cleanup_preserves_replacement_and_moved_original() -> anyhow::Result<()> {
    let fixture = Fixture::new(&[])?;
    let parent = open_existing_private_state_directory(&fixture.home)?;
    let candidate = fixture.home.join("candidate.sqlite3");
    let mut created = CreatedFiles::new(&parent);
    created.write(&candidate, b"owned copy bytes")?;
    std::fs::rename(&candidate, fixture.home.join("moved-original"))?;
    let mut replacement = create_private_state_child(&parent, "candidate.sqlite3")?;
    replacement.write_all(b"another operation's object")?;
    replacement.sync_all()?;
    let before = fixture.bytes()?;
    assert_eq!(created.cleanup(), Err(SqliteRecoveryError::Indeterminate));
    assert_eq!(fixture.bytes()?, before);
    Ok(())
}

#[test]
fn sidecar_creation_failure_cleans_only_files_created_by_this_copy() -> anyhow::Result<()> {
    let fixture = Fixture::new(&["-wal"])?;
    let parent = open_existing_private_state_directory(&fixture.home)?;
    let mut existing = create_private_state_child(&parent, "candidate.sqlite3-wal")?;
    existing.write_all(b"preexisting unrelated sidecar")?;
    existing.sync_all()?;
    let before = fixture.bytes()?;
    let guard = fixture.bind()?;
    assert_eq!(
        fixture.config.materialize_identity_bound_recovery_copy(
            &guard,
            &fixture.home.join("candidate.sqlite3"),
        ),
        Err(SqliteRecoveryError::Indeterminate),
    );
    assert_eq!(fixture.bytes()?, before);
    Ok(())
}
