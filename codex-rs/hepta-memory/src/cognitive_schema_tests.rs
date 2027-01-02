//! Independently derive the schema from compiled migrations, never owner bytes.
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;

use super::*;

#[tokio::test]
async fn compiled_migrations_match_schema_oracle_and_weakened_trigger_is_rejected() {
    // Keep the independently migrated fixture separate from owner database bytes.
    let temp = tempfile::tempdir().expect("schema fixture directory");
    let home = AbsolutePathBuf::try_from(temp.path().canonicalize().expect("fixture path"))
        .expect("absolute fixture path");
    let pool = SqliteConfig::new_for_testing(home)
        .open_durable_evidence_pool(&temp.path().join("schema-oracle.sqlite"))
        .await
        .expect("reference SQLite");
    MIGRATOR.run(&pool).await.expect("compiled migration chain");
    // Recovery and startup share one canonical schema inventory. A migration
    // adding a logical table must bind its contents, not silently ignore it.
    let actual: Vec<String> = sqlx::query_scalar(
        "SELECT name FROM pragma_table_list WHERE schema = 'main' AND type IN ('table', 'virtual') AND name NOT LIKE 'sqlite_%' ORDER BY name",
    ).fetch_all(&pool).await.expect("canonical table inventory");
    let mut expected: Vec<String> = REQUIRED_SCHEMA_OBJECTS
        .iter()
        .filter(|&(_, kind)| *kind == "table")
        .map(|(name, _)| (*name).to_owned())
        .collect();
    expected.push("_sqlx_migrations".to_owned());
    expected.sort();
    assert_eq!(actual, expected);
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("owner");
    sqlx::query(
        "INSERT INTO cognitive_meta (singleton, schema_version, owner_agent_id) VALUES (1, ?, ?)",
    )
    .bind(i64::from(COGNITIVE_SCHEMA_VERSION))
    .bind(owner.as_str())
    .execute(&pool)
    .await
    .expect("owner metadata");
    verify_store(&pool, &owner)
        .await
        .expect("compiled schema must open");
    sqlx::raw_sql("DROP TRIGGER source_ledger_no_update; CREATE TRIGGER source_ledger_no_update BEFORE UPDATE ON source_ledger WHEN 0 BEGIN SELECT RAISE(ABORT, 'disabled guard'); END;")
        .execute(&pool).await.expect("tamper reference trigger");
    assert!(
        matches!(verify_store(&pool, &owner).await, Err(CognitiveStoreError::Corrupt(message)) if message.contains("schema definition oracle mismatch"))
    );
    pool.close().await;
}

async fn assert_original_schema_selection(pool: &SqlitePool) {
    let batched = read_required_schema_objects(pool)
        .await
        .expect("bounded schema batch");
    assert_eq!(
        batched.len(),
        148,
        "the reviewed required schema inventory with the appended proof guard"
    );
    for ((name, _), row) in REQUIRED_SCHEMA_OBJECTS.iter().zip(batched) {
        // This is the original production statement, including its unordered
        // first-row selection when a table and trigger share a name.
        let original = sqlx::query("SELECT type, sql FROM sqlite_schema WHERE name = ?")
            .bind(name)
            .fetch_optional(pool)
            .await
            .expect("original per-object lookup")
            .map(|row| {
                (
                    row.try_get::<String, _>("type").expect("original type"),
                    row.try_get::<Option<String>, _>("sql")
                        .expect("original SQL"),
                )
            });
        let actual = row
            .try_get::<Option<i64>, _>("schema_rowid")
            .expect("selected schema row identity")
            .map(|_| {
                (
                    row.try_get::<String, _>("type").expect("batched type"),
                    row.try_get::<Option<String>, _>("sql")
                        .expect("batched SQL"),
                )
            });
        assert_eq!(actual, original, "required schema object {name}");
    }
}

