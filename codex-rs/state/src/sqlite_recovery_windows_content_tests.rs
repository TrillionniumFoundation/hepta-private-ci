use super::Fixture;
use anyhow::Context as _;
use pretty_assertions::assert_eq;
use std::io::Seek;
use std::io::SeekFrom;

#[tokio::test]
async fn retained_windows_cold_image_accepts_verbatim_source_without_mutation() -> anyhow::Result<()>
{
    let fixture = Fixture::new()?;
    let path = fixture.home.join("cold.sqlite3");
    let source = fixture.sqlite.open_durable_evidence_pool(&path).await?;
    sqlx::query("CREATE TABLE fact(value TEXT); INSERT INTO fact VALUES ('original')")
        .execute(&source)
        .await?;
    source.close().await;
    let canonical = path.canonicalize()?;
    assert_ne!(canonical.parent(), Some(fixture.sqlite.home()));
    let original = std::fs::File::open(&canonical)?;
    let snapshot =
        super::super::identity::snapshot(&original, super::super::ObjectKind::PrivateFile)?;
    let bytes = std::fs::read(&canonical)?;
    let guard = fixture
        .sqlite
        .bind_existing_recovery_database(&canonical)
        .context("bind canonical cold-image source under normalized SQLite home")?;
    let other = Fixture::new()?;
    assert!(matches!(
        other.sqlite.open_cold_image_read_only_pool(&guard).await,
        Err(super::super::SqliteRecoveryError::Indeterminate)
    ));
    let pool = fixture
        .sqlite
        .open_cold_image_read_only_pool(&guard)
        .await
        .context("open the same retained canonical cold image")?;
    let value: String = sqlx::query_scalar("SELECT value FROM fact")
        .fetch_one(&pool)
        .await?;
    assert_eq!(value, "original");
    sqlx::query("PRAGMA query_only = OFF")
        .execute(&pool)
        .await?;
    assert!(
        sqlx::query("UPDATE fact SET value = 'mutated'")
            .execute(&pool)
            .await
            .is_err()
    );
    pool.close().await;
    guard.verify_inspection_unchanged()?;
    assert_eq!(std::fs::read(&canonical)?, bytes);
    assert_eq!(
        super::super::identity::snapshot(&original, super::super::ObjectKind::PrivateFile)?,
        snapshot
    );
    assert_eq!(
        super::super::identity::snapshot(
            &std::fs::File::open(&canonical)?,
            super::super::ObjectKind::PrivateFile
        )?,
        snapshot
    );
    Ok(())
}

#[test]
fn retained_windows_reads_restore_cursor_after_success_and_short_read() -> anyhow::Result<()> {
    let fixture = Fixture::new()?;
    let guard = fixture
        .sqlite
        .bind_existing_recovery_database(&fixture.path)?;
    let object = &guard.inner.database;
    let mut cursor = &object.descriptor;
    cursor.seek(SeekFrom::Start(7))?;
    guard.verify_inspection_unchanged()?;
    assert_eq!(cursor.stream_position()?, 7);
    let mut bytes = vec![0; b"original database bytes".len()];
    object.read_exact_at(&mut bytes, /*offset*/ 0)?;
    assert_eq!(bytes, b"original database bytes");
    assert_eq!(cursor.stream_position()?, 7);
    bytes.push(0);
    assert!(object.read_exact_at(&mut bytes, /*offset*/ 0).is_err());
    assert_eq!(cursor.stream_position()?, 7);
    guard.verify_inspection_unchanged()?;
    assert_eq!(cursor.stream_position()?, 7);
    Ok(())
}

#[test]
fn retained_windows_guard_clones_preserve_shared_cursor() -> anyhow::Result<()> {
    let fixture = Fixture::bundle()?;
    let guard = fixture
        .sqlite
        .bind_existing_recovery_database(&fixture.path)?;
    let mut cursor = &guard.inner.database.descriptor;
    cursor.seek(SeekFrom::Start(3))?;
    let left = guard.clone();
    let right = guard.clone();
    let left_thread = std::thread::spawn(move || left.verify_inspection_unchanged());
    let right_thread = std::thread::spawn(move || right.verify_inspection_unchanged());
    // Join both workers before returning so neither outlives the owned fixture.
    let left_result = left_thread.join();
    let right_result = right_thread.join();
    left_result
        .map_err(|_| anyhow::anyhow!("left verification thread panicked"))?
        .context("left verification")?;
    right_result
        .map_err(|_| anyhow::anyhow!("right verification thread panicked"))?
        .context("right verification")?;
    assert_eq!(cursor.stream_position()?, 3);
    guard.verify_inspection_unchanged()?;
    assert_eq!(cursor.stream_position()?, 3);
    Ok(())
}
