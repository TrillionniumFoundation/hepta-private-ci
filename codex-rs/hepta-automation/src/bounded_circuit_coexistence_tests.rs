//! The two V2 profiles share an owner database without sharing types or rows.

use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;
use sqlx::Row;

use crate::AutomationStore;
use crate::CircuitDefinitionV2;
use crate::CircuitEdgeV1;
use crate::CircuitFleetLeaseRefV1;
use crate::CircuitNodeRoleV1;
use crate::CircuitNodeV1;
use crate::NeuralCircuitCandidateInputV1;
use crate::NeuralCircuitCandidateV1;
use crate::circuit_runtime_tests::completion;
use crate::circuit_runtime_tests::definition;
use crate::circuit_runtime_tests::digest;
use crate::circuit_runtime_tests::fence;
use crate::circuit_runtime_tests::start;

fn neural_definition() -> CircuitDefinitionV2 {
    let source = NeuralCircuitCandidateV1::new(NeuralCircuitCandidateInputV1 {
        circuit_id: "bounded-retrieval".to_string(),
        version: 1,
        predecessor_digest: None,
        entry_node: "work".to_string(),
        nodes: vec![
            CircuitNodeV1::new("work", CircuitNodeRoleV1::Decide),
            CircuitNodeV1::new("success", CircuitNodeRoleV1::ExitSuccess),
            CircuitNodeV1::new("failure", CircuitNodeRoleV1::ExitFailure),
        ],
        edges: vec![
            CircuitEdgeV1::new("work", "success"),
            CircuitEdgeV1::new("work", "failure"),
        ],
        capability_set: vec![],
        route_policy_digest: digest("neural-route"),
        parameter_bundle_digest: digest("neural-bundle"),
        resource_profile_digest: digest("neural-resources"),
    })
    .expect("existing V1 definition");
    CircuitDefinitionV2::from_neural_circuit_v1(&source).expect("existing neural V2 definition")
}

fn lease(definition: &CircuitDefinitionV2) -> CircuitFleetLeaseRefV1 {
    CircuitFleetLeaseRefV1 {
        allocation_id: "coexistence-allocation".to_string(),
        host_id: "fixture-host".to_string(),
        host_generation: 1,
        authority_epoch: 1,
        lease_generation: 1,
        expires_at_ms: 1_000,
        semantic_digest: digest("allocation"),
        verified_use_witness_digest: digest("fixture-use-witness"),
        resource_profile_digest: definition.resource_profile_digest.clone(),
        remaining_projection_digest: digest("remaining"),
    }
}

async fn store() -> (tempfile::TempDir, AutomationStore) {
    let directory = tempfile::tempdir().expect("private owner fixture");
    let root = directory
        .path()
        .canonicalize()
        .expect("canonical owner")
        .join("automation");
    let store = AutomationStore::open_root(root, fence(/*generation*/ 1).owner_agent_id)
        .await
        .expect("normal owner open");
    (directory, store)
}

async fn start_neural(store: &AutomationStore) -> crate::CircuitRunV2 {
    let definition = neural_definition();
    store
        .register_circuit_definition_v2(&definition, /*registered_at_ms*/ 10)
        .await
        .expect("current neural registration");
    store
        .start_circuit_run_v2(
            "run-1",
            &definition,
            &digest("neural-input"),
            &lease(&definition),
            /*now_ms*/ 10,
        )
        .await
        .expect("current neural run")
}