#[tokio::test]
async fn batched_schema_lookup_preserves_extra_same_name_missing_and_wrong_class() {
    let temp = tempfile::tempdir().expect("schema selection directory");
    let home = AbsolutePathBuf::try_from(temp.path().canonicalize().expect("fixture path"))
        .expect("absolute fixture path");
    let pool = SqliteConfig::new_for_testing(home)
        .open_durable_evidence_pool(&temp.path().join("schema-selection.sqlite"))
        .await
        .expect("reference SQLite");
    MIGRATOR.run(&pool).await.expect("compiled migration chain");
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13").expect("owner");
    sqlx::query(
        "INSERT INTO cognitive_meta (singleton, schema_version, owner_agent_id) VALUES (1, ?, ?)",
    )
    .bind(i64::from(COGNITIVE_SCHEMA_VERSION))
    .bind(owner.as_str())
    .execute(&pool)
    .await
    .expect("owner metadata");
    assert_original_schema_selection(&pool).await;
    verify_store(&pool, &owner)
        .await
        .expect("original schema oracle");

    sqlx::raw_sql(
        "CREATE TRIGGER cognitive_meta AFTER INSERT ON memory_heads BEGIN SELECT 1; END;
         CREATE INDEX schema_batch_extra_index ON memory_heads(revision);",
    )
    .execute(&pool)
    .await
    .expect("legal extra objects including a same-name trigger");
    let same_name: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM sqlite_schema WHERE name = 'cognitive_meta'")
            .fetch_one(&pool)
            .await
            .expect("actual duplicate name");
    assert_eq!(same_name, 2);
    assert_original_schema_selection(&pool).await;
    verify_store(&pool, &owner)
        .await
        .expect("preserve original required-only oracle with extra objects");

    sqlx::query("DROP INDEX kg_projection_generation_semantics_digest_lookup")
        .execute(&pool)
        .await
        .expect("remove required index");
    assert_original_schema_selection(&pool).await;
    assert!(matches!(
        verify_store(&pool, &owner).await,
        Err(CognitiveStoreError::Corrupt(message))
            if message == "required cognitive schema object `kg_projection_generation_semantics_digest_lookup` is missing"
    ));
    sqlx::query(
        "CREATE VIEW kg_projection_generation_semantics_digest_lookup AS SELECT 1 AS value",
    )
    .execute(&pool)
    .await
    .expect("same required name with the wrong class");
    assert_original_schema_selection(&pool).await;
    assert!(matches!(
        verify_store(&pool, &owner).await,
        Err(CognitiveStoreError::Corrupt(message))
            if message == "required cognitive schema object `kg_projection_generation_semantics_digest_lookup` has the wrong definition class"
    ));
    pool.close().await;
}

#[path = "cognitive_federation_migration_tests.rs"]
mod federation_terminal;

#[cfg(unix)]
#[tokio::test]
async fn first_generation_wal_uses_private_file_permissions() -> std::io::Result<()> {
    use std::os::unix::fs::MetadataExt;

    let directory = canonical_database_test_directory()?;
    let path = directory.path().join(COGNITIVE_DB_FILENAME);
    create_private_initial_database(&path).expect("atomically create private initial database");
    let sqlite_home =
        AbsolutePathBuf::try_from(directory.path().to_path_buf()).expect("absolute SQLite home");
    let pool = SqliteConfig::from_sqlite_home(sqlite_home)
        .open_durable_evidence_pool(&path)
        .await
        .expect("open the real WAL/FULL SQLite pool");
    sqlx::query("CREATE TABLE private_wal_probe (value INTEGER NOT NULL)")
        .execute(&pool)
        .await
        .expect("create test table through WAL");
    sqlx::query("INSERT INTO private_wal_probe (value) VALUES (1)")
        .execute(&pool)
        .await
        .expect("append through WAL");

    let mut wal_name = path.as_os_str().to_os_string();
    wal_name.push("-wal");
    let wal = PathBuf::from(wal_name);
    assert!(wal.exists(), "a live WAL must exist during the test");
    for file in [&path, &wal] {
        let metadata = fs::symlink_metadata(file).expect("private SQLite file");
        assert!(metadata.file_type().is_file(), "no symlink or special file");
        assert_eq!(metadata.nlink(), 1, "no hard-linked SQLite file");
        assert_eq!(metadata.mode() & 0o7777, 0o600, "private SQLite mode");
    }
    let mut shm_name = path.as_os_str().to_os_string();
    shm_name.push("-shm");
    let shm = PathBuf::from(shm_name);
    if shm.exists() {
        let metadata = fs::symlink_metadata(&shm).expect("shared-memory sidecar");
        assert_eq!(metadata.mode() & 0o7777, 0o600, "private SHM mode");
        assert_eq!(metadata.nlink(), 1, "no hard-linked SHM");
    }
    pool.close().await;
    Ok(())
}

#[cfg(unix)]
#[test]
fn private_initialization_never_replaces_existing_database() -> std::io::Result<()> {
    let directory = canonical_database_test_directory()?;
    let path = directory.path().join(COGNITIVE_DB_FILENAME);
    fs::write(&path, b"retained-existing-bytes").expect("existing data");
    use std::os::unix::fs::PermissionsExt;
    fs::set_permissions(&path, fs::Permissions::from_mode(0o600))
        .expect("prepare valid existing database");
    let before = fs::metadata(&path).expect("original metadata");
    create_private_initial_database(&path).expect("preserve existing database");
    let after = fs::metadata(&path).expect("retained metadata");
    use std::os::unix::fs::MetadataExt;
    assert_eq!(before.ino(), after.ino(), "existing inode is not replaced");
    assert_eq!(
        fs::read(&path).expect("original contents"),
        b"retained-existing-bytes"
    );
    Ok(())
}
