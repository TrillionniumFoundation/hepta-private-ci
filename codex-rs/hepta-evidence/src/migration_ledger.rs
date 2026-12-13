use std::collections::BTreeSet;

use sqlx::Row;
use sqlx::SqliteConnection;
use sqlx::SqlitePool;

use crate::EvidenceError;
use crate::schema_validation::classify_migrate_error;
use crate::schema_validation::classify_sqlx_error;

static MIGRATOR: sqlx::migrate::Migrator = sqlx::migrate!("./migrations");

#[derive(Clone, Copy, Eq, PartialEq)]
enum LedgerRequirement {
    Upgradeable,
    Complete,
}

pub(crate) async fn migrate(pool: &SqlitePool) -> Result<(), EvidenceError> {
    // SQLite's SQLx migration lock is a no-op. Reserve this writer before reading
    // the ledger so another opener cannot change it between preflight and apply.
    let mut transaction = pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .map_err(classify_sqlx_error)?;
    verify_ledger(&mut transaction, LedgerRequirement::Upgradeable).await?;
    // SQLx otherwise discovers a later checksum mismatch only after applying
    // earlier missing migrations. Keep the full upgrade inside this transaction.
    // The writer already owns this concrete connection. Avoid the generic
    // Acquire future so product initializers retain their Send contract.
    MIGRATOR
        .run_direct(/*target*/ None, &mut *transaction, /*skip*/ false)
        .await
        .map_err(classify_migrate_error)?;
    verify_ledger(&mut transaction, LedgerRequirement::Complete).await?;
    transaction.commit().await.map_err(classify_sqlx_error)
}

pub(crate) async fn verify_current_migration_ledger(
    pool: &SqlitePool,
) -> Result<(), EvidenceError> {
    let mut connection = pool.acquire().await.map_err(classify_sqlx_error)?;
    verify_ledger(&mut connection, LedgerRequirement::Complete).await
}

async fn verify_ledger(
    connection: &mut SqliteConnection,
    requirement: LedgerRequirement,
) -> Result<(), EvidenceError> {
    let ledger_count: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_schema
         WHERE type = 'table' AND name = '_sqlx_migrations'",
    )
    .fetch_one(&mut *connection)
    .await
    .map_err(classify_sqlx_error)?;
    if ledger_count == 0 && requirement == LedgerRequirement::Upgradeable {
        return Ok(());
    }
    if ledger_count != 1 {
        return Err(EvidenceError::Corrupt(
            "evidence migration ledger is missing".to_string(),
        ));
    }

    let rows = sqlx::query(
        "SELECT version, description, success, checksum
         FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(&mut *connection)
    .await
    .map_err(classify_sqlx_error)?;
    if rows.len() > MIGRATOR.migrations.len()
        || (requirement == LedgerRequirement::Complete && rows.len() != MIGRATOR.migrations.len())
    {
        return Err(EvidenceError::Corrupt(
            "evidence migration ledger is incomplete or has unknown entries".to_string(),
        ));
    }

    // Existing installations may already contain migrations 0018/0019 while
    // missing restored 0013..0017. Validate every present identity, not a prefix.
    let mut versions = BTreeSet::new();
    for row in rows {
        let version: i64 = row.try_get("version").map_err(classify_sqlx_error)?;
        let migration = MIGRATOR
            .iter()
            .find(|migration| migration.version == version)
            .ok_or_else(|| {
                EvidenceError::Corrupt(format!(
                    "evidence migration ledger entry {version} does not match the current lineage"
                ))
            })?;
        let description: String = row.try_get("description").map_err(classify_sqlx_error)?;
        let success: bool = row.try_get("success").map_err(classify_sqlx_error)?;
        let checksum: Vec<u8> = row.try_get("checksum").map_err(classify_sqlx_error)?;
        if !versions.insert(version)
            || description != migration.description.as_ref()
            || !success
            || checksum.as_slice() != migration.checksum.as_ref()
        {
            return Err(EvidenceError::Corrupt(format!(
                "evidence migration ledger entry {version} does not match the current lineage"
            )));
        }
    }
    Ok(())
}

#[cfg(test)]
#[path = "migration_ledger_tests.rs"]
mod tests;
