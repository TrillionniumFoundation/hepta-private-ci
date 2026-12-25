//! Current-owner assertions for the actual Source16d namespace transfer.

use super::*;
use crate::bounded_circuit_v2::CircuitRunV2;
use crate::circuit_history::CircuitFenceIdentityV2;
use crate::circuit_history::CircuitLedgerEventV2;
use crate::circuit_journal::event_digest;
use crate::circuit_profile::hash;
use crate::circuit_runtime_tests::{definition, fence, start};
use crate::{
    CircuitActivationStatusV2, CircuitCommandStatusV2, CircuitCommandV2, CircuitDispatchV2,
    CircuitEventV2, CircuitLeaseClaimV2, TaskFlowError,
};

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
const OWNER: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";

pub(super) async fn owner_copy(pool: &SqlitePool) -> TestResult<(tempfile::TempDir, SqlitePool)> {
    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let path = root.join(AUTOMATION_DB_FILENAME);
    sqlx::query("VACUUM INTO ?")
        .bind(path.to_str().ok_or("non-UTF8 fixture path")?)
        .execute(pool)
        .await?;
    let copied = SqliteConfig::new_for_testing(AbsolutePathBuf::try_from(root)?)
        .open_durable_evidence_pool(&path)
        .await?;
    Ok((directory, copied))
}

async fn full_source_owner() -> TestResult<(tempfile::TempDir, SqlitePool)> {
    let (_original, pool) = historical_recovery_pool(HistoricalProfile::Circuit).await;
    complete_original_history(&pool).await?;
    let copied = owner_copy(&pool).await?;
    pool.close().await;
    Ok(copied)
}

async fn open_current(directory: &tempfile::TempDir) -> Result<AutomationStore, AutomationError> {
    AutomationStore::open_root(
        directory
            .path()
            .canonicalize()
            .map_err(|_| AutomationError::Unavailable)?,
        AgentId::parse(OWNER).map_err(|_| AutomationError::Invalid)?,
    )
    .await
}

#[tokio::test]
async fn partial_bounded_history_completes_original_sql_before_transfer() {
    for profile in [
        HistoricalProfile::CircuitPrefix20,
        HistoricalProfile::CircuitPrefix21,
    ] {
        for cut in [RestartCut::BeforeRelabel, RestartCut::AfterRelabel] {
            reopen_recovery_history(profile, cut).await;
        }
    }
}

#[tokio::test]
async fn independently_first_provider_history_keeps_each_bounded_restart_cut() -> TestResult {
    for last_bounded in 20..=22 {
        let (_original, pool) = historical_recovery_pool(HistoricalProfile::ProviderRecovery).await;
        reconcile_legacy_migration_ids(&pool).await?;
        let mut connection = pool.acquire().await?;
        for version in 20..=last_bounded {
            let migration = MIGRATOR
                .iter()
                .find(|migration| migration.version == version)
                .ok_or("missing original bounded migration")?;
            connection.apply("_sqlx_migrations", migration).await?;
        }
        drop(connection);
        let original = migration_records(&pool).await;
        let (directory, copied) = owner_copy(&pool).await?;
        let current = open_current(&directory).await?;
        let after = migration_records(&current.pool).await;
        for record in original {
            assert!(after.contains(&record));
        }
        assert_eq!(after.len(), SOURCE_MIGRATOR.iter().count());
        current.close().await;
        copied.close().await;
        pool.close().await;
    }
    Ok(())
}