#[tokio::test]
async fn current_and_bounded_v2_profiles_keep_equal_names_in_separate_tables() {
    assert_ne!(
        std::any::TypeId::of::<crate::CircuitRunV2>(),
        std::any::TypeId::of::<crate::bounded_circuit_v2::CircuitRunV2>(),
    );
    assert_ne!(
        std::any::TypeId::of::<crate::CircuitActivationV2>(),
        std::any::TypeId::of::<crate::bounded_circuit_v2::CircuitActivationV2>(),
    );
    assert_ne!(
        std::any::TypeId::of::<crate::CircuitNodeV2>(),
        std::any::TypeId::of::<crate::bounded_circuit_v2::CircuitNodeV2>(),
    );
    assert_ne!(
        std::any::TypeId::of::<crate::CircuitEdgeV2>(),
        std::any::TypeId::of::<crate::bounded_circuit_v2::CircuitEdgeV2>(),
    );
    let (_directory, store) = store().await;
    let original = start_neural(&store).await;
    let original_definition = store
        .circuit_definition_v2("bounded-retrieval", /*version*/ 1)
        .await
        .expect("current definition");
    assert_eq!(
        store
            .bounded_circuit_run("run-1")
            .await
            .expect("bounded absence"),
        None
    );
    assert_eq!(
        store.circuit_drain_blockers().await.expect("bounded drain"),
        0
    );

    let created = store
        .create_bounded_circuit_run(&definition(), &start(), &fence(/*generation*/ 1))
        .await
        .expect("same IDs in the bounded profile");
    let advanced = store
        .apply_bounded_circuit_command(&crate::CircuitCommandV2 {
            run_id: "run-1".to_string(),
            command_id: "bounded-advance".to_string(),
            fence: fence(/*generation*/ 1),
            expected_revision: created.run.revision(),
            now_ms: 11,
            event: crate::CircuitEventV2::Advance { quantum: 1 },
        })
        .await
        .expect("bounded profile advances");
    assert_eq!(advanced.dispatches.len(), 1);
    assert_eq!(
        store.circuit_run_v2("run-1").await.expect("current run"),
        Some(original.clone())
    );
    assert_eq!(
        store
            .circuit_definition_v2("bounded-retrieval", /*version*/ 1)
            .await
            .expect("current definition"),
        original_definition,
    );
    for query in [
        "SELECT COUNT(*) FROM circuit_v2_definitions",
        "SELECT COUNT(*) FROM circuit_v2_runs",
        "SELECT COUNT(*) FROM bounded_circuit_v2_definitions",
        "SELECT COUNT(*) FROM bounded_circuit_v2_runs",
    ] {
        let count: i64 = sqlx::query_scalar(query)
            .fetch_one(store.taskflow_pool())
            .await
            .expect("fixed fixture table");
        assert_eq!(count, 1);
    }
    let root = store.path().parent().expect("owner root").to_path_buf();
    let owner = store.owner_agent_id().clone();
    store.close().await;
    drop(store);
    let reopened = AutomationStore::open_root(root, owner)
        .await
        .expect("same owner reopens");
    assert_eq!(
        reopened
            .circuit_run_v2("run-1")
            .await
            .expect("neural replay"),
        Some(original)
    );
    assert_eq!(
        reopened
            .bounded_circuit_run("run-1")
            .await
            .expect("bounded replay"),
        Some(advanced.run)
    );
    reopened.close().await;
}

#[tokio::test]
async fn bounded_learning_outbox_foreign_key_cannot_bind_a_neural_run() {
    let (_directory, store) = store().await;
    let original = start_neural(&store).await;
    let enabled: i64 = sqlx::query_scalar("PRAGMA foreign_keys")
        .fetch_one(store.taskflow_pool())
        .await
        .expect("FK policy");
    assert_eq!(enabled, 1);
    let foreign_keys = sqlx::query("PRAGMA foreign_key_list(bounded_circuit_learning_outbox_v1)")
        .fetch_all(store.taskflow_pool())
        .await
        .expect("outbox FK shape");
    assert_eq!(foreign_keys.len(), 2);
    assert!(
        foreign_keys
            .iter()
            .all(|row| row.try_get::<String, _>("table").expect("FK parent")
                == "bounded_circuit_v2_runs")
    );
    let rejected = sqlx::query(
        "INSERT INTO bounded_circuit_learning_outbox_v1
         (owner_agent_id, run_id, intent_json, request_digest, acknowledged_head)
         VALUES (?, 'run-1', '{}', NULL, NULL)",
    )
    .bind(store.owner_agent_id().as_str())
    .execute(store.taskflow_pool())
    .await
    .expect_err("a same-ID neural run cannot satisfy the bounded FK");
    match rejected {
        sqlx::Error::Database(error) => assert_eq!(error.code().as_deref(), Some("787")),
        other => panic!("expected SQLite foreign-key rejection, got {other}"),
    }

    let mut receipt = store
        .create_bounded_circuit_run(&definition(), &start(), &fence(/*generation*/ 1))
        .await
        .expect("bounded run");
    let mut event = crate::CircuitEventV2::Advance { quantum: 1 };
    for index in 0..3 {
        receipt = store
            .apply_bounded_circuit_command(&crate::CircuitCommandV2 {
                run_id: "run-1".to_string(),
                command_id: format!("bounded-terminal-{index}"),
                fence: fence(/*generation*/ 1),
                expected_revision: receipt.run.revision(),
                now_ms: 11 + index,
                event,
            })
            .await
            .expect("bounded terminal transition");
        event = if index == 0 {
            crate::CircuitEventV2::Complete {
                completion: completion(&receipt.dispatches[0], &["done"], "bounded-result"),
            }
        } else {
            crate::CircuitEventV2::Advance { quantum: 1 }
        };
    }
    let trace = store
        .bounded_circuit_committed_trace("run-1")
        .await
        .expect("verified bounded history")
        .expect("bounded run");
    let intent = store
        .enqueue_circuit_learning(&trace, digest("bounded-objective"))
        .await
        .expect("outbox accepts the bounded history");
    assert_eq!(&intent.completed_task_receipt, trace.history_digest());
    assert_eq!(
        store
            .circuit_run_v2("run-1")
            .await
            .expect("current neural run"),
        Some(original)
    );
    assert!(
        sqlx::query("PRAGMA foreign_key_check")
            .fetch_all(store.taskflow_pool())
            .await
            .expect("complete FK check")
            .is_empty()
    );
    store.close().await;
}

