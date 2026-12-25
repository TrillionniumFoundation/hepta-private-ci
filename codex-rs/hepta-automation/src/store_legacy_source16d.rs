//! Exact Source16d migration history and its transactional namespace transfer.
//!
//! Source16d's bounded Circuit occupied names later used by a different Circuit
//! profile. Its provider payload also lived inline in the immutable attempt.
//! Original migration SQL/checksums remain a separate lineage. Migration 24
//! actually copies those records to the current bounded/payload tables; it does
//! not pretend that the canonical migrations independently ran on this owner.

use std::collections::BTreeSet;
use std::sync::LazyLock;

use codex_hepta_contracts::ProviderEffectKey;
use codex_hepta_contracts::Sha256Digest;
use sqlx::Row;
use sqlx::SqliteConnection;
use sqlx::migrate::Migrator;

use crate::AutomationError;

#[path = "store_legacy_source16d_schema.rs"]
mod schema;

static SOURCE_SUFFIX: Migrator = sqlx::migrate!("./legacy_migrations/source16d");
static SOURCE_MIGRATOR: LazyLock<Migrator> = LazyLock::new(|| {
    Migrator::with_migrations(
        super::MIGRATOR
            .iter()
            .filter(|migration| migration.version <= 19)
            .chain(SOURCE_SUFFIX.iter())
            .cloned()
            .collect(),
    )
});

#[derive(Debug)]
struct SourceHistory {
    versions: BTreeSet<i64>,
    independent_provider_at_20: bool,
}

impl SourceHistory {
    fn bridged(&self) -> bool {
        self.versions.contains(&24)
    }
}

/// Called only inside store_open's original BEGIN IMMEDIATE owner transaction.
/// False leaves the canonical migrator and its historical aliases unchanged.
pub(super) async fn try_migrate(
    connection: &mut SqliteConnection,
) -> Result<bool, AutomationError> {
    let Some(history) = qualified_history(connection).await? else {
        return Ok(false);
    };
    schema::qualify(connection, &history).await?;
    if history.bridged() {
        return Ok(true);
    }
    complete_original_profile(connection, &history).await?;
    SOURCE_MIGRATOR
        .run_direct(/*target*/ None, &mut *connection, /*skip*/ false)
        .await
        .map_err(super::unavailable)?;
    let bridged = qualified_history(connection)
        .await?
        .ok_or(AutomationError::Corrupt)?;
    if !bridged.bridged() {
        return Err(AutomationError::Corrupt);
    }
    schema::qualify(connection, &bridged).await?;
    Ok(true)
}

async fn complete_original_profile(
    connection: &mut SqliteConnection,
    history: &SourceHistory,
) -> Result<(), AutomationError> {
    relocate_independent_provider(connection, history).await?;
    SOURCE_MIGRATOR
        .run_direct(Some(23), &mut *connection, /*skip*/ false)
        .await
        .map_err(super::unavailable)?;
    validate_original_owner_rows(connection).await?;
    validate_retained_source_wire(connection).await
}

async fn validate_original_owner_rows(
    connection: &mut SqliteConnection,
) -> Result<(), AutomationError> {
    // This fixed inventory comes from the exact source catalog above. Complete
    // the original suffix first so every named table exists, then reject a
    // foreign logical owner before the namespace transfer can be committed.
    let foreign: bool = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM (
             SELECT owner_agent_id FROM automation_calendar_schedule_versions
             UNION ALL SELECT owner_agent_id FROM automation_occurrence_lifecycle
             UNION ALL SELECT owner_agent_id FROM automation_schedule_metadata
             UNION ALL SELECT owner_agent_id FROM automation_tasks
             UNION ALL SELECT owner_agent_id FROM circuit_learning_outbox_v1
             UNION ALL SELECT owner_agent_id FROM circuit_v2_definitions
             UNION ALL SELECT owner_agent_id FROM circuit_v2_events
             UNION ALL SELECT owner_agent_id FROM circuit_v2_runs
             UNION ALL SELECT owner_agent_id FROM taskflow_definitions
             UNION ALL SELECT owner_agent_id FROM taskflow_effect_dispatch_attempts
             UNION ALL SELECT owner_agent_id FROM taskflow_effect_dispatch_observations
             UNION ALL SELECT owner_agent_id FROM taskflow_effect_dispatch_reconciliations
             UNION ALL SELECT owner_agent_id FROM taskflow_events
             UNION ALL SELECT owner_agent_id FROM taskflow_runs
             UNION ALL SELECT owner_agent_id FROM taskflow_step_outbox
         ) WHERE owner_agent_id IS NOT
             (SELECT owner_agent_id FROM automation_meta WHERE singleton = 1))",
    )
    .fetch_one(&mut *connection)
    .await
    .map_err(|_| AutomationError::Corrupt)?;
    if foreign {
        return Err(AutomationError::AccessDenied);
    }
    Ok(())
}