#[tokio::test]
async fn source_checksum_set_and_complete_schema_are_both_required() -> TestResult {
    for mutation in [
        "UPDATE _sqlx_migrations SET checksum = x'00' WHERE version = 7",
        "UPDATE _sqlx_migrations SET success = 0 WHERE version = 20",
        "UPDATE _sqlx_migrations SET success = 2 WHERE version = 20",
        "DELETE FROM _sqlx_migrations WHERE version = 7",
        "INSERT INTO _sqlx_migrations(version,description,installed_on,success,checksum,execution_time)
             SELECT 99,description,installed_on,success,checksum,execution_time
             FROM _sqlx_migrations WHERE version = 23",
        "DROP TRIGGER circuit_v2_definition_no_update",
        "DROP INDEX circuit_learning_outbox_pending_v1",
        "CREATE TABLE unrelated_source_object (value TEXT)",
    ] {
        let (directory, pool) = full_source_owner().await?;
        sqlx::query(mutation).execute(&pool).await?;
        let before = migration_records(&pool).await;
        assert!(open_current(&directory).await.is_err(), "accepted altered source: {mutation}");
        assert_eq!(migration_records(&pool).await, before, "failed admission rewrote history");
        assert_eq!(
            sqlx::query_scalar::<_, i64>("SELECT count(*) FROM sqlite_schema
                WHERE type = 'table' AND name = 'taskflow_effect_dispatch_payloads'")
                .fetch_one(&pool).await?,
            0,
        );
        pool.close().await;
    }
    Ok(())
}

#[tokio::test]
async fn source_foreign_logical_owner_is_denied_before_transfer_commits() -> TestResult {
    let (directory, pool) = full_source_owner().await?;
    sqlx::query("INSERT INTO taskflow_definitions VALUES (?, 'foreign', 1, ?, '{}', 1, 10)")
        .bind("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13")
        .bind(Sha256Digest::for_bytes(b"foreign definition").as_str())
        .execute(&pool)
        .await?;
    let before = migration_records(&pool).await;
    assert!(matches!(
        open_current(&directory).await,
        Err(AutomationError::AccessDenied)
    ));
    assert_eq!(migration_records(&pool).await, before);
    assert_eq!(
        sqlx::query_scalar::<_, i64>("SELECT schema_version FROM automation_meta")
            .fetch_one(&pool)
            .await?,
        20
    );
    pool.close().await;
    Ok(())
}

#[tokio::test]
async fn source_transfer_rolls_back_with_its_original_sqlx_records() -> TestResult {
    let (directory, pool) = full_source_owner().await?;
    let before = migration_records(&pool).await;
    let mut tx = pool.begin_with("BEGIN IMMEDIATE").await?;
    assert!(try_migrate(&mut tx).await?);
    assert_eq!(
        sqlx::query_scalar::<_, i64>("SELECT schema_version FROM automation_meta")
            .fetch_one(&mut *tx)
            .await?,
        27
    );
    tx.rollback().await?;
    assert_eq!(migration_records(&pool).await, before);
    assert_eq!(
        sqlx::query_scalar::<_, i64>("SELECT schema_version FROM automation_meta")
            .fetch_one(&pool)
            .await?,
        20
    );
    assert_eq!(
        sqlx::query_scalar::<_, i64>(
            "SELECT count(*) FROM sqlite_schema
        WHERE name = 'bounded_circuit_v2_definitions'"
        )
        .fetch_one(&pool)
        .await?,
        0
    );
    let current = open_current(&directory).await?;
    for record in before {
        assert!(migration_records(&current.pool).await.contains(&record));
    }
    current.close().await;
    pool.close().await;
    Ok(())
}

#[tokio::test]
async fn already_bridged_source_history_cannot_hide_a_changed_trigger() -> TestResult {
    let (directory, pool) = full_source_owner().await?;
    let current = open_current(&directory).await?;
    current.close().await;
    let before = migration_records(&pool).await;
    sqlx::query("DROP TRIGGER taskflow_effect_dispatch_payloads_no_update")
        .execute(&pool)
        .await?;
    assert!(open_current(&directory).await.is_err());
    assert_eq!(migration_records(&pool).await, before);
    pool.close().await;
    Ok(())
}

async fn seed_original_circuit(pool: &SqlitePool) -> TestResult<(CircuitRunV2, CircuitDispatchV2)> {
    // The actual original reducer, serialization and digest functions produce
    // these historical records. Only their old source table names are written.
    let owner = AgentId::parse(OWNER)?;
    let definition = definition();
    let writer = fence(1)?;
    let created_event = CircuitLedgerEventV2::Created {
        start: start(),
        fence: CircuitFenceIdentityV2::from_fence(&writer)?,
    };
    let (created, _) = created_event.replay(None, &definition, &owner)?;
    let advance = CircuitLedgerEventV2::Applied {
        fence: CircuitFenceIdentityV2::from_fence(&writer)?,
        expected_revision: created.revision(),
        now_ms: 11,
        event: CircuitEventV2::Advance { quantum: 1 },
    };
    let (active, mut dispatches) = advance.replay(Some(&created), &definition, &owner)?;
    assert_eq!(dispatches.len(), 1);
    let dispatch = dispatches.pop().ok_or("missing original dispatch")?;
    let mut previous = Sha256Digest::for_bytes(b"hepta.circuit.genesis.v2");
    let mut events = Vec::new();
    for (name, event, run) in [
        ("create", created_event, &created),
        ("advance", advance, &active),
    ] {
        let command_digest = hash("hepta.circuit.command.v2", &event)?;
        let digest = event_digest(run, name, &command_digest, &previous)?;
        events.push((
            name,
            event,
            run.revision(),
            command_digest,
            previous,
            run.state_digest()?,
            digest.clone(),
        ));
        previous = digest;
    }
    let mut tx = pool.begin_with("BEGIN IMMEDIATE").await?;
    sqlx::query("INSERT INTO circuit_v2_definitions VALUES (?, ?, ?, ?, ?)")
        .bind(OWNER)
        .bind(&definition.circuit_id)
        .bind(i64::from(definition.version))
        .bind(definition.definition_digest()?.as_str())
        .bind(serde_json::to_string(&definition)?)
        .execute(&mut *tx)
        .await?;
    sqlx::query("INSERT INTO circuit_v2_runs VALUES (?, ?, ?, ?, ?, ?, ?)")
        .bind(OWNER)
        .bind(active.run_id())
        .bind(active.definition_digest.as_str())
        .bind(i64::try_from(active.revision())?)
        .bind(serde_json::to_string(&active)?)
        .bind(active.state_digest()?.as_str())
        .bind(previous.as_str())
        .execute(&mut *tx)
        .await?;
    for (name, event, revision, command, previous, state, digest) in events {
        sqlx::query("INSERT INTO circuit_v2_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)")
            .bind(OWNER)
            .bind(active.run_id())
            .bind(i64::try_from(revision)?)
            .bind(name)
            .bind(command.as_str())
            .bind(serde_json::to_string(&event)?)
            .bind(previous.as_str())
            .bind(state.as_str())
            .bind(digest.as_str())
            .execute(&mut *tx)
            .await?;
    }
    tx.commit().await?;
    Ok((active, dispatch))
}

#[tokio::test]
async fn source_nonempty_circuit_replays_pending_work_without_redispatch() -> TestResult {
    let (directory, pool) = full_source_owner().await?;
    let (original, dispatch) = seed_original_circuit(&pool).await?;
    let original_json: String = sqlx::query_scalar("SELECT state_json FROM circuit_v2_runs")
        .fetch_one(&pool)
        .await?;
    let current = open_current(&directory).await?;
    assert_eq!(
        current.bounded_circuit_run("run-1").await?,
        Some(original.clone())
    );
    assert_eq!(
        sqlx::query_scalar::<_, String>("SELECT state_json FROM bounded_circuit_v2_runs")
            .fetch_one(&current.pool)
            .await?,
        original_json
    );
    let command = CircuitCommandV2 {
        run_id: "run-1".into(),
        command_id: "advance".into(),
        fence: fence(1)?,
        expected_revision: 0,
        now_ms: 11,
        event: CircuitEventV2::Advance { quantum: 1 },
    };
    let duplicate = current.apply_bounded_circuit_command(&command).await?;
    assert_eq!(duplicate.status, CircuitCommandStatusV2::AlreadyApplied);
    assert_eq!(duplicate.run, original);
    assert!(duplicate.dispatches.is_empty());
    let changed = CircuitCommandV2 {
        event: CircuitEventV2::Advance { quantum: 2 },
        ..command
    };
    assert!(matches!(
        current.apply_bounded_circuit_command(&changed).await,
        Err(TaskFlowError::Conflict(_))
    ));
    let successor = current
        .claim_bounded_circuit_run(&CircuitLeaseClaimV2 {
            run_id: "run-1".into(),
            command_id: "successor".into(),
            fence: fence(2)?,
            expected_revision: original.revision(),
            now_ms: 110,
            lease_duration_ms: 100,
        })
        .await?;
    assert!(successor.dispatches.is_empty());
    assert_eq!(
        successor.run.activations()[&dispatch.activation_id].status,
        CircuitActivationStatusV2::Indeterminate
    );
    assert_eq!(
        successor.run.activations()[&dispatch.activation_id].input_digest,
        original.activations()[&dispatch.activation_id].input_digest
    );
    assert_eq!(
        successor.run.activations()[&dispatch.activation_id].activation_id,
        dispatch.activation_id
    );
    current.close().await;
    let restarted = open_current(&directory).await?;
    assert_eq!(
        restarted.bounded_circuit_run("run-1").await?,
        Some(successor.run)
    );
    restarted.close().await;
    pool.close().await;
    Ok(())
}
