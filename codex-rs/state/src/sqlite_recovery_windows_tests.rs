//! Windows retained recovery sources are real private files, never a path-based
//! SQLite recovery writer. These cases run only with the Windows backend.

use super::*;
use crate::runtime::test_support::unique_temp_dir;
use codex_utils_absolute_path::test_support::PathExt;
use codex_utils_path::create_private_state_child;
use codex_utils_path::create_private_state_directory;
use pretty_assertions::assert_eq;
use std::io::Write;

struct Fixture {
    // Field drop order releases the no-delete-sharing directory before cleanup.
    directory: File,
    config: SqliteConfig,
    _cleanup: scopeguard::ScopeGuard<PathBuf, fn(PathBuf)>,
}

fn remove_fixture(path: PathBuf) {
    let _ = std::fs::remove_dir_all(path);
}

fn fixture() -> anyhow::Result<Fixture> {
    let path = unique_temp_dir();
    let cleanup = scopeguard::guard(path.clone(), remove_fixture as fn(PathBuf));
    let directory = create_private_state_directory(&path)?;
    let config = SqliteConfig::new_for_testing(path.as_path().abs());
    Ok(Fixture {
        directory,
        config,
        _cleanup: cleanup,
    })
}

impl Fixture {
    fn write_private(&self, name: &str, bytes: &[u8]) -> anyhow::Result<PathBuf> {
        let mut file = create_private_state_child(&self.directory, name)?;
        file.write_all(bytes)?;
        file.sync_all()?;
        drop(file);
        self.directory.sync_all()?;
        Ok(self.config.home().join(name))
    }
}

fn set_cursor(object: &RetainedObject, position: u64) -> std::io::Result<()> {
    let mut file = &object.descriptor;
    file.seek(SeekFrom::Start(position))?;
    Ok(())
}

fn cursor(object: &RetainedObject) -> std::io::Result<u64> {
    let mut file = &object.descriptor;
    file.stream_position()
}

#[test]
fn windows_recovery_copies_exact_bundle_without_shm_or_source_writes_and_keeps_cursors()
-> anyhow::Result<()> {
    let fixture = fixture()?;
    let database = fixture.write_private("source.sqlite3", b"retained database bytes")?;
    let wal = fixture.write_private("source.sqlite3-wal", b"retained WAL bytes")?;
    let shm = fixture.write_private("source.sqlite3-shm", b"retained SHM bytes")?;
    let journal = fixture.write_private("source.sqlite3-journal", b"retained journal bytes")?;
    let expected = [
        std::fs::read(&database)?,
        std::fs::read(&wal)?,
        std::fs::read(&shm)?,
        std::fs::read(&journal)?,
    ];
    let guard = fixture.config.bind_existing_recovery_database(&database)?;
    let shared = guard.clone();
    assert!(Arc::ptr_eq(&guard.inner, &shared.inner));
    let objects =
        std::iter::once(&guard.inner.database).chain(guard.inner.sidecars.iter().filter_map(
            |sidecar| match sidecar {
                RetainedOptionalObject::Absent(_) => None,
                RetainedOptionalObject::Present(object) => Some(object),
            },
        ));
    for object in objects {
        set_cursor(object, /*position*/ 3)?;
        let mut retained = &object.descriptor;
        assert!(retained.write_all(b"forbidden").is_err());
        assert!(retained.set_len(/*size*/ 0).is_err());
        assert_eq!(cursor(object)?, 3);
    }
    shared.verify_inspection_unchanged()?;
    let target = fixture.config.home().join("candidate.sqlite3");
    fixture
        .config
        .materialize_identity_bound_recovery_copy(&shared, &target)?;
    assert_eq!(std::fs::read(&target)?, expected[0]);
    assert_eq!(
        std::fs::read(super::super::sqlite_sidecar_path(&target, "-wal"))?,
        expected[1]
    );
    assert_eq!(
        std::fs::read(super::super::sqlite_sidecar_path(&target, "-journal"))?,
        expected[3]
    );
    assert!(!super::super::sqlite_sidecar_path(&target, "-shm").exists());
    for (path, bytes) in [&database, &wal, &shm, &journal].into_iter().zip(&expected) {
        assert_eq!(&std::fs::read(path)?, bytes);
    }
    // Candidate creation intentionally changes the parent's directory metadata.
    // Compare source handles and bytes, not the old parent snapshot after writes.
    for object in
        std::iter::once(&guard.inner.database).chain(guard.inner.sidecars.iter().filter_map(
            |sidecar| match sidecar {
                RetainedOptionalObject::Absent(_) => None,
                RetainedOptionalObject::Present(object) => Some(object),
            },
        ))
    {
        assert_eq!(windows_file_state(&object.descriptor)?, object.snapshot);
        assert_eq!(cursor(object)?, 3);
    }
    assert_eq!(cursor(&shared.inner.database)?, 3);
    Ok(())
}

