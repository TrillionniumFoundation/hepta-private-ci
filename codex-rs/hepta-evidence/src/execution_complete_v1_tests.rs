//! Original SQLite recovery and adversarial transaction tests.
//!
//! Real SQLite is used; no Codex, tools, signing issuer or provider effects.

use codex_hepta_contracts::ProviderEffectIntent;
use codex_hepta_contracts::ProviderEffectKey;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_contracts::execution_contract_v1::ExecutionIntentV1;
use codex_hepta_contracts::execution_contract_v1::ExecutionTargetV1;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use tempfile::TempDir;

use crate::EvidenceError;
use crate::HeptaEvidenceStore;
use crate::execution_preparation_v1::ExecutionPreparationReadbackStatusV1;

const PAYLOAD: &[u8] = b"fake-execution-input-not-a-tool-call";

fn config(temp: &TempDir) -> SqliteConfig {
    SqliteConfig::new_for_testing(
        AbsolutePathBuf::try_from(temp.path().to_path_buf()).expect("private test home"),
    )
}

fn intent() -> ExecutionIntentV1 {
    ExecutionIntentV1 {
        schema_version: 1,
        operation_id: "operation:complete-restore".into(),
        subject_id: "agent:isolated".into(),
        scope_id: "scope:test".into(),
        destination_id: "codex:exec-server".into(),
        target: ExecutionTargetV1::CodexExecServerProcess,
        generation: 5,
        fence: 8,
        authority_epoch: 13,
        payload_sha256: Sha256Digest::for_bytes(PAYLOAD),
        payload_bytes: PAYLOAD.len() as u32,
        deadline_unix_ms: 1_800_000_000_000,
        max_wall_ms: 10_000,
    }
}

fn original_effect_intent(source: &ExecutionIntentV1) -> ProviderEffectIntent {
    let key = ProviderEffectKey::for_operation(
        "hepta.execution.prepare-only.v1",
        &format!("{}|{}", source.subject_id, source.scope_id),
        &source.operation_id,
    )
    .expect("occurrence key");
    ProviderEffectIntent::new(
        key,
        Sha256Digest::for_bytes(&serde_json::to_vec(source).expect("serializable")),
    )
}

