use super::*;
use codex_utils_absolute_path::test_support::PathExt;
use pretty_assertions::assert_eq;
use std::fs::OpenOptions;
use std::io::Seek;
use std::io::SeekFrom;

#[path = "sqlite_recovery_windows_test_support.rs"]
mod support;

use support::Fixture;

#[test]
fn windows_namespace_spellings_retain_the_same_private_identity() -> anyhow::Result<()> {
    let fixture = Fixture::new()?;
    let configured_database = fixture.config.home().join("recovery.sqlite3");
    assert_ne!(fixture.home, fixture.config.home());
    assert_eq!(
        windows_recovery::canonical_parent(&fixture.home)?,
        fixture.home
    );
    assert_eq!(
        windows_recovery::canonical_parent(fixture.config.home())?,
        fixture.home
    );
    fixture
        .config
        .prepare_private_bootstrap_database(&fixture.database)?;
    fixture
        .config
        .prepare_private_bootstrap_database(&configured_database)?;
    std::fs::write(&fixture.database, b"same retained private identity")?;
    for path in [&fixture.database, &configured_database] {
        SqliteConfig::validate_private_recovery_file(path)?;
        fixture.config.sync_private_recovery_file(path)?;
    }
    SqliteConfig::sync_private_recovery_directory(fixture.config.home())?;
    let canonical = fixture
        .config
        .bind_existing_recovery_database(&fixture.database)?;
    let configured = fixture
        .config
        .bind_existing_recovery_database(&configured_database)?;
    assert_eq!(
        canonical.inner.database.snapshot,
        configured.inner.database.snapshot
    );
    canonical.revalidate_for(&fixture.config)?;
    configured.revalidate_for(&fixture.config)?;
    assert!(
        OpenOptions::new()
            .write(true)
            .open(&configured_database)
            .is_err()
    );
    assert_eq!(
        std::fs::read(&configured_database)?,
        b"same retained private identity"
    );
    Ok(())
}

#[test]
fn windows_configured_copy_target_preserves_canonical_source_and_existing_alias()
-> anyhow::Result<()> {
    let fixture = Fixture::new()?;
    let bytes: Vec<u8> = (0..70_001_usize).map(|index| (index % 251) as u8).collect();
    fixture.write(&fixture.database, &bytes)?;
    let configured_database = fixture.config.home().join("recovery.sqlite3");
    let guard = fixture
        .config
        .bind_existing_recovery_database(&fixture.database)?;
    assert!(
        fixture
            .config
            .materialize_identity_bound_recovery_copy(&guard, &configured_database)
            .is_err()
    );
    assert_eq!(std::fs::read(&fixture.database)?, bytes);
    guard.verify_inspection_unchanged()?;
    let target = fixture.config.home().join("candidate.sqlite3");
    fixture
        .config
        .materialize_identity_bound_recovery_copy(&guard, &target)?;
    assert_eq!(std::fs::read(&target)?, bytes);
    assert_eq!(std::fs::read(&fixture.database)?, bytes);
    Ok(())
}

