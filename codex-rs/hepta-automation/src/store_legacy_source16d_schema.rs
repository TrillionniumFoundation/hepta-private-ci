//! Compare the complete historical catalog against the exact compiled SQL.

use codex_state::SqliteConfig;
use sqlx::SqliteConnection;
use sqlx::migrate::Migrate;

use crate::AutomationError;

use super::SOURCE_MIGRATOR;
use super::SourceHistory;

type Catalog = Vec<(String, String, String, Option<String>)>;

pub(super) async fn qualify(
    connection: &mut SqliteConnection,
    history: &SourceHistory,
) -> Result<(), AutomationError> {
    let expected_version = if history.bridged() { 27_i64 } else { 20_i64 };
    let version: i64 =
        sqlx::query_scalar("SELECT schema_version FROM automation_meta WHERE singleton = 1")
            .fetch_one(&mut *connection)
            .await
            .map_err(|_| AutomationError::Corrupt)?;
    if version != expected_version {
        return Err(AutomationError::Corrupt);
    }
    let actual = catalog(connection).await?;
    let canonical = reference_catalog(history, /*provider_first*/ false).await?;
    if actual != canonical {
        // The independent provider branch legitimately applied its full-wire
        // migration before the bounded Circuit suffix. The final owner trigger
        // has different original whitespace, so qualify this second exact
        // execution order rather than normalizing arbitrary database SQL.
        let provider_first = !history.bridged()
            && history.versions.contains(&20)
            && history.versions.contains(&23)
            && actual == reference_catalog(history, /*provider_first*/ true).await?;
        if !provider_first {
            return Err(AutomationError::Corrupt);
        }
    }
    if sqlx::query("PRAGMA foreign_key_check")
        .fetch_optional(&mut *connection)
        .await
        .map_err(|_| AutomationError::Corrupt)?
        .is_some()
    {
        return Err(AutomationError::Corrupt);
    }
    Ok(())
}

async fn catalog(connection: &mut SqliteConnection) -> Result<Catalog, AutomationError> {
    // Include every product table, explicit/implicit index, trigger and view,
    // including the SQLx journal schema. SQLite's reserved optimizer statistics
    // are the only excluded objects; they cannot define a product migration.
    let rows: Catalog = sqlx::query_as(
        "SELECT type, name, tbl_name, sql FROM main.sqlite_schema
         WHERE name NOT IN ('sqlite_stat1', 'sqlite_stat4')
         ORDER BY type, name, tbl_name LIMIT 257",
    )
    .fetch_all(&mut *connection)
    .await
    .map_err(|_| AutomationError::Corrupt)?;
    if rows.len() > 256 {
        return Err(AutomationError::Corrupt);
    }
    Ok(rows)
}

async fn reference_catalog(
    history: &SourceHistory,
    provider_first: bool,
) -> Result<Catalog, AutomationError> {
    let pool = SqliteConfig::open_in_memory_test_pool()
        .await
        .map_err(super::super::unavailable)?;
    let mut reference = pool.acquire().await.map_err(super::super::unavailable)?;
    reference
        .ensure_migrations_table("_sqlx_migrations")
        .await
        .map_err(super::super::unavailable)?;
    let migrator = if history.bridged() {
        &super::super::MIGRATOR
    } else {
        &*SOURCE_MIGRATOR
    };
    let mut migrations = migrator
        .iter()
        .filter(|migration| history.bridged() || history.versions.contains(&migration.version))
        .collect::<Vec<_>>();
    if provider_first {
        migrations.sort_by_key(|migration| match migration.version {
            23 => 20,
            version @ 20..=22 => version + 1,
            version => version,
        });
    }
    for migration in migrations {
        sqlx::raw_sql(migration.sql.clone())
            .execute(&mut *reference)
            .await
            .map_err(super::super::unavailable)?;
    }
    let result = catalog(&mut reference).await?;
    reference.close().await.map_err(super::super::unavailable)?;
    pool.close().await;
    Ok(result)
}