#[tokio::test]
async fn existing_evidence_upgrade_keeps_prior_migrations_and_digest_only_rows() {
    let temp = TempDir::new().expect("temp");
    let sqlite = config(&temp);
    let database_path = sqlite
        .home()
        .join(crate::recovery_frontier::EVIDENCE_DATABASE_LINEAGE);
    let old_pool = sqlite
        .open_durable_evidence_pool(&database_path)
        .await
        .expect("create old evidence database");
    let mut previous = sqlx::migrate!("./migrations");
    let mut migrations = previous.migrations.into_owned();
    // Keep this historical fixture at the original 1..=16 migration boundary.
    // Current time-floor migrations 18/19 have their own upgrade regression below.
    migrations.retain(|migration| migration.version <= 16);
    let additive = migrations.pop().expect("additive migration");
    assert_eq!(additive.version, 16);
    previous.migrations = migrations.into();
    previous
        .run(&old_pool)
        .await
        .expect("install original schema");
    let original_ledger: Vec<(i64, Vec<u8>)> =
        sqlx::query_as("SELECT version, checksum FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&old_pool)
            .await
            .expect("fingerprint original migrations");
    let legacy_intent = original_effect_intent(&intent());
    let json = crate::canonical::canonical_json(&legacy_intent).expect("legacy canonical row");
    let record_digest = Sha256Digest::for_bytes(&json);
    sqlx::query(
        "INSERT INTO provider_effect_intents
         (effect_key, payload_sha256, schema_version, payload_json, record_sha256, recorded_at_ms)
         VALUES (?, ?, ?, ?, ?, 1)",
    )
    .bind(legacy_intent.key.as_str())
    .bind(legacy_intent.payload_sha256.as_str())
    .bind(i64::from(legacy_intent.schema_version))
    .bind(String::from_utf8(json).expect("canonical UTF-8"))
    .bind(record_digest.as_str())
    .execute(&old_pool)
    .await
    .expect("legacy digest-only preparation");
    old_pool.close().await;

    let upgraded = HeptaEvidenceStore::open(&sqlite)
        .await
        .expect("upgrade old evidence");
    let prior_after_upgrade: Vec<(i64, Vec<u8>)> = sqlx::query_as(
        "SELECT version, checksum FROM _sqlx_migrations WHERE version < 16 ORDER BY version",
    )
    .fetch_all(&upgraded.pool)
    .await
    .expect("read the retained migration ledger");
    assert_eq!(prior_after_upgrade, original_ledger);
    assert!(
        upgraded
            .get_provider_effect(&legacy_intent.key)
            .await
            .expect("read old provider-effect row")
            .is_some()
    );
    assert!(matches!(
        upgraded
            .recover_execution_preparation_by_key_v1(&legacy_intent.key)
            .await,
        Err(EvidenceError::Corrupt(_))
    ));
}

#[tokio::test]
async fn source_free_cold_restore_reconstructs_full_original_intent() {
    let temp = TempDir::new().expect("temp");
    let sqlite = config(&temp);
    let source = intent();
    let store = HeptaEvidenceStore::open(&sqlite).await.expect("writer");
    let prepared = store
        .prepare_execution_intent_v1(&source, PAYLOAD)
        .await
        .expect("complete original atomic prepare");
    let key = prepared.readback.provider_effect_key.clone();
    store.close().await;

    let reader = HeptaEvidenceStore::open_existing_read_only(&sqlite)
        .await
        .expect("original read-only reopen");
    let recovered = reader
        .recover_execution_preparation_by_key_v1(&key)
        .await
        .expect("complete original")
        .expect("original row");
    assert_eq!(recovered.intent, source);
    assert_eq!(recovered.readback, prepared.readback);
    assert_eq!(
        recovered.readback.status,
        ExecutionPreparationReadbackStatusV1::RecordedOnly
    );
    assert_eq!(
        recovered
            .intent
            .binding_proposal()
            .expect("original unsigned binding")
            .request_sha256,
        prepared.readback.request_sha256
    );
    assert!(
        reader
            .prepare_execution_intent_v1(
                &ExecutionIntentV1 {
                    operation_id: "operation:read-only-cannot-write".into(),
                    ..source
                },
                PAYLOAD,
            )
            .await
            .is_err(),
        "read-only reopen must never admit writes"
    );
    reader.close().await;
}

#[tokio::test]
async fn concurrent_preparation_is_visible_as_either_both_rows_or_neither() {
    let temp = TempDir::new().expect("temp");
    let sqlite = config(&temp);
    let writer = HeptaEvidenceStore::open(&sqlite).await.expect("writer");
    let reader = HeptaEvidenceStore::open_existing_read_only(&sqlite)
        .await
        .expect("reader");
    let source = intent();
    let key = original_effect_intent(&source).key;
    let mut before_commit = reader.pool.begin().await.expect("read snapshot");
    assert!(
        crate::provider_effect_store::load_provider_effect_in_transaction(&mut before_commit, &key)
            .await
            .expect("pin snapshot before the writer commits")
            .is_none()
    );

    writer
        .prepare_execution_intent_v1(&source, PAYLOAD)
        .await
        .expect("commit both original rows");
    assert!(
        crate::execution_complete_v1::recover_execution_preparation_in_transaction(
            &mut before_commit,
            &key
        )
        .await
        .expect("older snapshot must not observe half of a later commit")
        .is_none()
    );
    before_commit.commit().await.expect("close snapshot");

    let restored = reader
        .recover_execution_preparation_by_key_v1(&key)
        .await
        .expect("new snapshot sees both rows")
        .expect("complete envelope");
    assert_eq!(restored.intent, source);
}

#[tokio::test]
async fn injected_second_table_failure_rolls_back_original_provider_effect_row() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open");
    sqlx::query(
        "CREATE TRIGGER block_complete_execution_insertion
         BEFORE INSERT ON execution_prepared_envelopes
         BEGIN SELECT RAISE(ABORT, 'injected full-envelope failure'); END",
    )
    .execute(&store.pool)
    .await
    .expect("install injected failure");
    let source = intent();
    let key = original_effect_intent(&source).key;
    let failed = store.prepare_execution_intent_v1(&source, PAYLOAD).await;
    assert!(
        failed.is_err(),
        "second-table failure must reject original commit"
    );
    assert!(
        store
            .get_provider_effect(&key)
            .await
            .expect("inspect original")
            .is_none(),
        "the first provider intent write must roll back atomically"
    );
    sqlx::query("DROP TRIGGER block_complete_execution_insertion")
        .execute(&store.pool)
        .await
        .expect("remove injected failure");
    let prepared = store
        .prepare_execution_intent_v1(&source, PAYLOAD)
        .await
        .expect("fresh original atomic commit");
    assert_eq!(
        prepared.readback.status,
        ExecutionPreparationReadbackStatusV1::RecordedOnly
    );
    assert!(
        store
            .recover_execution_preparation_by_key_v1(&key)
            .await
            .expect("read after retry")
            .is_some()
    );
}

