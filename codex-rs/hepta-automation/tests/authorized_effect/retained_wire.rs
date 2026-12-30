use super::*;
use pretty_assertions::assert_eq;

type TestResult = Result<(), Box<dyn std::error::Error>>;

async fn fixture_pool(
    path: &std::path::Path,
) -> Result<sqlx::SqlitePool, Box<dyn std::error::Error>> {
    let parent = path
        .parent()
        .ok_or_else(|| std::io::Error::other("fixture SQLite parent"))?;
    let home = codex_utils_absolute_path::AbsolutePathBuf::try_from(parent.to_path_buf())?;
    Ok(codex_state::SqliteConfig::from_sqlite_home(home)
        .open_durable_evidence_pool(path)
        .await?)
}

#[tokio::test]
async fn retained_wire_reopens_as_exact_read_only_evidence_without_redispatch() -> TestResult {
    let fixture = Fixture::new();
    let (store, owner, effect, expected) = prepared_effect_store(&fixture).await;
    let (authority, signed, _authority_dir) = final_use(expected.clone(), "retained-wire");
    let mut driver = RecordingDriver::receipt(AuthorizedEffectOutcome::Indeterminate, b"unknown");
    store
        .execute_authorized_taskflow_effect_retaining_wire(
            &authority,
            &mut driver,
            AuthorizedEffectExecutionRequest {
                intent: &effect,
                wire_payload: EFFECT_PAYLOAD,
                fence: &owner,
                command_id: "retained-wire-dispatch",
                now_ms: 30,
            },
            &signed,
            &expected,
        )
        .await?;
    assert_eq!(driver.calls, 1);
    let pending = store
        .authorized_taskflow_effect_attempt(&effect.run_id, &effect.step_id, effect.attempt)
        .await?
        .ok_or_else(|| std::io::Error::other("durable attempt"))?;
    assert_eq!(
        store
            .authorized_taskflow_effect_wire_payload(&pending)
            .await?,
        Some(EFFECT_PAYLOAD.to_vec())
    );
    store.close().await;
    let reopened = AutomationStore::open(&fixture.layout).await?;
    assert_eq!(
        reopened
            .authorized_taskflow_effect_attempt(&effect.run_id, &effect.step_id, effect.attempt)
            .await?,
        Some(pending.clone())
    );
    assert_eq!(
        reopened
            .authorized_taskflow_effect_wire_payload(&pending)
            .await?,
        Some(EFFECT_PAYLOAD.to_vec())
    );
    let mut conflicting = pending.clone();
    conflicting.binding_digest = Sha256Digest::for_bytes(b"another-binding");
    assert!(matches!(
        reopened
            .authorized_taskflow_effect_wire_payload(&conflicting)
            .await,
        Err(AuthorizedEffectError::BindingMismatch)
    ));
    let mut retry = RecordingDriver::receipt(AuthorizedEffectOutcome::Succeeded, b"must-not-run");
    assert!(
        reopened
            .execute_authorized_taskflow_effect_retaining_wire(
                &authority,
                &mut retry,
                AuthorizedEffectExecutionRequest {
                    intent: &effect,
                    wire_payload: EFFECT_PAYLOAD,
                    fence: &owner,
                    command_id: "retained-wire-dispatch",
                    now_ms: 31,
                },
                &signed,
                &expected,
            )
            .await
            .is_err()
    );
    assert_eq!(retry.calls, 0);
    assert_eq!(authority.capacity()?.used_nonces, 1);
    assert_eq!(
        reopened
            .authorized_taskflow_effect_wire_payload(&pending)
            .await?,
        Some(EFFECT_PAYLOAD.to_vec())
    );
    Ok(())
}

