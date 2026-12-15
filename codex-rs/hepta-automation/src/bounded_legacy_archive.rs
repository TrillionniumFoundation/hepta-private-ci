//! Transaction-local preservation, staging and exact row transfer.
//! Old migration receipts remain immutable evidence; canonical receipt rows
//! are recorded only after their real canonical SQL has executed.

use std::time::Instant;

use codex_hepta_contracts::AgentId;
use sqlx::Executor;
use sqlx::Sqlite;
use sqlx::Transaction;
use sqlx::migrate::Migrator;

use crate::AutomationError;
use crate::bounded_legacy::unavailable;

pub(crate) const ARCHIVE_SQL: &str = r#"
CREATE TABLE bounded_legacy_migrations_v1 (
    version BIGINT PRIMARY KEY,
    description TEXT NOT NULL,
    installed_on TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    success BOOLEAN NOT NULL,
    checksum BLOB NOT NULL,
    execution_time BIGINT NOT NULL
);
INSERT INTO bounded_legacy_migrations_v1
SELECT version, description, installed_on, success, checksum, execution_time
FROM _sqlx_migrations ORDER BY version;
CREATE TABLE bounded_legacy_schema_v1 (
    type TEXT NOT NULL,
    name TEXT PRIMARY KEY,
    tbl_name TEXT NOT NULL,
    sql TEXT
);
INSERT INTO bounded_legacy_schema_v1
SELECT type, name, tbl_name, sql FROM sqlite_schema
WHERE name NOT GLOB 'sqlite_*' AND name NOT GLOB 'bounded_legacy_*';
CREATE TABLE bounded_legacy_import_v1 (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    owner_agent_id TEXT NOT NULL,
    legacy_cut INTEGER NOT NULL CHECK (legacy_cut BETWEEN 20 AND 22),
    legacy_schema_version INTEGER NOT NULL CHECK (legacy_schema_version = 20),
    canonical_schema_version INTEGER NOT NULL CHECK (canonical_schema_version = 23)
);
"#;

pub(crate) const FREEZE_ARCHIVE_SQL: &str = r#"
CREATE TRIGGER bounded_legacy_migrations_no_insert BEFORE INSERT ON bounded_legacy_migrations_v1
BEGIN SELECT RAISE(ABORT, 'historical migration evidence is sealed'); END;
CREATE TRIGGER bounded_legacy_migrations_no_update BEFORE UPDATE ON bounded_legacy_migrations_v1
BEGIN SELECT RAISE(ABORT, 'historical migration evidence is sealed'); END;
CREATE TRIGGER bounded_legacy_migrations_no_delete BEFORE DELETE ON bounded_legacy_migrations_v1
BEGIN SELECT RAISE(ABORT, 'historical migration evidence is sealed'); END;
CREATE TRIGGER bounded_legacy_schema_no_insert BEFORE INSERT ON bounded_legacy_schema_v1
BEGIN SELECT RAISE(ABORT, 'historical schema evidence is sealed'); END;
CREATE TRIGGER bounded_legacy_schema_no_update BEFORE UPDATE ON bounded_legacy_schema_v1
BEGIN SELECT RAISE(ABORT, 'historical schema evidence is sealed'); END;
CREATE TRIGGER bounded_legacy_schema_no_delete BEFORE DELETE ON bounded_legacy_schema_v1
BEGIN SELECT RAISE(ABORT, 'historical schema evidence is sealed'); END;
CREATE TRIGGER bounded_legacy_import_no_insert BEFORE INSERT ON bounded_legacy_import_v1
BEGIN SELECT RAISE(ABORT, 'historical import identity is sealed'); END;
CREATE TRIGGER bounded_legacy_import_no_update BEFORE UPDATE ON bounded_legacy_import_v1
BEGIN SELECT RAISE(ABORT, 'historical import identity is sealed'); END;
CREATE TRIGGER bounded_legacy_import_no_delete BEFORE DELETE ON bounded_legacy_import_v1
BEGIN SELECT RAISE(ABORT, 'historical import identity is sealed'); END;
"#;

pub(crate) const STAGE_SQL: &str = r#"
ALTER TABLE circuit_v2_definitions RENAME TO __bounded_legacy_definitions_v1;
ALTER TABLE circuit_v2_runs RENAME TO __bounded_legacy_runs_v1;
ALTER TABLE circuit_v2_events RENAME TO __bounded_legacy_events_v1;
"#;