#[tokio::test]
async fn legacy_digest_only_orphan_cannot_be_laundered_into_a_complete_intent() {
    let temp = TempDir::new().expect("temp");
    let sqlite = config(&temp);
    let source = intent();
    let original = original_effect_intent(&source);
    let store = HeptaEvidenceStore::open(&sqlite).await.expect("writer");
    store
        .append_provider_effect_intent(&original)
        .await
        .expect("reproduce historical digest-only row");
    assert!(matches!(
        store
            .recover_execution_preparation_by_key_v1(&original.key)
            .await,
        Err(EvidenceError::Corrupt(_))
    ));
    assert!(matches!(
        store.prepare_execution_intent_v1(&source, PAYLOAD).await,
        Err(EvidenceError::Corrupt(_))
    ));
    store.close().await;
    let reader = HeptaEvidenceStore::open_existing_read_only(&sqlite)
        .await
        .expect("original schema still valid");
    assert!(matches!(
        reader
            .recover_execution_preparation_by_key_v1(&original.key)
            .await,
        Err(EvidenceError::Corrupt(_))
    ));
}

#[tokio::test]
async fn original_complete_intent_schema_is_immutable_under_direct_sql_attack() {
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("open");
    let source = intent();
    let receipt = store
        .prepare_execution_intent_v1(&source, PAYLOAD)
        .await
        .expect("original");
    let key = receipt.readback.provider_effect_key;
    let changed = sqlx::query(
        "UPDATE execution_prepared_envelopes
         SET intent_json = '{}' WHERE effect_key = ?",
    )
    .bind(key.as_str())
    .execute(&store.pool)
    .await;
    assert!(changed.is_err(), "immutable rows cannot be rewritten");
    let deleted = sqlx::query("DELETE FROM execution_prepared_envelopes WHERE effect_key = ?")
        .bind(key.as_str())
        .execute(&store.pool)
        .await;
    assert!(deleted.is_err(), "original lineage cannot be removed");
    let recovered = store
        .recover_execution_preparation_by_key_v1(&key)
        .await
        .expect("valid original")
        .expect("original exists");
    assert_eq!(recovered.intent, source);
}

#[tokio::test]
async fn restore_rejects_row_tamper_even_if_attacker_reinstates_original_trigger() {
    let temp = TempDir::new().expect("temp");
    let sqlite = config(&temp);
    let store = HeptaEvidenceStore::open(&sqlite).await.expect("writer");
    let source = intent();
    let receipt = store
        .prepare_execution_intent_v1(&source, PAYLOAD)
        .await
        .expect("original");
    let key = receipt.readback.provider_effect_key;
    sqlx::query("DROP TRIGGER execution_prepared_envelopes_no_update")
        .execute(&store.pool)
        .await
        .expect("simulate filesystem/database compromise");
    sqlx::query(
        "UPDATE execution_prepared_envelopes
         SET intent_json = replace(intent_json, 'scope:test', 'scope:fake')
         WHERE effect_key = ?",
    )
    .bind(key.as_str())
    .execute(&store.pool)
    .await
    .expect("simulate malicious original content rewrite");
    sqlx::query(
        "CREATE TRIGGER IF NOT EXISTS execution_prepared_envelopes_no_update
         BEFORE UPDATE ON execution_prepared_envelopes
         BEGIN SELECT RAISE(ABORT, 'execution prepared envelopes are immutable'); END",
    )
    .execute(&store.pool)
    .await
    .expect("restore original no-update trigger if not already restored");
    // The original store may have already restored the trigger while opening
    // a pooled connection. Do not confuse that benign repair with failure,
    // and do not assume an existing trigger still enforces the right policy.
    let second_attack = sqlx::query(
        "UPDATE execution_prepared_envelopes
         SET recorded_at_ms = recorded_at_ms WHERE effect_key = ?",
    )
    .bind(key.as_str())
    .execute(&store.pool)
    .await;
    assert!(
        second_attack.is_err(),
        "restored original trigger must still deny a fresh write"
    );
    assert!(matches!(
        store.recover_execution_preparation_by_key_v1(&key).await,
        Err(EvidenceError::Corrupt(_))
    ));
    store.close().await;
    assert!(
        HeptaEvidenceStore::open_existing_read_only(&sqlite)
            .await
            .is_err(),
        "startup verifier cannot accept a tampered complete envelope"
    );
}