#[test]
fn windows_recovery_failed_eof_read_restores_the_shared_retained_cursor() -> anyhow::Result<()> {
    let fixture = fixture()?;
    let database = fixture.write_private("source.sqlite3", b"retained cursor fixture")?;
    let guard = fixture.config.bind_existing_recovery_database(&database)?;
    set_cursor(&guard.inner.database, /*position*/ 3)?;
    let mut beyond_end = [0_u8; 4];
    let error = guard
        .inner
        .database
        .read_exact_at(&mut beyond_end, guard.inner.database.snapshot.length - 2)
        .expect_err("a partial read must report EOF");
    assert_eq!(error.kind(), std::io::ErrorKind::UnexpectedEof);
    assert_eq!(cursor(&guard.inner.database)?, 3);
    // Clones must serialize the same physical file pointer, including when
    // independent retained reads are interleaved on two actual threads.
    std::thread::scope(|scope| {
        let readers: Vec<_> = (0..2)
            .map(|_| {
                let shared = guard.clone();
                scope.spawn(move || -> std::io::Result<()> {
                    for _ in 0..16 {
                        let mut bytes = [0_u8; 8];
                        shared
                            .inner
                            .database
                            .read_exact_at(&mut bytes, /*offset*/ 0)?;
                        assert_eq!(&bytes, b"retained");
                    }
                    Ok(())
                })
            })
            .collect();
        for reader in readers {
            reader.join().expect("retained reader thread")?;
        }
        Ok::<_, std::io::Error>(())
    })?;
    assert_eq!(cursor(&guard.inner.database)?, 3);
    guard.verify_inspection_unchanged()?;
    Ok(())
}

#[test]
fn windows_recovery_rejects_same_length_content_drift_and_new_sidecar() -> anyhow::Result<()> {
    {
        let fixture = fixture()?;
        let original = b"original payload";
        let changed = b"modified payload";
        assert_eq!(original.len(), changed.len());
        let database = fixture.write_private("source.sqlite3", original)?;
        let guard = fixture.config.bind_existing_recovery_database(&database)?;
        let mut writer = open_private_state_child(
            &fixture.directory,
            "source.sqlite3",
            PrivateFileAccess::Write,
        )?;
        writer.write_all(changed)?;
        writer.sync_all()?;
        drop(writer);
        assert_eq!(std::fs::metadata(&database)?.len(), original.len() as u64);
        assert_eq!(
            guard.verify_inspection_unchanged(),
            Err(SqliteRecoveryError::Indeterminate)
        );
        assert_eq!(
            guard.inner.database.verify_copied_bytes(changed),
            Err(SqliteRecoveryError::Indeterminate)
        );
        let target = fixture.config.home().join("refused.sqlite3");
        assert_eq!(
            fixture
                .config
                .materialize_identity_bound_recovery_copy(&guard, &target),
            Err(SqliteRecoveryError::Indeterminate)
        );
        assert!(!target.exists());
    }
    {
        let fixture = fixture()?;
        let database = fixture.write_private("source.sqlite3", b"original payload")?;
        let guard = fixture.config.bind_existing_recovery_database(&database)?;
        assert!(matches!(
            &guard.inner.sidecars[0],
            RetainedOptionalObject::Absent(_)
        ));
        fixture.write_private("source.sqlite3-wal", b"new WAL evidence")?;
        assert_eq!(
            guard.inner.sidecars[0].revalidate(),
            Err(SqliteRecoveryError::Indeterminate)
        );
        assert_eq!(
            guard.verify_inspection_unchanged(),
            Err(SqliteRecoveryError::Indeterminate)
        );
        let target = fixture.config.home().join("refused.sqlite3");
        assert_eq!(
            fixture
                .config
                .materialize_identity_bound_recovery_copy(&guard, &target),
            Err(SqliteRecoveryError::Indeterminate)
        );
        assert!(!target.exists());
        assert_eq!(std::fs::read(&database)?, b"original payload");
    }
    Ok(())
}

#[test]
fn windows_recovery_rejects_identical_replacement_and_hardlinked_source() -> anyhow::Result<()> {
    {
        let fixture = fixture()?;
        let bytes = b"same retained payload";
        let database = fixture.write_private("source.sqlite3", bytes)?;
        let guard = fixture.config.bind_existing_recovery_database(&database)?;
        std::fs::rename(&database, fixture.config.home().join("saved.sqlite3"))?;
        fixture.write_private("source.sqlite3", bytes)?;
        let replacement = open_private_state_child(
            &fixture.directory,
            "source.sqlite3",
            PrivateFileAccess::Read,
        )?;
        assert!(!codex_utils_path::same_file_handles(
            &guard.inner.database.descriptor,
            &replacement
        )?);
        assert_eq!(std::fs::read(&database)?, bytes);
        assert_eq!(
            guard.inner.database.revalidate(),
            Err(SqliteRecoveryError::Indeterminate)
        );
        let target = fixture.config.home().join("refused.sqlite3");
        assert_eq!(
            fixture
                .config
                .materialize_identity_bound_recovery_copy(&guard, &target),
            Err(SqliteRecoveryError::Indeterminate)
        );
        assert!(!target.exists());
    }
    {
        let fixture = fixture()?;
        let database = fixture.write_private("source.sqlite3", b"single-link source")?;
        let guard = fixture.config.bind_existing_recovery_database(&database)?;
        std::fs::hard_link(
            &database,
            fixture.config.home().join("source-alias.sqlite3"),
        )?;
        assert_eq!(
            windows_file_state(&guard.inner.database.descriptor)?.links,
            2
        );
        assert_eq!(
            guard.inner.database.revalidate(),
            Err(SqliteRecoveryError::Indeterminate)
        );
        assert_eq!(
            guard.verify_inspection_unchanged(),
            Err(SqliteRecoveryError::Indeterminate)
        );
        let target = fixture.config.home().join("refused.sqlite3");
        assert_eq!(
            fixture
                .config
                .materialize_identity_bound_recovery_copy(&guard, &target),
            Err(SqliteRecoveryError::Indeterminate)
        );
        assert!(!target.exists());
    }
    Ok(())
}

