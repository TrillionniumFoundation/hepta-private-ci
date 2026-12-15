//! Fixtures execute the real historical migration SQL, not a relabelled
//! canonical ledger. Circuit rows are produced by the retained pure reducer.

use std::path::PathBuf;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use sqlx::Row;
use sqlx::SqlitePool;
use sqlx::migrate::Migrate;

use crate::CircuitEventV2;
use crate::CircuitLearningIntentV1;
use crate::bounded_legacy::HISTORICAL_SQL;
use crate::circuit_history::CircuitFenceIdentityV2;
use crate::circuit_history::CircuitLedgerEventV2;
use crate::circuit_journal;
use crate::circuit_profile::hash;
use crate::circuit_runtime_tests::completion;
use crate::circuit_runtime_tests::definition;
use crate::circuit_runtime_tests::digest;
use crate::circuit_runtime_tests::fence;
use crate::circuit_runtime_tests::start;

pub(super) static CANONICAL: sqlx::migrate::Migrator = sqlx::migrate!("./migrations");

pub(super) struct Fixture {
    pub _directory: tempfile::TempDir,
    pub root: PathBuf,
    pub owner: AgentId,
    pub pool: SqlitePool,
    pub history_digest: Sha256Digest,
    pub intent: Option<CircuitLearningIntentV1>,
}

pub(super) async fn original(cut: i64) -> Fixture {
    assert!((20..=23).contains(&cut));
    let directory = tempfile::tempdir().expect("fixture directory");
    let root = directory
        .path()
        .canonicalize()
        .expect("canonical parent")
        .join("automation");
    std::fs::create_dir_all(&root).expect("fixture root");
    let home = AbsolutePathBuf::try_from(root.clone()).expect("absolute fixture root");
    let pool = SqliteConfig::from_sqlite_home(home)
        .open_durable_evidence_pool(&root.join("automation_1.sqlite3"))
        .await
        .expect("historical durable pool");
    let owner = fence(1).owner_agent_id;
    let mut connection = pool.acquire().await.expect("fixture migration connection");
    connection
        .ensure_migrations_table("_sqlx_migrations")
        .await
        .expect("actual SQLx migration ledger");
    for version in 1..=cut {
        let migration = if version < 20 {
            CANONICAL
                .iter()
                .find(|migration| migration.version == version)
                .expect("retained common migration")
                .clone()
        } else {
            let (description, sql) = HISTORICAL_SQL[(version - 20) as usize];
            sqlx::migrate::Migration::new(
                version,
                description.into(),
                sqlx::migrate::MigrationType::Simple,
                sqlx::SqlStr::from_static(sql),
                false,
            )
        };
        connection
            .apply("_sqlx_migrations", &migration)
            .await
            .expect("actual SQLx application of original historical SQL");
        if version == 1 {
            sqlx::query("INSERT INTO automation_meta VALUES (1, 1, ?)")
                .bind(owner.as_str())
                .execute(&mut *connection)
                .await
                .expect("original owner");
        }
    }
    drop(connection);
    let (history_digest, intent) = seed_history(&pool, &owner, cut).await;
    Fixture {
        _directory: directory,
        root,
        owner,
        pool,
        history_digest,
        intent,
    }
}