pub(crate) async fn preserve_and_stage(
    tx: &mut Transaction<'_, Sqlite>,
    owner: &AgentId,
    cut: i64,
) -> Result<(), AutomationError> {
    (&mut **tx)
        .execute(ARCHIVE_SQL)
        .await
        .map_err(unavailable)?;
    sqlx::query("INSERT INTO bounded_legacy_import_v1 VALUES (1, ?, ?, 20, 23)")
        .bind(owner.as_str())
        .bind(cut)
        .execute(&mut **tx)
        .await
        .map_err(unavailable)?;
    require_zero(
        tx,
        "SELECT count(*) FROM (
           SELECT * FROM _sqlx_migrations EXCEPT SELECT * FROM bounded_legacy_migrations_v1
         )",
    )
    .await?;
    require_zero(
        tx,
        "SELECT count(*) FROM (
           SELECT * FROM bounded_legacy_migrations_v1 EXCEPT SELECT * FROM _sqlx_migrations
         )",
    )
    .await?;
    (&mut **tx)
        .execute(FREEZE_ARCHIVE_SQL)
        .await
        .map_err(unavailable)?;
    (&mut **tx).execute(STAGE_SQL).await.map_err(unavailable)?;
    if cut >= 21 {
        sqlx::query("ALTER TABLE circuit_learning_outbox_v1 RENAME TO __bounded_legacy_outbox_v1")
            .execute(&mut **tx)
            .await
            .map_err(unavailable)?;
    }
    Ok(())
}

pub(crate) async fn apply_canonical(
    tx: &mut Transaction<'_, Sqlite>,
    migrator: &Migrator,
) -> Result<(), AutomationError> {
    sqlx::query("DELETE FROM _sqlx_migrations WHERE version >= 20")
        .execute(&mut **tx)
        .await
        .map_err(unavailable)?;
    for version in 20..=23 {
        let migration = migrator
            .iter()
            .find(|migration| migration.version == version)
            .ok_or(AutomationError::Corrupt)?;
        if migration.no_tx {
            return Err(AutomationError::Corrupt);
        }
        let started = Instant::now();
        (&mut **tx)
            .execute(migration.sql.clone())
            .await
            .map_err(unavailable)?;
        let execution_time = i64::try_from(started.elapsed().as_nanos()).unwrap_or(i64::MAX);
        sqlx::query(
            "INSERT INTO _sqlx_migrations
             (version, description, success, checksum, execution_time)
             VALUES (?, ?, 1, ?, ?)",
        )
        .bind(migration.version)
        .bind(&*migration.description)
        .bind(&*migration.checksum)
        .bind(execution_time)
        .execute(&mut **tx)
        .await
        .map_err(unavailable)?;
    }
    require_zero(
        tx,
        "SELECT count(*) FROM (
           SELECT * FROM _sqlx_migrations WHERE version <= 19
           EXCEPT SELECT * FROM bounded_legacy_migrations_v1 WHERE version <= 19
         )",
    )
    .await?;
    require_zero(
        tx,
        "SELECT count(*) FROM (
           SELECT * FROM bounded_legacy_migrations_v1 WHERE version <= 19
           EXCEPT SELECT * FROM _sqlx_migrations WHERE version <= 19
         )",
    )
    .await?;
    Ok(())
}

pub(crate) const COPY_SQL: &str = r#"
INSERT INTO bounded_circuit_v2_definitions
    (owner_agent_id, circuit_id, version, definition_digest, definition_json)
SELECT owner_agent_id, circuit_id, version, definition_digest, definition_json
FROM __bounded_legacy_definitions_v1;
INSERT INTO bounded_circuit_v2_runs
    (owner_agent_id, run_id, definition_digest, revision, state_json, state_digest, last_event_digest)
SELECT owner_agent_id, run_id, definition_digest, revision, state_json, state_digest, last_event_digest
FROM __bounded_legacy_runs_v1;
INSERT INTO bounded_circuit_v2_events
    (owner_agent_id, run_id, seq, command_id, command_digest, event_json, previous_digest, state_digest, event_digest)
SELECT owner_agent_id, run_id, seq, command_id, command_digest, event_json, previous_digest, state_digest, event_digest
FROM __bounded_legacy_events_v1;
"#;

pub(crate) const COPY_OUTBOX_21_SQL: &str = r#"
INSERT INTO bounded_circuit_learning_outbox_v1
    (owner_agent_id, run_id, intent_json, request_digest, acknowledged_head, retired)