#[test]
fn windows_recovery_oversized_identity_guard_cannot_materialize() -> anyhow::Result<()> {
    let fixture = fixture()?;
    let database = fixture.write_private("source.sqlite3", b"")?;
    let file = open_private_state_child(
        &fixture.directory,
        "source.sqlite3",
        PrivateFileAccess::Write,
    )?;
    file.set_len(super::super::content::MAX_FILE_BYTES + 1)?;
    file.sync_all()?;
    drop(file);
    let guard = fixture.config.bind_existing_recovery_database(&database)?;
    assert_eq!(
        guard.inner.database.snapshot.length,
        super::super::content::MAX_FILE_BYTES + 1
    );
    assert!(guard.inner.database.content_digest.is_none());
    set_cursor(&guard.inner.database, /*position*/ 3)?;
    assert_eq!(
        guard.verify_inspection_unchanged(),
        Err(SqliteRecoveryError::Unavailable)
    );
    let target = fixture.config.home().join("refused.sqlite3");
    assert_eq!(
        fixture
            .config
            .materialize_identity_bound_recovery_copy(&guard, &target),
        Err(SqliteRecoveryError::Unavailable)
    );
    assert!(!target.exists());
    assert_eq!(cursor(&guard.inner.database)?, 3);
    Ok(())
}

#[tokio::test]
async fn windows_cold_image_remains_read_only_after_source_deletion_and_real_reconnect()
-> anyhow::Result<()> {
    let fixture = fixture()?;
    let database = fixture.write_private("source.sqlite3", b"")?;
    let writer = fixture.config.open_durable_evidence_pool(&database).await?;
    sqlx::query("CREATE TABLE retained_value (value INTEGER NOT NULL)")
        .execute(&writer)
        .await?;
    sqlx::query("INSERT INTO retained_value VALUES (37)")
        .execute(&writer)
        .await?;
    writer.close().await;
    fixture
        .config
        .checkpoint_private_recovery_database(&database)
        .await?;
    for suffix in ["-wal", "-shm", "-journal"] {
        assert!(!super::super::sqlite_sidecar_path(&database, suffix).exists());
    }
    let source = std::fs::read(&database)?;
    let guard = fixture.config.bind_existing_recovery_database(&database)?;
    set_cursor(&guard.inner.database, /*position*/ 3)?;
    let pool = fixture
        .config
        .open_cold_image_read_only_pool(&guard)
        .await?;
    let value: i64 = sqlx::query_scalar("SELECT value FROM retained_value")
        .fetch_one(&pool)
        .await?;
    assert_eq!(value, 37);
    assert!(
        sqlx::query("INSERT INTO retained_value VALUES (99)")
            .execute(&pool)
            .await
            .is_err()
    );
    // READONLY belongs to the SQLite deserialized image, so toggling the
    // connection's advisory query_only setting must not create a write path.
    sqlx::query("PRAGMA query_only=OFF").execute(&pool).await?;
    assert!(
        sqlx::query("INSERT INTO retained_value VALUES (99)")
            .execute(&pool)
            .await
            .is_err()
    );
    assert_eq!(std::fs::read(&database)?, source);
    assert_eq!(cursor(&guard.inner.database)?, 3);
    let connection = pool.acquire().await?;
    drop(guard);
    std::fs::remove_file(&database)?;
    assert!(!database.exists());
    connection.close().await?;
    // This checkout creates a new SQLite connection from the retained immutable
    // memory bundle. The original filesystem path no longer exists to reopen.
    let values: Vec<i64> = sqlx::query_scalar("SELECT value FROM retained_value ORDER BY value")
        .fetch_all(&pool)
        .await?;
    assert_eq!(values, vec![37]);
    assert!(
        sqlx::query("INSERT INTO retained_value VALUES (99)")
            .execute(&pool)
            .await
            .is_err()
    );
    assert!(!database.exists());
    pool.close().await;
    Ok(())
}