async fn seed_history(
    pool: &SqlitePool,
    owner: &AgentId,
    cut: i64,
) -> (Sha256Digest, Option<CircuitLearningIntentV1>) {
    let definition = definition();
    let frozen = CircuitFenceIdentityV2::from_fence(&fence(1)).expect("fixture fence");
    let mut events = Vec::new();
    let created = CircuitLedgerEventV2::Created {
        start: start(),
        fence: frozen.clone(),
    };
    let (mut run, _) = created
        .replay(None, &definition, owner)
        .expect("original creation replay");
    events.push(("create".to_string(), created, run.clone()));
    let mut next = CircuitEventV2::Advance { quantum: 1 };
    for index in 0..3_u64 {
        let event = CircuitLedgerEventV2::Applied {
            fence: frozen.clone(),
            expected_revision: run.revision,
            now_ms: 11 + index,
            event: next,
        };
        let (result, dispatches) = event
            .replay(Some(&run), &definition, owner)
            .expect("original bounded command replay");
        run = result;
        events.push((format!("step-{index}"), event, run.clone()));
        next = if index == 0 {
            CircuitEventV2::Complete {
                completion: completion(&dispatches[0], &["done"], "retained-observation"),
            }
        } else {
            CircuitEventV2::Advance { quantum: 1 }
        };
    }
    assert!(run.outcome().is_some());
    assert_eq!(run.unresolved(), 0);
    let mut previous = Sha256Digest::for_bytes(b"hepta.circuit.genesis.v2");
    let mut rows = Vec::new();
    for (command, event, state) in events {
        let command_digest = hash("hepta.circuit.command.v2", &event).expect("command digest");
        let event_digest =
            circuit_journal::event_digest(&state, &command, &command_digest, &previous)
                .expect("event digest");
        rows.push((
            state.revision,
            command,
            command_digest,
            circuit_journal::encode(&event).expect("canonical event"),
            previous,
            state.state_digest().expect("state digest"),
            event_digest.clone(),
        ));
        previous = event_digest;
    }
    let mut tx = pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("seed transaction");
    let definition_digest = definition.definition_digest().expect("definition digest");
    sqlx::query("INSERT INTO circuit_v2_definitions VALUES (?, ?, ?, ?, ?)")
        .bind(owner.as_str())
        .bind(&definition.circuit_id)
        .bind(i64::from(definition.version))
        .bind(definition_digest.as_str())
        .bind(circuit_journal::encode(&definition).expect("definition"))
        .execute(&mut *tx)
        .await
        .expect("real legacy definition table");
    sqlx::query("INSERT INTO circuit_v2_runs VALUES (?, ?, ?, ?, ?, ?, ?)")
        .bind(owner.as_str())
        .bind(&run.run_id)
        .bind(definition_digest.as_str())
        .bind(i64::try_from(run.revision).expect("revision"))
        .bind(circuit_journal::encode(&run).expect("state"))
        .bind(run.state_digest().expect("state digest").as_str())
        .bind(previous.as_str())
        .execute(&mut *tx)
        .await
        .expect("real legacy run table");
    for (revision, command, command_digest, event, prior, state, event_digest) in rows {
        sqlx::query("INSERT INTO circuit_v2_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)")
            .bind(owner.as_str())
            .bind(&run.run_id)
            .bind(i64::try_from(revision).expect("seq"))
            .bind(command)
            .bind(command_digest.as_str())
            .bind(event)
            .bind(prior.as_str())
            .bind(state.as_str())
            .bind(event_digest.as_str())
            .execute(&mut *tx)
            .await
            .expect("real legacy event table");
    }
    let intent = if cut >= 21 {
        let objective = digest("retained-objective");
        let intent = CircuitLearningIntentV1 {
            operation_id: format!(
                "circuit.learning.{}",
                hash(
                    "hepta.circuit.learning-intent.v1",
                    &(owner, &run.run_id, &previous, &objective),
                )
                .expect("operation")
                .as_str()
            ),
            source_run_id: run.run_id,
            completed_task_receipt: previous.clone(),
            objective_digest: objective,
        };
        sqlx::query(
            "INSERT INTO circuit_learning_outbox_v1
             (owner_agent_id, run_id, intent_json, request_digest, acknowledged_head)
             VALUES (?, ?, ?, ?, ?)",
        )
        .bind(owner.as_str())
        .bind(&intent.source_run_id)
        .bind(circuit_journal::encode(&intent).expect("intent"))
        .bind(digest("retained-request").as_str())
        .bind(digest("retained-ack").as_str())
        .execute(&mut *tx)
        .await
        .expect("historical exact ACK");
        if cut >= 22 {
            sqlx::query("UPDATE circuit_learning_outbox_v1 SET retired=1")
                .execute(&mut *tx)
                .await
                .expect("historical retirement");
        }
        Some(intent)
    } else {
        None
    };
    tx.commit().await.expect("original history committed");
    (previous, intent)
}

pub(super) async fn quoted_rows(pool: &SqlitePool, query: &'static str) -> Vec<Vec<String>> {
    let rows = sqlx::query(query)
        .fetch_all(pool)
        .await
        .expect("snapshot rows");
    rows.iter()
        .map(|row| {
            (0..row.columns().len())
                .map(|index| {
                    row.try_get::<String, _>(index)
                        .expect("quoted SQLite value")
                })
                .collect()
        })
        .collect()
}

pub(super) async fn ledger(pool: &SqlitePool) -> Vec<Vec<String>> {
    quoted_rows(
        pool,
        "SELECT quote(version),quote(description),quote(installed_on),
                quote(success),quote(checksum),quote(execution_time)
         FROM _sqlx_migrations ORDER BY version",
    )
    .await
}