#[tokio::test]
async fn restart_preserves_quarantine_and_never_replays_physical_execution() {
    let temp = TempDir::new().expect("temp");
    let sqlite = config(&temp);
    let store = HeptaEvidenceStore::open(&sqlite).await.expect("writer");
    let source = intent();
    let receipt = store
        .prepare_execution_intent_v1(&source, PAYLOAD)
        .await
        .expect("prepared");
    let key = receipt.readback.provider_effect_key;
    store
        .mark_provider_effect_indeterminate(&key, "execution_unknown")
        .await
        .expect("persist original unknown");
    store.close().await;
    let reopened = HeptaEvidenceStore::open_existing_read_only(&sqlite)
        .await
        .expect("read only");
    let observed = reopened
        .recover_execution_preparation_by_key_v1(&key)
        .await
        .expect("original readback")
        .expect("persisted");
    assert_eq!(observed.intent, source);
    assert_eq!(
        observed.readback.status,
        ExecutionPreparationReadbackStatusV1::OriginalOwnerReconciliationRequired
    );
}

#[tokio::test]
async fn cold_startup_keyset_verification_crosses_multiple_bounded_pages() {
    let temp = TempDir::new().expect("temp");
    let sqlite = config(&temp);
    let store = HeptaEvidenceStore::open(&sqlite).await.expect("writer");
    let mut probes = Vec::new();
    for i in 0..260 {
        let source = ExecutionIntentV1 {
            operation_id: format!("operation:page-{i:04}"),
            ..intent()
        };
        let receipt = store
            .prepare_execution_intent_v1(&source, PAYLOAD)
            .await
            .expect("immutable original");
        if matches!(i, 0 | 255 | 256 | 259) {
            probes.push((source, receipt.readback.provider_effect_key));
        }
    }
    store.close().await;
    let reopened = HeptaEvidenceStore::open_existing_read_only(&sqlite)
        .await
        .expect("bounded keyset full-source verification");
    for (source, key) in probes {
        let recovered = reopened
            .recover_execution_preparation_by_key_v1(&key)
            .await
            .expect("read one exact original")
            .expect("persisted");
        assert_eq!(recovered.intent, source);
        assert_eq!(
            recovered.readback.status,
            ExecutionPreparationReadbackStatusV1::RecordedOnly
        );
    }
}

#[tokio::test]
async fn no_external_effect_or_signer_is_created_by_complete_recovery() {
    const {
        assert!(!crate::EXECUTION_PREPARE_P2A_EXECUTE_ALLOWED);
        assert!(!crate::EXECUTION_PREPARE_P2A_PRODUCTION_CALLER);
        assert!(!crate::EXECUTION_PREPARE_P2A_FINAL_USE_AUTHORITY);
    };
    let temp = TempDir::new().expect("temp");
    let store = HeptaEvidenceStore::open(&config(&temp))
        .await
        .expect("store");
    assert!(
        store
            .recover_execution_preparation_by_key_v1(
                &ProviderEffectKey::for_operation(
                    "hepta.execution.prepare-only.v1",
                    "agent:isolated|scope:test",
                    "operation:missing"
                )
                .expect("key")
            )
            .await
            .expect("empty")
            .is_none()
    );
}

