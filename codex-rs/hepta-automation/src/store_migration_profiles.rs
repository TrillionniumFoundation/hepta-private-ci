//! Preserve the original PQ v20-v22 catalog without relabelling its history.
//!
//! The current digest-only v20 and the original exact-material v20 are
//! distinguished by their actual published SQL checksum. Missing current
//! Circuit/listing migrations run normally in the original PQ catalog; their
//! SQL bytes are unchanged. No migration is marked applied without execution.

use std::sync::LazyLock;

use sqlx::Row;
use sqlx::migrate::Migrator;

use crate::AutomationError;

use super::MIGRATOR;
use super::unavailable;

static ORIGINAL_PQ: Migrator = sqlx::migrate!("./migrations/pq_original");

static ORIGINAL_PQ_WITH_CURRENT: LazyLock<Result<Migrator, AutomationError>> =
    LazyLock::new(|| {
        let mut migrations = MIGRATOR
            .iter()
            .filter(|migration| migration.version <= 19)
            .cloned()
            .collect::<Vec<_>>();
        migrations.extend(ORIGINAL_PQ.iter().cloned());
        // These versions did not exist in the original PQ catalog. Clone the exact
        // SQL/checksum and change only the unapplied catalog version.
        for (current, original_pq) in [(21, 23), (22, 24), (23, 25), (24, 26), (25, 27)] {
            let mut migration = MIGRATOR
                .iter()
                .find(|migration| migration.version == current)
                .ok_or(AutomationError::Corrupt)?
                .clone();
            migration.version = original_pq;
            migrations.push(migration);
        }
        migrations.extend(
            MIGRATOR
                .iter()
                .filter(|migration| matches!(migration.version, 29 | 30))
                .cloned(),
        );
        Ok(Migrator::with_migrations(migrations))
    });

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum Catalog {
    Current,
    OriginalPq,
}

impl Catalog {
    pub(super) fn migrator(self) -> Result<&'static Migrator, AutomationError> {
        match self {
            Self::Current => Ok(&MIGRATOR),
            Self::OriginalPq => ORIGINAL_PQ_WITH_CURRENT.as_ref().map_err(Clone::clone),
        }
    }

    pub(super) fn supports_schema(self, schema: i64) -> bool {
        match self {
            Self::Current => matches!(schema, 1..=16 | 19 | 20 | 22 | 23 | 25 | 30),
            Self::OriginalPq => matches!(schema, 1..=16 | 19 | 20 | 21 | 22 | 30),
        }
    }
}

pub(super) async fn catalog(
    connection: &mut sqlx::SqliteConnection,
) -> Result<Catalog, AutomationError> {
    let exists: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='_sqlx_migrations'",
    )
    .fetch_one(&mut *connection)
    .await
    .map_err(unavailable)?;
    if exists == 0 {
        return Ok(Catalog::Current);
    }
    let row = sqlx::query("SELECT checksum, success FROM _sqlx_migrations WHERE version=20")
        .fetch_optional(&mut *connection)
        .await
        .map_err(unavailable)?;
    let Some(row) = row else {
        return Ok(Catalog::Current);
    };
    let checksum: Vec<u8> = row.try_get("checksum").map_err(unavailable)?;
    let success: bool = row.try_get("success").map_err(unavailable)?;
    if !success {
        return Err(AutomationError::Corrupt);
    }
    let original = ORIGINAL_PQ
        .iter()
        .find(|migration| migration.version == 20)
        .ok_or(AutomationError::Corrupt)?;
    Ok(if checksum.as_slice() == original.checksum.as_ref() {
        Catalog::OriginalPq
    } else {
        // The existing canonical validator checks every other version and
        // checksum, including the earlier explicit v4/v5 and v20 relocations.
        Catalog::Current
    })
}

#[cfg(test)]
pub(super) fn original_pq_migrator() -> Result<&'static Migrator, AutomationError> {
    Catalog::OriginalPq.migrator()
}