pub(super) async fn archived_ledger(pool: &SqlitePool) -> Vec<Vec<String>> {
    quoted_rows(
        pool,
        "SELECT quote(version),quote(description),quote(installed_on),
                quote(success),quote(checksum),quote(execution_time)
         FROM bounded_legacy_migrations_v1 ORDER BY version",
    )
    .await
}

pub(super) async fn snapshot(pool: &SqlitePool, cut: i64) -> Vec<Vec<Vec<String>>> {
    let mut result = vec![
        quoted_rows(pool,
            "SELECT quote(type),quote(name),quote(tbl_name),quote(sql)
             FROM sqlite_schema WHERE name NOT GLOB 'sqlite_*' ORDER BY type,name",
        ).await,
        ledger(pool).await,
        quoted_rows(pool,
            "SELECT quote(owner_agent_id),quote(circuit_id),quote(version),quote(definition_digest),quote(definition_json)
             FROM circuit_v2_definitions ORDER BY owner_agent_id,circuit_id,version",
        ).await,
        quoted_rows(pool,
            "SELECT quote(owner_agent_id),quote(run_id),quote(definition_digest),quote(revision),
                    quote(state_json),quote(state_digest),quote(last_event_digest)
             FROM circuit_v2_runs ORDER BY owner_agent_id,run_id",
        ).await,
        quoted_rows(pool,
            "SELECT quote(owner_agent_id),quote(run_id),quote(seq),quote(command_id),
                    quote(command_digest),quote(event_json),quote(previous_digest),quote(state_digest),quote(event_digest)
             FROM circuit_v2_events ORDER BY owner_agent_id,run_id,seq",
        ).await,
    ];
    if cut == 21 {
        result.push(quoted_rows(pool,
            "SELECT quote(owner_agent_id),quote(run_id),quote(intent_json),quote(request_digest),quote(acknowledged_head)
             FROM circuit_learning_outbox_v1 ORDER BY owner_agent_id,run_id",
        ).await);
    } else if cut >= 22 {
        result.push(quoted_rows(pool,
            "SELECT quote(owner_agent_id),quote(run_id),quote(intent_json),quote(request_digest),quote(acknowledged_head),quote(retired)
             FROM circuit_learning_outbox_v1 ORDER BY owner_agent_id,run_id",
        ).await);
    }
    result
}

pub(super) async fn seed_raw_material(pool: &SqlitePool, owner: &AgentId) -> Vec<u8> {
    // Schema-valid dependency rows make the raw-byte refusal observable. This
    // fixture does not claim a valid TaskFlow causal history or effect authority.
    let payload = b"\0synthetic-raw-recovery-marker\xff".to_vec();
    let mut tx = pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("raw fixture transaction");
    sqlx::query("INSERT INTO taskflow_definitions VALUES (?, 'raw-fixture', 1, ?, '{}', 1, 1)")
        .bind(owner.as_str())
        .bind(digest("raw-definition").as_str())
        .execute(&mut *tx)
        .await
        .expect("raw fixture definition");
    sqlx::query(
        "INSERT INTO taskflow_runs (
           owner_agent_id, run_id, workflow_id, workflow_version, definition_digest,
           thread_id, state, revision, current_node, state_digest, cancel_requested,
           created_at_ms, updated_at_ms
         ) VALUES (?, 'raw-run', 'raw-fixture', 1, ?, 'raw-thread', 'queued', 0,
                   'start', ?, 0, 1, 1)",
    )
    .bind(owner.as_str())
    .bind(digest("raw-definition").as_str())
    .bind(digest("raw-state").as_str())
    .execute(&mut *tx)
    .await
    .expect("raw fixture run");
    sqlx::query(
        "INSERT INTO taskflow_effect_dispatch_attempts (
           owner_agent_id, run_id, step_id, attempt, intent_digest, payload_digest,
           binding_digest, destination_id, authority_epoch, grant_id, grant_nonce_digest,
           record_command_id, started_at_ms, provider_effect_key, wire_payload
         ) VALUES (?, 'raw-run', 'raw-step', 1, ?, ?, ?, 'raw-destination', 1,
                   'raw-grant', ?, 'raw-record', 1, ?, ?)",
    )
    .bind(owner.as_str())
    .bind(digest("raw-intent").as_str())
    .bind(Sha256Digest::for_bytes(&payload).as_str())
    .bind(digest("raw-binding").as_str())
    .bind(digest("raw-nonce").as_str())
    .bind(format!(
        "provider-effect:v1:{}",
        digest("raw-provider").as_str()
    ))
    .bind(&payload)
    .execute(&mut *tx)
    .await
    .expect("retained raw payload");
    tx.commit().await.expect("raw bytes committed to live WAL");
    payload
}
