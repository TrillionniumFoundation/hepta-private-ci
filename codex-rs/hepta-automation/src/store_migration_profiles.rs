//! Preserve exact published effect catalogs beside the current circuit owner.

use std::collections::BTreeSet;
use std::sync::LazyLock;

use sqlx::migrate::Migration;
use sqlx::migrate::Migrator;

use super::LEGACY_MIGRATOR;
use super::MIGRATOR;
use super::unavailable;
use crate::AutomationError;

static ORIGINAL_EFFECT: Migrator = sqlx::migrate!("./migrations/effect_original");
static ORIGINAL_PQ: Migrator = sqlx::migrate!("./migrations/pq_original");
static ORIGINAL_WIRE: Migrator = sqlx::migrate!("./migrations/wire_original");
#[cfg(test)]
static EFFECT_HISTORY: LazyLock<Result<Migrator, AutomationError>> = LazyLock::new(effect_history);
static EFFECT_WITH_CURRENT: LazyLock<Result<Migrator, AutomationError>> =
    LazyLock::new(|| complete(effect_history()?));
static PQ_WITH_CURRENT: LazyLock<Result<Migrator, AutomationError>> = LazyLock::new(|| {
    let effect = effect_history()?;
    let mut migrations = effect
        .iter()
        .filter(|m| m.version <= 19)
        .cloned()
        .collect::<Vec<_>>();
    migrations.extend(ORIGINAL_PQ.iter().cloned());
    for (source, destination) in [(21, 23), (22, 24), (23, 25), (24, 26), (25, 27)] {
        migrations.push(relocate(&effect, source, destination)?);
    }
    migrations.extend(
        effect
            .iter()
            .filter(|m| (29..=33).contains(&m.version))
            .cloned(),
    );
    complete(checked(migrations)?)
});
static WIRE_WITH_CURRENT: LazyLock<Result<Migrator, AutomationError>> = LazyLock::new(|| {
    let effect = effect_history()?;
    let mut migrations = effect
        .iter()
        .filter(|m| m.version <= 25)
        .cloned()
        .collect::<Vec<_>>();
    migrations.extend(ORIGINAL_WIRE.iter().cloned());
    for source in 26..=30 {
        migrations.push(relocate(&effect, source, source + 2)?);
    }
    migrations.push(relocate(&effect, 33, 33)?);
    complete(checked(migrations)?)
});

fn relocate(
    migrator: &Migrator,
    source: i64,
    destination: i64,
) -> Result<Migration, AutomationError> {
    let mut migration = migrator
        .iter()
        .find(|m| m.version == source)
        .ok_or(AutomationError::Corrupt)?
        .clone();
    migration.version = destination;
    Ok(migration)
}

fn checked(mut migrations: Vec<Migration>) -> Result<Migrator, AutomationError> {
    migrations.sort_by_key(|m| m.version);
    if migrations
        .windows(2)
        .any(|pair| pair[0].version >= pair[1].version)
    {
        return Err(AutomationError::Corrupt);
    }
    Ok(Migrator::with_migrations(migrations))
}

/// Reuse shared SQL by checksum and keep the three original circuit/listing
/// versions, whose current namesakes have different published histories.
fn effect_history() -> Result<Migrator, AutomationError> {
    let mut migrations = MIGRATOR
        .iter()
        .filter(|m| m.version <= 22)
        .cloned()
        .collect::<Vec<_>>();
    migrations.push(relocate(&LEGACY_MIGRATOR, 24, 23)?);
    migrations.push(relocate(&MIGRATOR, 29, 24)?);
    migrations.push(relocate(&MIGRATOR, 30, 25)?);
    migrations.extend(ORIGINAL_EFFECT.iter().cloned());
    checked(migrations)
}

fn complete(history: Migrator) -> Result<Migrator, AutomationError> {
    let mut migrations = history.iter().cloned().collect::<Vec<_>>();
    // Historical catalogs already own the original bounded-circuit table.
    // Add the current delivery owner and cursor, then transfer every old ACK
    // column using the existing exact legacy conversion.
    for (source, destination) in [(25, 34), (26, 35), (27, 36), (28, 37)] {
        migrations.push(relocate(&MIGRATOR, source, destination)?);
    }
    migrations.push(relocate(&LEGACY_MIGRATOR, 31, 38)?);
    migrations.push(relocate(&MIGRATOR, 39, 39)?);
    checked(migrations)
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum Catalog {
    Current,
    OriginalEffect,
    OriginalPq,
    OriginalWire,
}

impl Catalog {
    pub(super) fn migrator(self) -> Result<&'static Migrator, AutomationError> {
        match self {
            Self::Current => Ok(&MIGRATOR),
            Self::OriginalEffect => EFFECT_WITH_CURRENT.as_ref().map_err(Clone::clone),
            Self::OriginalPq => PQ_WITH_CURRENT.as_ref().map_err(Clone::clone),
            Self::OriginalWire => WIRE_WITH_CURRENT.as_ref().map_err(Clone::clone),
        }
    }
}

type JournalRow = (i64, Vec<u8>, bool);

async fn rows(connection: &mut sqlx::SqliteConnection) -> Result<Vec<JournalRow>, AutomationError> {
    let exists: bool = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM main.sqlite_schema WHERE type='table' AND name='_sqlx_migrations')",
    ).fetch_one(&mut *connection).await.map_err(unavailable)?;
    if !exists {
        return Ok(Vec::new());
    }
    let rows: Vec<JournalRow> = sqlx::query_as(
        "SELECT version, checksum, success FROM _sqlx_migrations ORDER BY version LIMIT 65",
    )
    .fetch_all(connection)
    .await
    .map_err(unavailable)?;
    if rows.len() > 64 || rows.iter().any(|(_, _, success)| !success) {
        return Err(AutomationError::Corrupt);
    }
    Ok(rows)
}

