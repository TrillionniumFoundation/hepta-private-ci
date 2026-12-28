//! Upgrade the original tombstone-only version-five history without rewriting it.

use std::borrow::Cow;
use std::sync::LazyLock;

use sqlx::SqlSafeStr;
use sqlx::SqlitePool;
use sqlx::migrate::Migration;
use sqlx::migrate::MigrationType;
use sqlx::migrate::Migrator;

use crate::AuthBusAuthorityError;
use crate::authority_store::storage;

type MigrationRow = (i64, String, String, i64, Vec<u8>, i64);

const MIGRATION_ROWS: &str =
    "SELECT version, description, installed_on, success, checksum, execution_time
     FROM _sqlx_migrations ORDER BY version";

static ORIGINAL_MIGRATOR: LazyLock<Migrator> = LazyLock::new(|| {
    let mut migrations: Vec<_> = super::MIGRATOR
        .iter()
        .filter(|migration| migration.version != 5)
        .cloned()
        .collect();
    migrations.push(Migration::new(
        /*version*/ 5,
        Cow::Borrowed("issuer tombstone guard"),
        MigrationType::Simple,
        include_str!("../migration_compat/0005_issuer_tombstone_guard.sql").into_sql_str(),
        /*no_tx*/ false,
    ));
    migrations.push(Migration::new(
        /*version*/ 11,
        Cow::Borrowed("authority immutability"),
        MigrationType::Simple,
        include_str!("../migration_compat/0011_authority_immutability.sql").into_sql_str(),
        /*no_tx*/ false,
    ));
    Migrator::with_migrations(migrations)
});

fn require_original_rows(
    rows: &[MigrationRow],
    expected: &Migrator,
) -> Result<(), AuthBusAuthorityError> {
    // The original five rows and the complete atomic upgrade are the only
    // supported cuts. An interrupted or foreign intermediate lineage is not
    // evidence that these migrations may be replayed or renumbered.
    if rows.len() != 5 && rows.len() != 11 {
        return Err(AuthBusAuthorityError::CorruptState(
            "unrecognized original AuthBus migration cut",
        ));
    }
    for (row, migration) in rows.iter().zip(expected.iter()) {
        if row.0 != migration.version
            || row.1 != migration.description.as_ref()
            || row.3 != 1
            || row.4.as_slice() != migration.checksum.as_ref()
        {
            return Err(AuthBusAuthorityError::CorruptState(
                "original AuthBus migration lineage differs",
            ));
        }
    }
    Ok(())
}

pub(super) async fn migrate_known_history(pool: &SqlitePool) -> Result<(), AuthBusAuthorityError> {
    let canonical = &super::MIGRATOR;
    let has_ledger: bool = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM sqlite_schema
         WHERE type = 'table' AND name = '_sqlx_migrations')",
    )
    .fetch_one(pool)
    .await
    .map_err(storage)?;
    let original = &*ORIGINAL_MIGRATOR;
    let original_five = original
        .iter()
        .find(|migration| migration.version == 5)
        .ok_or(AuthBusAuthorityError::CorruptState(
            "compiled original AuthBus migration is missing",
        ))?;
    let fifth_checksum: Option<Vec<u8>> = if has_ledger {
        sqlx::query_scalar("SELECT checksum FROM _sqlx_migrations WHERE version = 5")
            .fetch_optional(pool)
            .await
            .map_err(storage)?
    } else {
        None
    };
    if fifth_checksum.as_deref() != Some(original_five.checksum.as_ref()) {
        // Keep SQLx's ordinary canonical upgrade and unknown-history rejection,
        // including its original VersionMismatch diagnostic, unchanged.
        return canonical.run(pool).await.map_err(storage);
    }

    let mut transaction = pool.begin_with("BEGIN IMMEDIATE").await.map_err(storage)?;
    let result = async {
        // The first checksum only selected this branch. Re-read all six columns
        // and verify the complete fixed history and physical DDL under the
        // write reservation, before applying any migration.
        let before: Vec<MigrationRow> = sqlx::query_as(MIGRATION_ROWS)
            .fetch_all(&mut *transaction)
            .await
            .map_err(storage)?;
        require_original_rows(&before, original)?;
        let prefix =
            Migrator::with_migrations(original.iter().take(before.len()).cloned().collect());
        crate::authority_schema::verify_schema(&mut *transaction, &prefix).await?;
        // SQLx uses real nested SAVEPOINTs on this SQLite transaction. It writes
        // the normal migration rows; no applied checksum or version is edited.
        original
            .run_direct(/*target*/ None, &mut *transaction, /*skip*/ false)
            .await
            .map_err(storage)?;
        crate::authority_schema::verify_schema(&mut *transaction, canonical).await?;
        let after: Vec<MigrationRow> = sqlx::query_as(MIGRATION_ROWS)
            .fetch_all(&mut *transaction)
            .await
            .map_err(storage)?;
        require_original_rows(&after, original)?;
        if after.len() != 11 || after.get(..before.len()) != Some(before.as_slice()) {
            return Err(AuthBusAuthorityError::CorruptState(
                "original AuthBus migration metadata changed",
            ));
        }
        Ok(())
    }
    .await;
    match result {
        Ok(()) => transaction.commit().await.map_err(storage),
        Err(error) => {
            transaction.rollback().await.map_err(storage)?;
            Err(error)
        }
    }
}

#[cfg(test)]
#[path = "authority_original_migration_tests.rs"]
mod tests;
