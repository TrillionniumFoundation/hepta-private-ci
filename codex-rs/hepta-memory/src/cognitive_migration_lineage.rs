//! Fixed migration histories. Historical SQL is never assigned a new checksum.

use sqlx::Row;
use sqlx::migrate::Migrator;
use sqlx::sqlite::SqliteRow;

use super::CognitiveStoreError;
use super::MIGRATOR;
use super::unavailable;

static REPLAY_HISTORY: Migrator = sqlx::migrate!("./historical_migrations/replay");

pub(super) fn replay_migrator() -> Result<Migrator, CognitiveStoreError> {
    let mut migrations = MIGRATOR.iter().cloned().collect::<Vec<_>>();
    if migrations.len() != 26
        || migrations
            .iter()
            .enumerate()
            .any(|(index, migration)| migration.version != index as i64 + 1)
        || REPLAY_HISTORY.iter().len() != 2
    {
        return Err(CognitiveStoreError::Invalid(
            "compiled replay migration lineage is not the approved complete target".into(),
        ));
    }
    for (historical, current) in [(21, 20), (22, 21)] {
        let mut original = REPLAY_HISTORY
            .iter()
            .find(|migration| migration.version == historical)
            .cloned()
            .ok_or_else(|| {
                CognitiveStoreError::Invalid("original replay migration bytes are absent".into())
            })?;
        original.version = current;
        let destination = migrations
            .iter_mut()
            .find(|migration| migration.version == current)
            .ok_or_else(|| {
                CognitiveStoreError::Invalid("replay migration target is absent".into())
            })?;
        // Description, SQL, checksum and transaction mode are the original
        // compiled values. Only the independently approved version relocates.
        *destination = original;
    }
    Ok(Migrator::with_migrations(migrations))
}

pub(super) fn historical_replay_migrator(version: i64) -> Result<Migrator, CognitiveStoreError> {
    if !(18..=24).contains(&version) {
        return Err(CognitiveStoreError::Invalid(
            "replay migration predecessor is not approved".into(),
        ));
    }
    let target = replay_migrator()?;
    let mut migrations = target
        .iter()
        .filter(|migration| migration.version <= 17)
        .cloned()
        .collect::<Vec<_>>();
    for (historical, current) in [
        (18, 19),
        (19, 25),
        (20, 18),
        (21, 20),
        (22, 21),
        (23, 26),
        (24, 24),
    ] {
        if historical <= version {
            let mut migration = target
                .iter()
                .find(|migration| migration.version == current)
                .cloned()
                .ok_or_else(|| {
                    CognitiveStoreError::Invalid(
                        "compiled historical replay migration is absent".into(),
                    )
                })?;
            migration.version = historical;
            migrations.push(migration);
        }
    }
    Ok(Migrator::with_migrations(migrations))
}

/// Select a whole fixed lineage, never individual checksum aliases. The usual
/// SQLx checks still run with skip=false and ignore_missing=false afterwards.
pub(super) fn matches_complete(
    rows: &[SqliteRow],
    migrator: &Migrator,
) -> Result<bool, CognitiveStoreError> {
    if rows.len() != migrator.iter().len() {
        return Ok(false);
    }
    for (row, migration) in rows.iter().zip(migrator.iter()) {
        if row.try_get::<i64, _>("version").map_err(unavailable)? != migration.version
            || row
                .try_get::<String, _>("description")
                .map_err(unavailable)?
                != migration.description.as_ref()
            || !row.try_get::<bool, _>("success").map_err(unavailable)?
            || row
                .try_get::<Vec<u8>, _>("checksum")
                .map_err(unavailable)?
                .as_slice()
                != migration.checksum.as_ref()
        {
            return Ok(false);
        }
    }
    Ok(true)
}