async fn qualified_history(
    connection: &mut SqliteConnection,
) -> Result<Option<SourceHistory>, AutomationError> {
    let exists: bool = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM main.sqlite_schema
                       WHERE type = 'table' AND name = '_sqlx_migrations')",
    )
    .fetch_one(&mut *connection)
    .await
    .map_err(super::unavailable)?;
    if !exists {
        return Ok(None);
    }
    let rows = sqlx::query(
        "SELECT version, checksum, success FROM _sqlx_migrations ORDER BY version LIMIT 30",
    )
    .fetch_all(&mut *connection)
    .await
    .map_err(|_| AutomationError::Corrupt)?;
    let mut records = Vec::with_capacity(rows.len());
    for row in rows {
        records.push((
            row.try_get::<i64, _>("version")
                .map_err(|_| AutomationError::Corrupt)?,
            row.try_get::<Vec<u8>, _>("checksum")
                .map_err(|_| AutomationError::Corrupt)?,
            row.try_get::<i64, _>("success")
                .map_err(|_| AutomationError::Corrupt)?,
        ));
    }
    let source_hint = records.iter().any(|(version, checksum, _)| {
        (*version == 20 && (matches_source(20, checksum) || matches_source(23, checksum)))
            || (*version == 23 && matches_source(23, checksum))
            || (*version == 24 && matches_source(24, checksum))
    });
    if !source_hint {
        return Ok(None);
    }
    if !(20..=24).contains(&records.len()) {
        return Err(AutomationError::Corrupt);
    }
    let mut versions = BTreeSet::new();
    let mut independent_provider_at_20 = false;
    for (version, checksum, success) in &records {
        if *success != 1 || !versions.insert(*version) {
            return Err(AutomationError::Corrupt);
        }
        if matches_source(*version, checksum) {
            continue;
        }
        if *version == 20 && matches_source(23, checksum) {
            independent_provider_at_20 = true;
        } else {
            return Err(AutomationError::Corrupt);
        }
    }
    if !(1..=19).all(|version| versions.contains(&version)) {
        return Err(AutomationError::Corrupt);
    }
    if independent_provider_at_20 {
        // This independently numbered branch had exactly common 1..19 plus
        // the original full-wire SQL at 20. An occupied 23 cannot be displaced.
        if versions.len() != 20 {
            return Err(AutomationError::Corrupt);
        }
        versions.remove(&20);
        versions.insert(23);
    }
    if (versions.contains(&21) && !versions.contains(&20))
        || (versions.contains(&22) && !versions.contains(&21))
        || (versions.contains(&24) && !(20..=23).all(|version| versions.contains(&version)))
        || (!versions.contains(&20) && !versions.contains(&23))
    {
        return Err(AutomationError::Corrupt);
    }
    Ok(Some(SourceHistory {
        versions,
        independent_provider_at_20,
    }))
}

fn matches_source(version: i64, checksum: &[u8]) -> bool {
    SOURCE_MIGRATOR
        .iter()
        .any(|migration| migration.version == version && migration.checksum.as_ref() == checksum)
}

async fn relocate_independent_provider(
    connection: &mut SqliteConnection,
    history: &SourceHistory,
) -> Result<(), AutomationError> {
    if !history.independent_provider_at_20 {
        return Ok(());
    }
    let migration = SOURCE_MIGRATOR
        .iter()
        .find(|migration| migration.version == 23)
        .ok_or(AutomationError::Corrupt)?;
    let result = sqlx::query(
        "UPDATE _sqlx_migrations SET version = 23
         WHERE version = 20 AND checksum = ? AND success = 1
           AND NOT EXISTS(SELECT 1 FROM _sqlx_migrations WHERE version = 23)",
    )
    .bind(migration.checksum.as_ref())
    .execute(&mut *connection)
    .await
    .map_err(|_| AutomationError::Corrupt)?;
    if result.rows_affected() != 1 {
        return Err(AutomationError::Corrupt);
    }
    Ok(())
}

async fn validate_retained_source_wire(
    connection: &mut SqliteConnection,
) -> Result<(), AutomationError> {
    let mut offset = 0_i64;
    loop {
        // Retained source packets are limited to 64 KiB. Bound materialization
        // before decoding; a forged larger value is rejected, never truncated.
        let rows = sqlx::query(
            "SELECT payload_digest, provider_effect_key,
                    CASE WHEN typeof(wire_payload) = 'blob'
                           AND length(wire_payload) BETWEEN 1 AND 65536
                         THEN wire_payload ELSE NULL END AS checked_wire
             FROM taskflow_effect_dispatch_attempts
             WHERE wire_payload IS NOT NULL
             ORDER BY owner_agent_id, run_id, step_id, attempt LIMIT 128 OFFSET ?",
        )
        .bind(offset)
        .fetch_all(&mut *connection)
        .await
        .map_err(|_| AutomationError::Corrupt)?;
        if rows.is_empty() {
            return Ok(());
        }
        offset = offset
            .checked_add(i64::try_from(rows.len()).map_err(|_| AutomationError::Corrupt)?)
            .ok_or(AutomationError::Corrupt)?;
        for row in rows {
            let digest: String = row
                .try_get("payload_digest")
                .map_err(|_| AutomationError::Corrupt)?;
            let key: String = row
                .try_get("provider_effect_key")
                .map_err(|_| AutomationError::Corrupt)?;
            ProviderEffectKey::parse(key).map_err(|_| AutomationError::Corrupt)?;
            let expected = Sha256Digest::parse(digest).map_err(|_| AutomationError::Corrupt)?;
            let wire: Vec<u8> = row
                .try_get("checked_wire")
                .map_err(|_| AutomationError::Corrupt)?;
            if Sha256Digest::for_bytes(&wire) != expected {
                return Err(AutomationError::Corrupt);
            }
        }
    }
}

#[cfg(test)]
#[path = "provider_recovery_migration_tests.rs"]
mod tests;