SELECT owner_agent_id, run_id, intent_json, request_digest, acknowledged_head, 0
FROM __bounded_legacy_outbox_v1;
"#;

pub(crate) const COPY_OUTBOX_22_SQL: &str = r#"
INSERT INTO bounded_circuit_learning_outbox_v1
    (owner_agent_id, run_id, intent_json, request_digest, acknowledged_head, retired)
SELECT owner_agent_id, run_id, intent_json, request_digest, acknowledged_head, retired
FROM __bounded_legacy_outbox_v1;
"#;

pub(crate) async fn copy_and_compare(
    tx: &mut Transaction<'_, Sqlite>,
    cut: i64,
) -> Result<(), AutomationError> {
    (&mut **tx).execute(COPY_SQL).await.map_err(unavailable)?;
    if cut >= 21 {
        let sql = if cut == 21 {
            COPY_OUTBOX_21_SQL
        } else {
            COPY_OUTBOX_22_SQL
        };
        (&mut **tx).execute(sql).await.map_err(unavailable)?;
    }
    for query in [
        "SELECT count(*) FROM (SELECT * FROM __bounded_legacy_definitions_v1 EXCEPT SELECT * FROM bounded_circuit_v2_definitions)",
        "SELECT count(*) FROM (SELECT * FROM bounded_circuit_v2_definitions EXCEPT SELECT * FROM __bounded_legacy_definitions_v1)",
        "SELECT count(*) FROM (SELECT * FROM __bounded_legacy_runs_v1 EXCEPT SELECT * FROM bounded_circuit_v2_runs)",
        "SELECT count(*) FROM (SELECT * FROM bounded_circuit_v2_runs EXCEPT SELECT * FROM __bounded_legacy_runs_v1)",
        "SELECT count(*) FROM (SELECT * FROM __bounded_legacy_events_v1 EXCEPT SELECT * FROM bounded_circuit_v2_events)",
        "SELECT count(*) FROM (SELECT * FROM bounded_circuit_v2_events EXCEPT SELECT * FROM __bounded_legacy_events_v1)",
    ] {
        require_zero(tx, query).await?;
    }
    match cut {
        20 => {
            require_zero(
                tx,
                "SELECT count(*) FROM bounded_circuit_learning_outbox_v1",
            )
            .await?
        }
        21 => {
            require_zero(tx, "SELECT count(*) FROM (SELECT *, 0 AS retired FROM __bounded_legacy_outbox_v1 EXCEPT SELECT * FROM bounded_circuit_learning_outbox_v1)").await?;
            require_zero(tx, "SELECT count(*) FROM (SELECT * FROM bounded_circuit_learning_outbox_v1 EXCEPT SELECT *, 0 AS retired FROM __bounded_legacy_outbox_v1)").await?;
        }
        22 => {
            require_zero(tx, "SELECT count(*) FROM (SELECT * FROM __bounded_legacy_outbox_v1 EXCEPT SELECT * FROM bounded_circuit_learning_outbox_v1)").await?;
            require_zero(tx, "SELECT count(*) FROM (SELECT * FROM bounded_circuit_learning_outbox_v1 EXCEPT SELECT * FROM __bounded_legacy_outbox_v1)").await?;
        }
        _ => return Err(AutomationError::Corrupt),
    }
    Ok(())
}

pub(crate) const DROP_STAGING_SQL: &str = r#"
DROP TABLE __bounded_legacy_events_v1;
DROP TABLE __bounded_legacy_runs_v1;
DROP TABLE __bounded_legacy_definitions_v1;
"#;

pub(crate) async fn drop_staging(
    tx: &mut Transaction<'_, Sqlite>,
    cut: i64,
) -> Result<(), AutomationError> {
    if cut >= 21 {
        sqlx::query("DROP TABLE __bounded_legacy_outbox_v1")
            .execute(&mut **tx)
            .await
            .map_err(unavailable)?;
    }
    (&mut **tx)
        .execute(DROP_STAGING_SQL)
        .await
        .map_err(unavailable)?;
    Ok(())
}

async fn require_zero(
    tx: &mut Transaction<'_, Sqlite>,
    query: &'static str,
) -> Result<(), AutomationError> {
    let count: i64 = sqlx::query_scalar(query)
        .fetch_one(&mut **tx)
        .await
        .map_err(unavailable)?;
    if count != 0 {
        return Err(AutomationError::Corrupt);
    }
    Ok(())
}
