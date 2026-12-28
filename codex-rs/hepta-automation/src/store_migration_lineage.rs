//! Exact historical SQL identities for the existing owner migration transaction.
use std::collections::BTreeSet;

use super::*;

pub(super) async fn reconcile(
    connection: &mut sqlx::SqliteConnection,
) -> Result<sqlx::migrate::Migrator, AutomationError> {
    let has_metadata: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'automation_meta'",
    )
    .fetch_one(&mut *connection)
    .await
    .map_err(unavailable)?;
    let schema: Option<i64> = if has_metadata != 0 {
        sqlx::query_scalar("SELECT schema_version FROM automation_meta WHERE singleton = 1")
            .fetch_optional(&mut *connection)
            .await
            .map_err(unavailable)?
    } else {
        None
    };
    if schema.is_some_and(|version| version <= 0 || version > i64::from(AUTOMATION_SCHEMA_VERSION))
    {
        return Err(AutomationError::Corrupt);
    }
    let catalog = super::migration_profiles::catalog(connection).await?;
    if catalog != super::migration_profiles::Catalog::Current {
        return super::migration_profiles::reconcile_historical(
            connection,
            catalog,
            schema.ok_or(AutomationError::Corrupt)?,
        )
        .await;
    }
    let exists: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = '_sqlx_migrations'",
    )
    .fetch_one(&mut *connection)
    .await
    .map_err(unavailable)?;
    if exists == 0 {
        if has_metadata != 0 {
            return Err(AutomationError::Corrupt);
        }
        return Ok(sqlx::migrate::Migrator::with_migrations(
            MIGRATOR.iter().cloned().collect(),
        ));
    }
    let maximum = MIGRATOR.iter().count() + 2;
    let rows: Vec<(i64, Vec<u8>, bool)> = sqlx::query_as(
        "SELECT version, checksum, success FROM _sqlx_migrations ORDER BY version LIMIT ?",
    )
    .bind(i64::try_from(maximum + 1).map_err(|_| AutomationError::Corrupt)?)
    .fetch_all(&mut *connection)
    .await
    .map_err(unavailable)?;
    if rows.len() > maximum || (has_metadata != 0 && rows.is_empty()) {
        return Err(AutomationError::Corrupt);
    }

    // The original bounded v23 used a different table name for the same
    // delivery owner. Its checksum retains the original SQL at v24 and selects
    // the v31 transaction that transfers every delivery column to the current
    // table. Reopens retain that exact catalog after the old table is removed.
    let legacy_bounded = rows.iter().any(|(version, checksum, _)| {
        matches!(version, 23 | 24)
            && LEGACY_MIGRATOR.iter().any(|migration| {
                migration.version == 24 && migration.checksum.as_ref() == checksum.as_slice()
            })
    });
    let migrator = sqlx::migrate::Migrator::with_migrations(
        MIGRATOR
            .iter()
            .map(|migration| {
                if legacy_bounded
                    && let Some(original) = LEGACY_MIGRATOR
                        .iter()
                        .find(|original| original.version == migration.version)
                {
                    return original.clone();
                }
                migration.clone()
            })
            .collect(),
    );
    // These values belong to divergent historical catalogs. A metadata value
    // alone cannot select them, and current v21 is emitted only by exact v35.
    if schema.is_some_and(|version| matches!(version, 27 | 30 | 33))
        || (schema == Some(21)
            && !rows.iter().any(|(version, checksum, success)| {
                *version == 35
                    && *success
                    && migrator.iter().any(|migration| {
                        migration.version == 35
                            && migration.checksum.as_ref() == checksum.as_slice()
                    })
            }))
    {
        return Err(AutomationError::Corrupt);
    }
    // These metadata values are emitted only by the retained current SQL. A
    // bare metadata row cannot select an expanded historical schema interval.
    if let Some(version @ (24 | 26 | 28 | 31 | 39)) = schema
        && !rows.iter().any(|(applied, checksum, success)| {
            *applied == version
                && *success
                && migrator.iter().any(|migration| {
                    migration.version == version
                        && migration.checksum.as_ref() == checksum.as_slice()
                })
        })
    {
        return Err(AutomationError::Corrupt);
    }
    if legacy_bounded {
        let original_outbox: i64 = sqlx::query_scalar(
            "SELECT COUNT(*) FROM sqlite_master
             WHERE type = 'table' AND name = 'bounded_circuit_learning_outbox_v1'",
        )
        .fetch_one(&mut *connection)
        .await
        .map_err(unavailable)?;
        let transferred = rows.iter().any(|(version, checksum, success)| {
            *version == 31
                && *success
                && migrator.iter().any(|migration| {
                    migration.version == 31 && migration.checksum.as_ref() == checksum.as_slice()
                })
        });
        let expected_original_outbox = if transferred { 0 } else { 1 };
        if original_outbox != expected_original_outbox {
            return Err(AutomationError::Corrupt);
        }
        if transferred {
            let current_outbox: i64 = sqlx::query_scalar(
                "SELECT COUNT(*) FROM sqlite_master
                 WHERE type = 'table' AND name = 'circuit_learning_outbox_v1'",
            )
            .fetch_one(&mut *connection)
            .await
            .map_err(unavailable)?;
            if current_outbox != 1 {
                return Err(AutomationError::Corrupt);
            }
        }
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
                20 if exact(21) => 21,
                20 if exact(27) => 27,
                20 | 24 if exact(29) => 29,
                23 if legacy_bounded && exact(24) => 24,
                25 if exact(30) => 30,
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
    // Every approved relocation increases its version. Move the highest old
    // version first so original 25 -> 30 and 24 -> 29 vacate 24 before 23 -> 24.
    // The complete one-to-one destination plan is validated before any write.
    remaps.sort_by(|left, right| right.0.cmp(&left.0));
    for (version, relocated, checksum) in remaps {
        let updated = sqlx::query(
            "UPDATE _sqlx_migrations SET version = ? WHERE version = ? AND checksum = ? AND success = 1",
        )
        .bind(relocated)
        .bind(version)
        .bind(checksum)
        .execute(&mut *connection)
        .await
        .map_err(unavailable)?;
        if updated.rows_affected() != 1 {
            return Err(AutomationError::Corrupt);
        }
    }
    Ok(migrator)
}