#[tokio::test]
async fn digest_only_attempt_is_not_backfilled_by_the_retaining_entry_point() -> TestResult {
    let fixture = Fixture::new();
    let (store, owner, effect, expected) = prepared_effect_store(&fixture).await;
    let (authority, signed, _authority_dir) = final_use(expected.clone(), "digest-only");
    let mut driver = RecordingDriver::receipt(AuthorizedEffectOutcome::Indeterminate, b"unknown");
    store
        .execute_authorized_taskflow_effect(
            &authority,
            &mut driver,
            AuthorizedEffectExecutionRequest {
                intent: &effect,
                wire_payload: EFFECT_PAYLOAD,
                fence: &owner,
                command_id: "digest-only-dispatch",
                now_ms: 30,
            },
            &signed,
            &expected,
        )
        .await?;
    let pending = store
        .authorized_taskflow_effect_attempt(&effect.run_id, &effect.step_id, effect.attempt)
        .await?
        .ok_or_else(|| std::io::Error::other("durable attempt"))?;
    store.close().await;
    let reopened = AutomationStore::open(&fixture.layout).await?;
    assert_eq!(
        reopened
            .authorized_taskflow_effect_wire_payload(&pending)
            .await?,
        None
    );
    assert!(
        reopened
            .execute_authorized_taskflow_effect_retaining_wire(
                &authority,
                &mut driver,
                AuthorizedEffectExecutionRequest {
                    intent: &effect,
                    wire_payload: EFFECT_PAYLOAD,
                    fence: &owner,
                    command_id: "digest-only-dispatch",
                    now_ms: 31,
                },
                &signed,
                &expected,
            )
            .await
            .is_err()
    );
    assert_eq!(driver.calls, 1);
    assert_eq!(authority.capacity()?.used_nonces, 1);
    assert_eq!(
        reopened
            .authorized_taskflow_effect_wire_payload(&pending)
            .await?,
        None
    );
    Ok(())
}

#[tokio::test]
async fn retaining_wire_rejects_oversize_before_consuming_final_use() -> TestResult {
    let fixture = Fixture::new();
    let payload = vec![1_u8; 1024 * 1024 + 1];
    let effect = AuthorizedEffectIntent {
        payload_digest: Sha256Digest::for_bytes(&payload),
        ..intent()
    };
    let (store, owner, effect, expected) = prepared_effect_store_for(&fixture, effect).await;
    let (authority, signed, _authority_dir) = final_use(expected.clone(), "oversized-wire");
    let mut driver = RecordingDriver::receipt(AuthorizedEffectOutcome::Succeeded, b"must-not-run");
    assert!(matches!(
        store
            .execute_authorized_taskflow_effect_retaining_wire(
                &authority,
                &mut driver,
                AuthorizedEffectExecutionRequest {
                    intent: &effect,
                    wire_payload: &payload,
                    fence: &owner,
                    command_id: "oversized-wire-dispatch",
                    now_ms: 30,
                },
                &signed,
                &expected,
            )
            .await,
        Err(AuthorizedEffectError::TaskFlow(TaskFlowError::Invalid(_)))
    ));
    assert_eq!(driver.calls, 0);
    assert_eq!(authority.capacity()?.used_nonces, 0);
    assert_eq!(
        store
            .authorized_taskflow_effect_attempt(&effect.run_id, &effect.step_id, effect.attempt)
            .await?,
        None
    );
    Ok(())
}

#[tokio::test]
async fn payload_storage_failure_rolls_back_the_attempt_before_provider_contact() -> TestResult {
    let fixture = Fixture::new();
    let (store, owner, effect, expected) = prepared_effect_store(&fixture).await;
    let pool = fixture_pool(store.path()).await?;
    sqlx::query(
        "CREATE TRIGGER fixture_payload_write_failure
         BEFORE INSERT ON taskflow_effect_dispatch_payloads
         BEGIN SELECT RAISE(ABORT, 'controlled payload write failure'); END",
    )
    .execute(&pool)
    .await?;
    let (authority, signed, _authority_dir) = final_use(expected.clone(), "payload-write-failure");
    let mut driver = RecordingDriver::receipt(AuthorizedEffectOutcome::Succeeded, b"must-not-run");
    assert!(matches!(
        store
            .execute_authorized_taskflow_effect_retaining_wire(
                &authority,
                &mut driver,
                AuthorizedEffectExecutionRequest {
                    intent: &effect,
                    wire_payload: EFFECT_PAYLOAD,
                    fence: &owner,
                    command_id: "payload-write-failure-dispatch",
                    now_ms: 30,
                },
                &signed,
                &expected,
            )
            .await,
        Err(AuthorizedEffectError::TaskFlow(TaskFlowError::Unavailable))
    ));
    assert_eq!(driver.calls, 0);
    assert_eq!(authority.capacity()?.used_nonces, 1);
    assert_eq!(
        store
            .authorized_taskflow_effect_attempt(&effect.run_id, &effect.step_id, effect.attempt)
            .await?,
        None
    );
    let rows: i64 = sqlx::query_scalar("SELECT count(*) FROM taskflow_effect_dispatch_payloads")
        .fetch_one(&pool)
        .await?;
    assert_eq!(rows, 0);
    pool.close().await;
    Ok(())
}