fn contains_exact(rows: &[JournalRow], catalog: &Migrator, version: i64) -> bool {
    rows.iter().any(|(applied, checksum, success)| {
        *success
            && *applied == version
            && catalog.iter().any(|migration| {
                migration.version == version && migration.checksum.as_ref() == checksum.as_slice()
            })
    })
}

/// A shared prefix has no provenance bit. Preserve the current reconciliation
/// for it. A divergent published checksum selects an original extension, whose
/// entire journal is validated before a migration or relocation is written.
pub(super) async fn catalog(
    connection: &mut sqlx::SqliteConnection,
) -> Result<Catalog, AutomationError> {
    let rows = rows(connection).await?;
    if contains_exact(&rows, &ORIGINAL_PQ, 20) {
        return Ok(Catalog::OriginalPq);
    }
    if [26, 27]
        .into_iter()
        .any(|version| contains_exact(&rows, &ORIGINAL_WIRE, version))
    {
        return Ok(Catalog::OriginalWire);
    }
    if (26..=33).any(|version| contains_exact(&rows, &ORIGINAL_EFFECT, version)) {
        return Ok(Catalog::OriginalEffect);
    }
    Ok(Catalog::Current)
}

pub(super) async fn reconcile_historical(
    connection: &mut sqlx::SqliteConnection,
    catalog: Catalog,
    schema: i64,
) -> Result<Migrator, AutomationError> {
    let migrator = catalog.migrator()?;
    let rows = rows(connection).await?;
    if rows.is_empty()
        || rows.len() > migrator.iter().count()
        || !matches!(
            schema,
            1..=16 | 19 | 20 | 21 | 22 | 23 | 25 | 26 | 27 | 28 | 30 | 31 | 33 | 39
        )
        || (schema == 39 && !contains_exact(&rows, migrator, 39))
    {
        return Err(AutomationError::Corrupt);
    }
    // Newly accepted historical metadata values require the SQL that actually
    // published them. A bare metadata edit cannot authorize another catalog.
    let metadata_sql: Option<&[i64]> = match (catalog, schema) {
        (Catalog::OriginalEffect, 21) => Some(&[27]),
        (Catalog::OriginalPq, 21) => Some(&[21]),
        (Catalog::OriginalWire, 21) => Some(&[29]),
        (Catalog::OriginalEffect, 26) => Some(&[26]),
        (Catalog::OriginalPq, 26) => Some(&[]),
        (Catalog::OriginalWire, 26) => Some(&[28]),
        (Catalog::OriginalEffect | Catalog::OriginalPq, 27) => Some(&[32]),
        (Catalog::OriginalWire, 27) => Some(&[27]),
        (Catalog::OriginalPq, 28) => Some(&[28, 37]),
        (Catalog::OriginalEffect | Catalog::OriginalWire, 28) => Some(&[37]),
        (Catalog::OriginalEffect | Catalog::OriginalPq, 30) => Some(&[30]),
        (Catalog::OriginalWire, 30) => Some(&[32]),
        (_, 31) => Some(&[38]),
        (_, 33) => Some(&[33]),
        (_, 39) => Some(&[39]),
        _ => None,
    };
    if metadata_sql.is_some_and(|versions| {
        !versions
            .iter()
            .any(|version| contains_exact(&rows, migrator, *version))
    }) {
        return Err(AutomationError::Corrupt);
    }
    let mut destinations = BTreeSet::new();
    let mut remaps = Vec::new();
    for (version, checksum, success) in rows {
        if !success {
            return Err(AutomationError::Corrupt);
        }
        let exact = |target| {
            migrator.iter().any(|migration| {
                migration.version == target && migration.checksum.as_ref() == checksum.as_slice()
            })
        };
        let relocated = if exact(version) {
            version
        } else {
            match version {
                4 if exact(17) => 17,
                5 if exact(18) => 18,
                20 if catalog != Catalog::OriginalPq && exact(21) => 21,
                23 if catalog == Catalog::OriginalWire && exact(26) => 26,
                _ => return Err(AutomationError::Corrupt),
            }
        };
        if !destinations.insert(relocated) {
            return Err(AutomationError::Corrupt);
        }
        if relocated != version {
            remaps.push((version, relocated, checksum));
        }
    }
    remaps.sort_by(|left, right| right.0.cmp(&left.0));
    for (version, relocated, checksum) in remaps {
        let changed = sqlx::query(
            "UPDATE _sqlx_migrations SET version=? WHERE version=? AND checksum=? AND success=1",
        )
        .bind(relocated)
        .bind(version)
        .bind(checksum)
        .execute(&mut *connection)
        .await
        .map_err(unavailable)?;
        if changed.rows_affected() != 1 {
            return Err(AutomationError::Corrupt);
        }
    }
    Ok(Migrator::with_migrations(
        migrator.iter().cloned().collect(),
    ))
}

#[cfg(test)]
pub(super) fn original_effect_migrator() -> Result<&'static Migrator, AutomationError> {
    EFFECT_HISTORY.as_ref().map_err(Clone::clone)
}

#[cfg(test)]
pub(super) fn original_pq_migrator() -> Result<&'static Migrator, AutomationError> {
    Catalog::OriginalPq.migrator()
}

#[cfg(test)]
pub(super) fn original_wire_migrator() -> Result<&'static Migrator, AutomationError> {
    Catalog::OriginalWire.migrator()
}