#[test]
fn windows_namespace_admission_rejects_other_directories_and_device_paths() -> anyhow::Result<()> {
    let fixture = Fixture::new()?;
    let other = Fixture::new()?;
    other.write(&other.database, b"different private directory")?;
    let other_configured = other.config.home().join("recovery.sqlite3");
    for path in [&other.database, &other_configured] {
        assert_eq!(
            fixture.config.prepare_private_bootstrap_database(path),
            Err(SqliteRecoveryError::Indeterminate)
        );
        assert!(matches!(
            fixture.config.bind_existing_recovery_database(path),
            Err(SqliteRecoveryError::Indeterminate)
        ));
    }
    // PathBuf::join normalizes `..` when its base has a verbatim prefix.
    // Preserve the raw traversal spelling so this remains a refusal test.
    let mut traversal = fixture.home.as_os_str().to_os_string();
    traversal.push(r"\..");
    let traversal = std::path::PathBuf::from(traversal);
    assert!(matches!(
        traversal.components().next_back(),
        Some(std::path::Component::ParentDir)
    ));
    for path in [
        std::path::PathBuf::from("relative"),
        std::path::PathBuf::from(r"C:relative"),
        std::path::PathBuf::from(r"\\.\C:\"),
        std::path::PathBuf::from(r"\\?\GLOBALROOT\Device\HarddiskVolume1"),
        traversal,
    ] {
        assert_eq!(
            windows_recovery::canonical_parent(&path),
            Err(SqliteRecoveryError::Indeterminate)
        );
    }
    assert_eq!(
        std::fs::read(&other.database)?,
        b"different private directory"
    );
    Ok(())
}

#[test]
fn windows_configured_namespace_does_not_hide_a_junction() -> anyhow::Result<()> {
    let fixture = Fixture::new()?;
    let destination = fixture.home.join("destination");
    SqliteConfig::prepare_private_recovery_directory(&destination)?;
    let destination_database = destination.join("original.sqlite3");
    fixture.write(
        &destination_database,
        b"junction destination remains unchanged",
    )?;
    let junction = fixture.home.join("junction");
    support::junction(&junction, &destination)?;
    let configured_junction = fixture.config.home().join("junction");
    let config = SqliteConfig::new_for_testing(configured_junction.as_path().abs());
    assert_eq!(
        windows_recovery::canonical_parent(&configured_junction),
        Err(SqliteRecoveryError::Indeterminate)
    );
    assert_eq!(
        config.prepare_private_bootstrap_database(&configured_junction.join("new.sqlite3")),
        Err(SqliteRecoveryError::Indeterminate)
    );
    assert!(matches!(
        config.bind_existing_recovery_database(&configured_junction.join("original.sqlite3")),
        Err(SqliteRecoveryError::Indeterminate)
    ));
    assert!(!destination.join("new.sqlite3").try_exists()?);
    assert_eq!(
        std::fs::read(&destination_database)?,
        b"junction destination remains unchanged"
    );
    std::fs::remove_dir(&junction)?;
    Ok(())
}

#[tokio::test]
async fn windows_cold_image_is_read_only_and_reconnects_to_the_same_copy() -> anyhow::Result<()> {
    let fixture = Fixture::new()?;
    fixture
        .config
        .prepare_private_bootstrap_database(&fixture.database)?;
    let source = fixture
        .config
        .open_durable_evidence_pool(&fixture.database)
        .await?;
    sqlx::query("CREATE TABLE fact(value TEXT); INSERT INTO fact VALUES ('original')")
        .execute(&source)
        .await?;
    source.close().await;
    let original = std::fs::read(&fixture.database)?;
    let guard = fixture
        .config
        .bind_existing_recovery_database(&fixture.database)?;
    let pool = fixture
        .config
        .open_cold_image_read_only_pool(&guard)
        .await?;
    assert_eq!(std::fs::read(&fixture.database)?, original);
    sqlx::query("PRAGMA query_only = OFF")
        .execute(&pool)
        .await?;
    assert!(
        sqlx::query("UPDATE fact SET value = 'mutated'")
            .execute(&pool)
            .await
            .is_err()
    );
    // The guard intentionally denies write/delete sharing until released.
    // The already-captured cold image owns its bytes independently afterward.
    drop(guard);
    std::fs::write(&fixture.database, b"replaced source bytes")?;
    pool.acquire().await?.close().await?;
    let fact: String = sqlx::query_scalar("SELECT value FROM fact")
        .fetch_one(&pool)
        .await?;
    assert_eq!(fact, "original");
    pool.close().await;
    Ok(())
}

#[tokio::test]
async fn windows_retained_handles_do_not_grant_a_recovery_writer_or_path_pool() -> anyhow::Result<()>
{
    let fixture = Fixture::new()?;
    fixture.write(&fixture.database, b"retained database bytes")?;
    let before = std::fs::read(&fixture.database)?;
    let guard = fixture
        .config
        .bind_existing_recovery_database(&fixture.database)?;
    guard.verify_inspection_unchanged()?;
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
    let legacy = fixture
        .config
        .open_existing_durable_evidence_pool(&fixture.database)
        .await;
    assert!(legacy.is_err());
    assert_eq!(std::fs::read(&fixture.database)?, before);
    guard.verify_inspection_unchanged()?;
    Ok(())
}

#[test]
fn windows_guard_blocks_write_delete_and_rejects_a_new_sidecar() -> anyhow::Result<()> {
    let fixture = Fixture::new()?;
    fixture.write(&fixture.database, b"retained database bytes")?;
    let guard = fixture
        .config
        .bind_existing_recovery_database(&fixture.database)?;
    assert!(
        OpenOptions::new()
            .write(true)
            .open(&fixture.database)
            .is_err()
    );
    assert!(std::fs::rename(&fixture.database, fixture.home.join("replacement.sqlite3")).is_err());
    assert!(std::fs::remove_file(&fixture.database).is_err());
    guard.verify_inspection_unchanged()?;
    fixture.write(&sqlite_sidecar_path(&fixture.database, "-wal"), b"late WAL")?;
    assert_eq!(
        guard.verify_inspection_unchanged(),
        Err(SqliteRecoveryError::Indeterminate)
    );
    let target = fixture.home.join("must-not-exist.sqlite3");
    assert_eq!(
        fixture
            .config
            .materialize_identity_bound_recovery_copy(&guard, &target),
        Err(SqliteRecoveryError::Indeterminate)
    );
    assert!(!target.try_exists()?);
    Ok(())
}

#[test]
fn windows_retained_reads_preserve_shared_offsets_and_copy_the_complete_bundle()
-> anyhow::Result<()> {
    let fixture = Fixture::new()?;
    let database: Vec<u8> = (0..262_144_usize)
        .map(|index| (index % 251) as u8)
        .collect();
    fixture.write(&fixture.database, &database)?;
    for (suffix, bytes) in [
        ("-wal", b"complete WAL".as_slice()),
        ("-shm", b"retained SHM only".as_slice()),
        ("-journal", b"complete rollback".as_slice()),
    ] {
        fixture.write(&sqlite_sidecar_path(&fixture.database, suffix), bytes)?;
    }
    let guard = fixture
        .config
        .bind_existing_recovery_database(&fixture.database)?;
    let mut shared_position = guard.inner.database.descriptor.try_clone()?;
    shared_position.seek(SeekFrom::Start(17))?;
    std::thread::scope(|scope| -> anyhow::Result<()> {
        let mut readers = Vec::new();
        for index in 0..8_usize {
            let retained = guard.clone();
            let expected = &database;
            readers.push(scope.spawn(move || -> std::io::Result<()> {
                let offset = index * 1021;
                let mut actual = vec![0; 70_001];
                retained
                    .inner
                    .database
                    .read_exact_at(&mut actual, offset as u64)?;
                assert_eq!(actual, expected[offset..offset + actual.len()]);
                Ok(())
            }));
        }
        for reader in readers {
            reader
                .join()
                .map_err(|_| anyhow::anyhow!("retained reader panicked"))??;
        }
        Ok(())
    })?;
    assert_eq!(shared_position.stream_position()?, 17);
    guard.verify_inspection_unchanged()?;
    let target = fixture.home.join("candidate.sqlite3");
    fixture
        .config
        .materialize_identity_bound_recovery_copy(&guard, &target)?;
    assert_eq!(std::fs::read(&target)?, database);
    assert_eq!(
        std::fs::read(sqlite_sidecar_path(&target, "-wal"))?,
        b"complete WAL"
    );
    assert_eq!(
        std::fs::read(sqlite_sidecar_path(&target, "-journal"))?,
        b"complete rollback"
    );
    assert!(!sqlite_sidecar_path(&target, "-shm").try_exists()?);
    assert_eq!(std::fs::read(&fixture.database)?, database);
    assert_eq!(
        std::fs::read(sqlite_sidecar_path(&fixture.database, "-shm"))?,
        b"retained SHM only"
    );
    Ok(())
}

#[test]
fn windows_binding_rejects_existing_writers_hardlinks_and_nonprivate_acls() -> anyhow::Result<()> {
    let fixture = Fixture::new()?;
    fixture.write(&fixture.database, b"private evidence")?;
    let writer = OpenOptions::new().write(true).open(&fixture.database)?;
    assert!(matches!(
        fixture
            .config
            .bind_existing_recovery_database(&fixture.database),
        Err(SqliteRecoveryError::Indeterminate)
    ));
    drop(writer);
    let alias = fixture.home.join("alias.sqlite3");
    std::fs::hard_link(&fixture.database, &alias)?;
    assert!(matches!(
        fixture
            .config
            .bind_existing_recovery_database(&fixture.database),
        Err(SqliteRecoveryError::Indeterminate)
    ));
    std::fs::remove_file(&alias)?;
    let guard = fixture
        .config
        .bind_existing_recovery_database(&fixture.database)?;
    guard.verify_inspection_unchanged()?;
    support::grant_everyone_access(&fixture.database)?;
    assert_eq!(
        guard.verify_inspection_unchanged(),
        Err(SqliteRecoveryError::Indeterminate)
    );
    drop(guard);
    assert!(matches!(
        fixture
            .config
            .bind_existing_recovery_database(&fixture.database),
        Err(SqliteRecoveryError::Indeterminate)
    ));
    assert_eq!(std::fs::read(&fixture.database)?, b"private evidence");
    Ok(())
}

#[test]
fn windows_junctions_cannot_redirect_bootstrap_or_recovery() -> anyhow::Result<()> {
    let fixture = Fixture::new()?;
    let destination = fixture.home.join("destination");
    SqliteConfig::prepare_private_recovery_directory(&destination)?;
    let destination_database = destination.join("original.sqlite3");
    fixture.write(&destination_database, b"destination is unchanged")?;
    let junction = fixture.home.join("junction");
    support::junction(&junction, &destination)?;
    assert_eq!(
        SqliteConfig::prepare_private_recovery_directory(&junction),
        Err(SqliteRecoveryError::Indeterminate)
    );
    assert_eq!(
        SqliteConfig::prepare_private_recovery_directory(&junction.join("new")),
        Err(SqliteRecoveryError::Indeterminate)
    );
    assert!(!destination.join("new").try_exists()?);
    let redirected = junction.join("original.sqlite3");
    let redirected_config = SqliteConfig::new_for_testing(junction.as_path().abs());
    assert!(matches!(
        redirected_config.bind_existing_recovery_database(&redirected),
        Err(SqliteRecoveryError::Indeterminate)
    ));
    assert_eq!(
        SqliteConfig::validate_private_recovery_file(&redirected),
        Err(SqliteRecoveryError::Indeterminate)
    );
    assert_eq!(
        std::fs::read(&destination_database)?,
        b"destination is unchanged"
    );
    std::fs::remove_dir(&junction)?;
    Ok(())
}

#[test]
fn windows_copy_preserves_existing_targets_and_rejects_identity_only_oversize() -> anyhow::Result<()>
{
    let fixture = Fixture::new()?;
    fixture.write(&fixture.database, b"source evidence")?;
    let target = fixture.home.join("candidate.sqlite3");
    fixture.write(&target, b"previous candidate")?;
    let guard = fixture
        .config
        .bind_existing_recovery_database(&fixture.database)?;
    assert!(
        fixture
            .config
            .materialize_identity_bound_recovery_copy(&guard, &target)
            .is_err()
    );
    assert_eq!(std::fs::read(&target)?, b"previous candidate");
    assert_eq!(std::fs::read(&fixture.database)?, b"source evidence");
    guard.verify_inspection_unchanged()?;
    drop(guard);
    OpenOptions::new()
        .write(true)
        .open(&fixture.database)?
        .set_len(content::MAX_FILE_BYTES + 1)?;
    let guard = fixture
        .config
        .bind_existing_recovery_database(&fixture.database)?;
    assert_eq!(
        guard.verify_inspection_unchanged(),
        Err(SqliteRecoveryError::Unavailable)
    );
    let fresh = fixture.home.join("oversize.sqlite3");
    assert_eq!(
        fixture
            .config
            .materialize_identity_bound_recovery_copy(&guard, &fresh),
        Err(SqliteRecoveryError::Unavailable)
    );
    assert!(!fresh.try_exists()?);
    Ok(())
}