#[tokio::test]
async fn forward_bounded_migration_preserves_all_twenty_two_current_checksums_and_neural_rows() {
    let directory = tempfile::tempdir().expect("private migration fixture");
    let root = directory
        .path()
        .canonicalize()
        .expect("canonical fixture")
        .join("automation");
    std::fs::create_dir(&root).expect("owner directory");
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(&root, std::fs::Permissions::from_mode(0o700))
            .expect("private owner permissions");
    }
    let sqlite_home = AbsolutePathBuf::try_from(root.clone()).expect("absolute fixture owner");
    let pool = SqliteConfig::from_sqlite_home(sqlite_home)
        .open_durable_evidence_pool(&root.join("automation_1.sqlite3"))
        .await
        .expect("real durable v22 fixture through the existing state factory");
    sqlx::migrate!("./migrations")
        .run_to(22, &pool)
        .await
        .expect("exact current lineage");
    let owner = fence(/*generation*/ 1).owner_agent_id;
    sqlx::query(
        "INSERT INTO automation_meta (singleton, schema_version, owner_agent_id) VALUES (1, 22, ?)",
    )
    .bind(owner.as_str())
    .execute(&pool)
    .await
    .expect("v22 owner identity");
    let definition = neural_definition();
    sqlx::query(
        "INSERT INTO circuit_v2_definitions
         (owner_agent_id, circuit_id, version, definition_digest, definition_json,
          compatibility_source_digest, registered_at_ms)
         VALUES (?, ?, ?, ?, ?, ?, ?)",
    )
    .bind(owner.as_str())
    .bind(&definition.circuit_id)
    .bind(i64::from(definition.version))
    .bind(definition.definition_digest.as_str())
    .bind(serde_json::to_string(&definition).expect("canonical current definition"))
    .bind(
        definition
            .compatibility_source_digest
            .as_ref()
            .map(codex_hepta_contracts::Sha256Digest::as_str),
    )
    .bind(10_i64)
    .execute(&pool)
    .await
    .expect("existing neural row before upgrade");
    let before: Vec<(i64, Vec<u8>, bool)> =
        sqlx::query_as("SELECT version, checksum, success FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&pool)
            .await
            .expect("actual original checksums");
    assert_eq!(before.len(), 22);
    assert!(before.iter().all(|(_, _, success)| *success));
    pool.close().await;
    drop(pool);

    let store = AutomationStore::open_root(root, owner)
        .await
        .expect("one forward migration");
    let after: Vec<(i64, Vec<u8>, bool)> = sqlx::query_as(
        "SELECT version, checksum, success FROM _sqlx_migrations WHERE version <= 22 ORDER BY version",
    ).fetch_all(store.taskflow_pool()).await.expect("retained original checksums");
    assert_eq!(after, before);
    assert_eq!(
        store
            .circuit_definition_v2(&definition.circuit_id, definition.version)
            .await
            .expect("retained current row"),
        Some(definition),
    );
    let new_migrations: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM _sqlx_migrations WHERE version = 23 AND success = 1",
    )
    .fetch_one(store.taskflow_pool())
    .await
    .expect("new migration identity");
    assert_eq!(new_migrations, 1);
    let schema: i64 =
        sqlx::query_scalar("SELECT schema_version FROM automation_meta WHERE singleton = 1")
            .fetch_one(store.taskflow_pool())
            .await
            .expect("new owner schema");
    assert_eq!(schema, i64::from(crate::AUTOMATION_SCHEMA_VERSION));
    let columns = sqlx::query("PRAGMA table_info(taskflow_effect_dispatch_attempts)")
        .fetch_all(store.taskflow_pool())
        .await
        .expect("current provider identity schema");
    let names: Vec<String> = columns
        .iter()
        .map(|row| row.try_get("name").expect("column name"))
        .collect();
    assert!(names.iter().any(|name| name == "provider_effect_key"));
    assert!(!names.iter().any(|name| name == "wire_payload"));
    assert_eq!(
        store
            .bounded_circuit_run("run-1")
            .await
            .expect("new profile starts empty"),
        None
    );
    store.close().await;
}
