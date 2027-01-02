//! Preserve the published current, original PQ and exact-wire catalogs.
//!
//! Each owner keeps its existing SQL checksums and journal fields. Missing
//! migrations execute under its selected catalog at unused versions before
//! the common convergence migration. Packet retention never promotes an old
//! digest-only attempt into a typed provider recovery operation.

use std::sync::LazyLock;

use sqlx::Row;
use sqlx::migrate::Migrator;

use crate::AutomationError;

use super::MIGRATOR;
use super::unavailable;

static ORIGINAL_PQ: Migrator = sqlx::migrate!("./migrations/pq_original");
static ORIGINAL_WIRE: Migrator = sqlx::migrate!("./migrations/wire_original");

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
                .filter(|migration| matches!(migration.version, 29..=33))
                .cloned(),
        );
        migrations.sort_by_key(|migration| migration.version);
        Ok(Migrator::with_migrations(migrations))
    });

static ORIGINAL_WIRE_WITH_CURRENT: LazyLock<Result<Migrator, AutomationError>> =
    LazyLock::new(|| {
        let mut migrations = MIGRATOR
            .iter()
            .filter(|migration| migration.version <= 25)
            .cloned()
            .collect::<Vec<_>>();
        migrations.extend(ORIGINAL_WIRE.iter().cloned());
        // Original wire owners already published versions 26 and 27. Their
        // missing current provider migrations execute at unused versions 28..32.
        // No SQL bytes or checksum of either published history is changed.
        for current in 26..=30 {
            let mut migration = MIGRATOR
                .iter()
                .find(|migration| migration.version == current)
                .ok_or(AutomationError::Corrupt)?
                .clone();
            migration.version = current + 2;
            migrations.push(migration);
        }
        migrations.push(
            MIGRATOR
                .iter()
                .find(|migration| migration.version == 33)
                .ok_or(AutomationError::Corrupt)?
                .clone(),
        );
        migrations.sort_by_key(|migration| migration.version);
        Ok(Migrator::with_migrations(migrations))
    });

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum Catalog {
    Current,
    OriginalPq,
    OriginalWire,
}

impl Catalog {
    pub(super) fn migrator(self) -> Result<&'static Migrator, AutomationError> {
        match self {
            Self::Current => Ok(&MIGRATOR),
            Self::OriginalPq => ORIGINAL_PQ_WITH_CURRENT.as_ref().map_err(Clone::clone),
            Self::OriginalWire => ORIGINAL_WIRE_WITH_CURRENT.as_ref().map_err(Clone::clone),
        }
    }

    pub(super) fn supports_schema(self, schema: i64) -> bool {
        match self {
            Self::Current => matches!(schema, 1..=16 | 19 | 20 | 22 | 23 | 25 | 30 | 33),
            Self::OriginalPq => matches!(schema, 1..=16 | 19 | 20 | 21 | 22 | 30 | 33),
            Self::OriginalWire => matches!(schema, 1..=16 | 19 | 20 | 22 | 23 | 25 | 27 | 33),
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
    if let Some(row) = row {
        let checksum: Vec<u8> = row.try_get("checksum").map_err(unavailable)?;
        let success: bool = row.try_get("success").map_err(unavailable)?;
        if !success {
            return Err(AutomationError::Corrupt);
        }
        let original = ORIGINAL_PQ
            .iter()
            .find(|migration| migration.version == 20)
            .ok_or(AutomationError::Corrupt)?;
        if checksum.as_slice() == original.checksum.as_ref() {
            return Ok(Catalog::OriginalPq);
        }
    }
    let wire_rows = sqlx::query(
        "SELECT version, checksum, success FROM _sqlx_migrations WHERE version IN (23,26,27)",
    )
    .fetch_all(&mut *connection)
    .await
    .map_err(unavailable)?;
    for row in wire_rows {
        let version: i64 = row.try_get("version").map_err(unavailable)?;
        let checksum: Vec<u8> = row.try_get("checksum").map_err(unavailable)?;
        let success: bool = row.try_get("success").map_err(unavailable)?;
        if !success {
            return Err(AutomationError::Corrupt);
        }
        let original_version = if version == 23 { 26 } else { version };
        if ORIGINAL_WIRE.iter().any(|migration| {
            migration.version == original_version
                && migration.checksum.as_ref() == checksum.as_slice()
        }) {
            return Ok(Catalog::OriginalWire);
        }
    }
    // Validate every version, checksum, dirty entry and occupied relocation
    // target against the selected catalog before any pending SQL is executed.
    Ok(Catalog::Current)
}

/// Recognize only the two intermediate schemas actually emitted by the
/// current catalog's original effect migrations. A schema number alone is
/// insufficient: retain and verify the complete committed prefix, including
/// every original checksum, success flag and absence of any later entry.
pub(super) async fn supports_committed_current_effect_prefix(
    connection: &mut sqlx::SqliteConnection,
    catalog: Catalog,
    schema: i64,
) -> Result<bool, AutomationError> {
    let last_version = match (catalog, schema) {
        (Catalog::Current, 26) => 26,
        (Catalog::Current, 21) => 27,
        _ => return Ok(false),
    };
    let has_journal: bool = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM main.sqlite_schema
                       WHERE type = 'table' AND name = '_sqlx_migrations')",
    )
    .fetch_one(&mut *connection)
    .await
    .map_err(unavailable)?;
    if !has_journal {
        return Ok(false);
    }
    let expected = MIGRATOR
        .iter()
        .filter(|migration| migration.version <= last_version)
        .collect::<Vec<_>>();
    if expected.last().map(|migration| migration.version) != Some(last_version) {
        return Err(AutomationError::Corrupt);
    }
    let limit = i64::try_from(expected.len() + 1).map_err(|_| AutomationError::Corrupt)?;
    let rows = sqlx::query(
        "SELECT version, checksum, success FROM _sqlx_migrations ORDER BY version LIMIT ?",
    )
    .bind(limit)
    .fetch_all(&mut *connection)
    .await
    .map_err(unavailable)?;
    if rows.len() != expected.len() {
        return Ok(false);
    }
    for (row, migration) in rows.iter().zip(expected) {
        let version: i64 = row.try_get("version").map_err(unavailable)?;
        let checksum: Vec<u8> = row.try_get("checksum").map_err(unavailable)?;
        let success: bool = row.try_get("success").map_err(unavailable)?;
        if version != migration.version
            || checksum.as_slice() != migration.checksum.as_ref()
            || !success
        {
            return Ok(false);
        }
    }
    Ok(true)
}

#[cfg(test)]
pub(super) fn original_pq_migrator() -> Result<&'static Migrator, AutomationError> {
    Catalog::OriginalPq.migrator()
}

#[cfg(test)]
pub(super) fn original_wire_migrator() -> Result<&'static Migrator, AutomationError> {
    Catalog::OriginalWire.migrator()
}