#[tokio::test]
async fn current_time_floor_and_prior_ledger_survive_execution_envelope_upgrade() {
    use pretty_assertions::assert_eq;

    type MigrationRow = (i64, String, String, bool, Vec<u8>, i64);

    let temp = TempDir::new().expect("temp");
    let sqlite = config(&temp);
    let path = sqlite.home().join(crate::EVIDENCE_DATABASE_LINEAGE);
    let old_pool = sqlite
        .open_durable_evidence_pool(&path)
        .await
        .expect("existing current Evidence lineage");
    let mut previous = sqlx::migrate!("./migrations");
    let expected: Vec<(i64, String, bool, Vec<u8>)> = previous
        .migrations
        .iter()
        .map(|migration| {
            (
                migration.version,
                migration.description.to_string(),
                true,
                migration.checksum.to_vec(),
            )
        })
        .collect();
    let mut migrations = previous.migrations.into_owned();
    migrations.retain(|migration| migration.version != 16);
    assert_eq!(
        migrations
            .iter()
            .map(|migration| migration.version)
            .collect::<Vec<_>>(),
        vec![1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 18, 19]
    );
    previous.migrations = migrations.into();
    previous
        .run(&old_pool)
        .await
        .expect("current schema without new execution table");
    let old_ledger: Vec<MigrationRow> = sqlx::query_as(
        "SELECT version, description, installed_on, success, checksum, execution_time
         FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(&old_pool)
    .await
    .expect("complete prior ledger");
    let previous_floor: (i64, i64) = sqlx::query_as(
        "SELECT observed_at_ms, revision FROM authbus_time_floor WHERE singleton = 1",
    )
    .fetch_one(&old_pool)
    .await
    .expect("original current time floor");
    let floor_time = previous_floor
        .0
        .checked_add(1000)
        .expect("finite fixture time");
    let updated = sqlx::query(
        "UPDATE authbus_time_floor
         SET observed_at_ms = ?, revision = revision + 1 WHERE singleton = 1",
    )
    .bind(floor_time)
    .execute(&old_pool)
    .await
    .expect("advance original current floor");
    assert_eq!(updated.rows_affected(), 1);
    let floor: (i64, i64) = sqlx::query_as(
        "SELECT observed_at_ms, revision FROM authbus_time_floor WHERE singleton = 1",
    )
    .fetch_one(&old_pool)
    .await
    .expect("persisted floor");
    assert_eq!(floor, (floor_time, previous_floor.1 + 1));
    old_pool.close().await;

    assert!(matches!(
        HeptaEvidenceStore::open_existing_read_only(&sqlite).await,
        Err(EvidenceError::Corrupt(_))
    ));
    let upgraded = HeptaEvidenceStore::open(&sqlite)
        .await
        .expect("add original migration 16");
    let new_ledger: Vec<MigrationRow> = sqlx::query_as(
        "SELECT version, description, installed_on, success, checksum, execution_time
         FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(&upgraded.pool)
    .await
    .expect("complete upgraded ledger");
    assert_eq!(
        new_ledger
            .iter()
            .filter(|row| row.0 != 16)
            .cloned()
            .collect::<Vec<_>>(),
        old_ledger
    );
    assert_eq!(
        new_ledger
            .iter()
            .map(|row| (row.0, row.1.clone(), row.3, row.4.clone()))
            .collect::<Vec<_>>(),
        expected
    );
    assert_eq!(
        new_ledger.iter().map(|row| row.0).collect::<Vec<_>>(),
        vec![
            1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 18, 19
        ]
    );
    let floor_after: (i64, i64) = sqlx::query_as(
        "SELECT observed_at_ms, revision FROM authbus_time_floor WHERE singleton = 1",
    )
    .fetch_one(&upgraded.pool)
    .await
    .expect("same floor after migration");
    assert_eq!(floor_after, floor);
    let source = intent();
    let prepared = upgraded
        .prepare_execution_intent_v1(&source, PAYLOAD)
        .await
        .expect("atomic preparation after upgrade");
    upgraded.close().await;

    // This is schema/data recovery only. It does not accept or replace an old
    // signed checkpoint whose migration-set identity names the previous schema.
    let reader = HeptaEvidenceStore::open_existing_read_only(&sqlite)
        .await
        .expect("cold read-only upgraded lineage");
    let recovered = reader
        .recover_execution_preparation_by_key_v1(&prepared.readback.provider_effect_key)
        .await
        .expect("read original after cold reopen")
        .expect("complete original envelope");
    assert_eq!(recovered.intent, source);
    assert_eq!(recovered.readback, prepared.readback);
    assert_eq!(
        recovered.readback.status,
        ExecutionPreparationReadbackStatusV1::RecordedOnly
    );
    let cold_floor: (i64, i64) = sqlx::query_as(
        "SELECT observed_at_ms, revision FROM authbus_time_floor WHERE singleton = 1",
    )
    .fetch_one(&reader.pool)
    .await
    .expect("same floor after cold reopen");
    assert_eq!(cold_floor, floor);
    reader.close().await;
}
