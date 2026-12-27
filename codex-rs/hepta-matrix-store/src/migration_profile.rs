//! Exact original-profile upgrade; SQLx remains the only migration-history writer.

use sqlx::Row;
use sqlx::SqlSafeStr;
use sqlx::SqlitePool;
use sqlx::migrate::Migration;
use sqlx::migrate::MigrationType;
use sqlx::migrate::Migrator;

use super::MatrixDurableError;
use super::unavailable;

pub(super) fn original_profile() -> Result<Migrator, MatrixDurableError> {
    let mut migrations = super::MIGRATOR
        .iter()
        .filter(|migration| migration.version <= 16)
        .cloned()
        .collect::<Vec<_>>();
    migrations.extend([
        Migration::new(
            17,
            "matrix turn recovery".into(),
            MigrationType::Simple,
            include_str!("../migration_compat/0017_matrix_turn_recovery.sql").into_sql_str(),
            /*no_tx*/ false,
        ),
        Migration::new(
            18,
            "matrix active redaction quarantine".into(),
            MigrationType::Simple,
            include_str!("../migration_compat/0018_matrix_active_redaction_quarantine.sql")
                .into_sql_str(),
            /*no_tx*/ false,
        ),
    ]);
    for (source_version, version) in [(17, 19), (18, 20)] {
        let source = super::MIGRATOR
            .iter()
            .find(|migration| migration.version == source_version)
            .ok_or(MatrixDurableError::Corrupt)?;
        let mut migration = source.clone();
        migration.version = version;
        migrations.push(migration);
    }
    migrations.push(Migration::new(
        21,
        "align original quarantine views".into(),
        MigrationType::Simple,
        include_str!("../migration_compat/0021_align_original_quarantine_views.sql").into_sql_str(),
        /*no_tx*/ false,
    ));
    let source = super::MIGRATOR
        .iter()
        .find(|migration| migration.version == 21)
        .ok_or(MatrixDurableError::Corrupt)?;
    let mut migration = source.clone();
    migration.version = 22;
    migrations.push(migration);
    Ok(Migrator::with_migrations(migrations))
}

pub(super) async fn run(pool: &SqlitePool) -> Result<(), MatrixDurableError> {
    let has_history: i64 = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM sqlite_schema
                       WHERE type = 'table' AND name = '_sqlx_migrations')",
    )
    .fetch_one(pool)
    .await
    .map_err(unavailable)?;
    if has_history == 0 {
        return super::MIGRATOR
            .run(pool)
            .await
            .map_err(|_| MatrixDurableError::Unavailable);
    }
    let original = original_profile()?;
    let original_17 = original
        .iter()
        .find(|migration| migration.version == 17)
        .ok_or(MatrixDurableError::Corrupt)?;
    let stored_17: Option<Vec<u8>> =
        sqlx::query_scalar("SELECT checksum FROM _sqlx_migrations WHERE version = 17")
            .fetch_optional(pool)
            .await
            .map_err(unavailable)?;
    if stored_17.as_deref() != Some(original_17.checksum.as_ref()) {
        // New/current databases retain the original canonical migrator, including
        // its dirty/missing/version/checksum rejection. Unknown hashes are not legacy.
        return super::MIGRATOR
            .run(pool)
            .await
            .map_err(|_| MatrixDurableError::Unavailable);
    }

    // SQLite's Migrate::lock is a no-op. Hold the real writer transaction across
    // profile revalidation and all upgrade steps; SQLx uses nested savepoints.
    let mut transaction = pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .map_err(unavailable)?;
    let applied =
        sqlx::query("SELECT version, success, checksum FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&mut *transaction)
            .await
            .map_err(unavailable)?;
    let common_prefix_len = original
        .iter()
        .take_while(|migration| migration.version < 17)
        .count();
    if applied.len() <= common_prefix_len || applied.len() > original.iter().len() {
        return Err(MatrixDurableError::Corrupt);
    }
    for (row, expected) in applied.iter().zip(original.iter()) {
        let version: i64 = row.try_get("version").map_err(unavailable)?;
        let success: bool = row.try_get("success").map_err(unavailable)?;
        let checksum: Vec<u8> = row.try_get("checksum").map_err(unavailable)?;
        if version != expected.version
            || !success
            || checksum.as_slice() != expected.checksum.as_ref()
        {
            return Err(MatrixDurableError::Corrupt);
        }
    }
    // Validate each object that the upgrade will replace before changing it.
    // Additional unrelated schema objects are not silently removed.
    let expected = super::schema_objects(
        original
            .iter()
            .filter(|migration| migration.version <= 18)
            .map(|migration| migration.sql.as_str()),
    )?;
    let last: i64 = applied
        .last()
        .ok_or(MatrixDurableError::Corrupt)?
        .try_get("version")
        .map_err(unavailable)?;
    let mut replaced = Vec::new();
    if last < 21 {
        replaced.extend([
            "matrix_visible_inbox_events_v2",
            "matrix_actionable_inbox_dispatches_v2",
            "matrix_sendable_outbox_v2",
        ]);
        if last >= 18 {
            replaced.extend([
                "matrix_unquarantined_inbox_events_v2",
                "matrix_unquarantined_inbox_dispatches_v2",
                "matrix_unquarantined_outbox_v2",
            ]);
        }
    }
    if last < 22 {
        replaced.push("matrix_turn_recovery");
    }
    for name in replaced {
        let (expected_type, expected_sql) =
            expected.get(name).ok_or(MatrixDurableError::Corrupt)?;
        let row = sqlx::query("SELECT type, sql FROM sqlite_schema WHERE name = ?")
            .bind(name)
            .fetch_optional(&mut *transaction)
            .await
            .map_err(unavailable)?
            .ok_or(MatrixDurableError::Corrupt)?;
        let actual_type: String = row.try_get("type").map_err(unavailable)?;
        let actual_sql: String = row.try_get("sql").map_err(unavailable)?;
        if actual_type != *expected_type
            || super::normalized_schema_sql(&actual_sql)
                != super::normalized_schema_sql(expected_sql)
        {
            return Err(MatrixDurableError::Corrupt);
        }
    }
    original
        .run(&mut *transaction)
        .await
        .map_err(|_| MatrixDurableError::Unavailable)?;
    transaction.commit().await.map_err(unavailable)
}