#[tokio::test]
async fn version_22_owner_upgrades_without_rewriting_prior_migrations() -> TestResult {
    static MIGRATOR: sqlx::migrate::Migrator = sqlx::migrate!("./migrations");
    let fixture = Fixture::new();
    let root = fixture.layout.automation_root();
    std::fs::create_dir_all(root)?;
    std::fs::set_permissions(root, std::fs::Permissions::from_mode(/*mode*/ 0o700))?;
    let path = root.join("automation_1.sqlite3");
    let pool = fixture_pool(&path).await?;
    MIGRATOR.run_to(/*target*/ 22, &pool).await?;
    sqlx::query(
        "INSERT INTO automation_meta (singleton, schema_version, owner_agent_id)
         VALUES (1, 22, ?)",
    )
    .bind(AGENT_ID)
    .execute(&pool)
    .await?;
    let prior: Vec<(i64, Vec<u8>)> =
        sqlx::query_as("SELECT version, checksum FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&pool)
            .await?;
    assert_eq!(prior.len(), 22);
    let before: i64 = sqlx::query_scalar(
        "SELECT count(*) FROM sqlite_master
         WHERE type = 'table' AND name = 'taskflow_effect_dispatch_payloads'",
    )
    .fetch_one(&pool)
    .await?;
    assert_eq!(before, 0);
    pool.close().await;
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(/*mode*/ 0o600))?;
    let store = AutomationStore::open(&fixture.layout).await?;
    store.close().await;
    let pool = fixture_pool(&path).await?;
    let after: Vec<(i64, Vec<u8>)> = sqlx::query_as(
        "SELECT version, checksum FROM _sqlx_migrations WHERE version <= 22 ORDER BY version",
    )
    .fetch_all(&pool)
    .await?;
    assert_eq!(after, prior);
    let version: i64 =
        sqlx::query_scalar("SELECT schema_version FROM automation_meta WHERE singleton = 1")
            .fetch_one(&pool)
            .await?;
    assert_eq!(
        version,
        i64::from(codex_hepta_automation::AUTOMATION_SCHEMA_VERSION)
    );
    let rows: i64 = sqlx::query_scalar("SELECT count(*) FROM taskflow_effect_dispatch_payloads")
        .fetch_one(&pool)
        .await?;
    assert_eq!(rows, 0);
    pool.close().await;
    let reopened = AutomationStore::open(&fixture.layout).await?;
    reopened.close().await;
    Ok(())
}

#[tokio::test]
async fn migration_does_not_relabel_an_unknown_owner_schema() -> TestResult {
    static MIGRATOR: sqlx::migrate::Migrator = sqlx::migrate!("./migrations");
    let fixture = Fixture::new();
    let root = fixture.layout.automation_root();
    std::fs::create_dir_all(root)?;
    std::fs::set_permissions(root, std::fs::Permissions::from_mode(/*mode*/ 0o700))?;
    let path = root.join("automation_1.sqlite3");
    let pool = fixture_pool(&path).await?;
    MIGRATOR.run_to(/*target*/ 22, &pool).await?;
    let unknown = i64::from(codex_hepta_automation::AUTOMATION_SCHEMA_VERSION) + 1;
    sqlx::query(
        "INSERT INTO automation_meta (singleton, schema_version, owner_agent_id)
         VALUES (1, ?, ?)",
    )
    .bind(unknown)
    .bind(AGENT_ID)
    .execute(&pool)
    .await?;
    let prior_migrations: Vec<(i64, Vec<u8>, bool)> =
        sqlx::query_as("SELECT version, checksum, success FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&pool)
            .await?;
    pool.close().await;
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(/*mode*/ 0o600))?;
    assert!(matches!(
        AutomationStore::open(&fixture.layout).await,
        Err(codex_hepta_automation::AutomationError::Corrupt)
    ));
    let pool = fixture_pool(&path).await?;
    let observed: i64 =
        sqlx::query_scalar("SELECT schema_version FROM automation_meta WHERE singleton = 1")
            .fetch_one(&pool)
            .await?;
    assert_eq!(observed, unknown);
    let observed_migrations: Vec<(i64, Vec<u8>, bool)> =
        sqlx::query_as("SELECT version, checksum, success FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&pool)
            .await?;
    assert_eq!(observed_migrations, prior_migrations);
    let payload_tables: i64 = sqlx::query_scalar(
        "SELECT count(*) FROM sqlite_master
         WHERE type = 'table' AND name = 'taskflow_effect_dispatch_payloads'",
    )
    .fetch_one(&pool)
    .await?;
    assert_eq!(payload_tables, 0);
    pool.close().await;
    Ok(())
}
