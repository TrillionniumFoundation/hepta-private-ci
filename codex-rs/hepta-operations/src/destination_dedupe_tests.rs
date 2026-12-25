use super::*;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

fn stable_id(value: &str) -> StableId {
    StableId::new(value).expect("test identifier")
}

fn identity(payload: &[u8]) -> DestinationOperationIdentity {
    DestinationOperationIdentity {
        destination: stable_id("automation.taskflow"),
        scope_id: stable_id("scope:test"),
        operation_id: stable_id("operation:test:destination"),
        payload_digest: Digest32::of_bytes(payload),
    }
}

#[tokio::test]
async fn domain_write_and_dedupe_receipt_commit_atomically() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("destination.sqlite3");
    let store = DestinationDedupeStore::open_standalone(&path)
        .await
        .expect("open");
    sqlx::query(
        "CREATE TABLE domain_effects (operation_id TEXT PRIMARY KEY, payload BLOB NOT NULL)",
    )
    .execute(&store.pool)
    .await
    .expect("domain schema");
    let operation = identity(b"payload");
    let start = store.begin_apply(&operation).await.expect("begin");
    let DestinationApplyStart::Apply(mut apply) = start else {
        panic!("first application must not be deduped");
    };
    sqlx::query("INSERT INTO domain_effects (operation_id, payload) VALUES (?, ?)")
        .bind(operation.operation_id.as_str())
        .bind(b"payload".as_slice())
        .execute(&mut **apply.transaction().expect("transaction"))
        .await
        .expect("domain write");
    let receipt = apply
        .commit_applied(Digest32::of_bytes(b"domain-row-1"))
        .await
        .expect("commit");
    assert_eq!(receipt.identity, operation);

    let replay = store.begin_apply(&operation).await.expect("replay");
    assert!(matches!(replay, DestinationApplyStart::AlreadyApplied(_)));
    let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM domain_effects")
        .fetch_one(&store.pool)
        .await
        .expect("count");
    assert_eq!(count, 1);
}

#[tokio::test]
async fn rollback_removes_domain_write_and_dedupe_together() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("destination.sqlite3");
    let store = DestinationDedupeStore::open_standalone(&path)
        .await
        .expect("open");
    sqlx::query(
        "CREATE TABLE domain_effects (operation_id TEXT PRIMARY KEY, payload BLOB NOT NULL)",
    )
    .execute(&store.pool)
    .await
    .expect("domain schema");
    let operation = identity(b"payload");
    let start = store.begin_apply(&operation).await.expect("begin");
    let DestinationApplyStart::Apply(mut apply) = start else {
        panic!("first application must not be deduped");
    };
    sqlx::query("INSERT INTO domain_effects (operation_id, payload) VALUES (?, ?)")
        .bind(operation.operation_id.as_str())
        .bind(b"payload".as_slice())
        .execute(&mut **apply.transaction().expect("transaction"))
        .await
        .expect("domain write");
    apply.rollback().await.expect("rollback");
    let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM domain_effects")
        .fetch_one(&store.pool)
        .await
        .expect("count");
    assert_eq!(count, 0);
    assert!(matches!(
        store.begin_apply(&operation).await.expect("retry"),
        DestinationApplyStart::Apply(_)
    ));
}

#[tokio::test]
async fn semantic_identity_drift_conflicts() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("destination.sqlite3");
    let store = DestinationDedupeStore::open_standalone(&path)
        .await
        .expect("open");
    let first = identity(b"payload");
    let start = store.begin_apply(&first).await.expect("begin");
    let DestinationApplyStart::Apply(apply) = start else {
        panic!("first application must not be deduped");
    };
    apply
        .commit_applied(Digest32::of_bytes(b"effect"))
        .await
        .expect("commit");
    let changed = identity(b"changed");
    assert!(matches!(
        store.begin_apply(&changed).await,
        Err(DurableOperationError::Conflict(_))
    ));
}

#[tokio::test]
async fn reopen_rejects_missing_destination_schema_guard() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("destination.sqlite3");
    let store = DestinationDedupeStore::open_standalone(&path)
        .await
        .expect("open");
    store.close().await;
    let pool = crate::sqlite::open_durable_pool(&path)
        .await
        .expect("raw open");
    sqlx::query("DROP TRIGGER destination_operation_dedupe_immutable")
        .execute(&pool)
        .await
        .expect("drop guard");
    pool.close().await;
    assert!(matches!(
        DestinationDedupeStore::open_standalone(&path).await,
        Err(DurableOperationError::Corrupt(_))
    ));
}

#[tokio::test]
async fn reopen_recomputes_destination_receipt_semantics() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("destination.sqlite3");
    let operation = identity(b"receipt semantics");
    let store = DestinationDedupeStore::open_standalone(&path)
        .await
        .expect("open");
    let DestinationApplyStart::Apply(apply) = store.begin_apply(&operation).await.expect("begin")
    else {
        panic!("first application must not be deduped");
    };
    apply
        .commit_applied(Digest32::of_bytes(b"receipt outcome"))
        .await
        .expect("commit");
    store.close().await;

    let pool = crate::sqlite::open_durable_pool(&path)
        .await
        .expect("raw open");
    sqlx::query("DROP TRIGGER destination_operation_dedupe_immutable")
        .execute(&pool)
        .await
        .expect("drop guard");
    sqlx::query(
        "UPDATE destination_operation_dedupe SET semantic_digest = ?
         WHERE destination = ? AND scope_id = ? AND operation_id = ?",
    )
    .bind(
        Digest32::of_bytes(b"tampered receipt")
            .as_array()
            .as_slice(),
    )
    .bind(operation.destination.as_str())
    .bind(operation.scope_id.as_str())
    .bind(operation.operation_id.as_str())
    .execute(&pool)
    .await
    .expect("tamper receipt");
    sqlx::query(concat!(
        "CREATE TRIGGER destination_operation_dedupe_immutable BEFORE UPDATE\n",
        "    ON destination_operation_dedupe\n",
        "BEGIN\n",
        "    SELECT RAISE(ABORT, 'destination operation dedupe receipts are immutable');\n",
        "END",
    ))
    .execute(&pool)
    .await
    .expect("restore guard");
    pool.close().await;
    assert!(matches!(
        DestinationDedupeStore::open_standalone(&path).await,
        Err(DurableOperationError::Corrupt(_))
    ));
}

#[test]
fn destination_receipt_retention_has_no_process_lifetime_count_gate() {
    let source = include_str!("destination_dedupe.rs");
    assert!(!source.contains("COUNT(*) FROM destination_operation_dedupe"));
    assert!(!source.contains("MAX_DESTINATION_RECEIPTS"));
}

async fn independent_writer_probe(
    path: &std::path::Path,
) -> Result<(sqlx::SqlitePool, sqlx::pool::PoolConnection<sqlx::Sqlite>), Box<dyn std::error::Error>>
{
    let pool = crate::sqlite::open_durable_pool(path).await?;
    let mut probe = pool.acquire().await?;
    sqlx::query("PRAGMA busy_timeout = 0")
        .execute(&mut *probe)
        .await?;
    let journal_mode: String = sqlx::query_scalar("PRAGMA journal_mode")
        .fetch_one(&mut *probe)
        .await?;
    let synchronous: i64 = sqlx::query_scalar("PRAGMA synchronous")
        .fetch_one(&mut *probe)
        .await?;
    assert_eq!(journal_mode.to_ascii_lowercase(), "wal");
    assert_eq!(synchronous, 2);
    Ok((pool, probe))
}

async fn apply_domain_row(
    store: &DestinationDedupeStore,
    operation: &DestinationOperationIdentity,
    payload: &[u8],
) -> Result<DestinationApplyReceipt, Box<dyn std::error::Error>> {
    sqlx::query(
        "CREATE TABLE domain_effects (operation_id TEXT PRIMARY KEY, payload BLOB NOT NULL)",
    )
    .execute(&store.pool)
    .await?;
    let DestinationApplyStart::Apply(mut apply) = store.begin_apply(operation).await? else {
        return Err("first application must not be deduped".into());
    };
    sqlx::query("INSERT INTO domain_effects (operation_id, payload) VALUES (?, ?)")
        .bind(operation.operation_id.as_str())
        .bind(payload)
        .execute(&mut **apply.transaction()?)
        .await?;
    Ok(apply.commit_applied(Digest32::of_bytes(payload)).await?)
}

type RetainedDestinationRow = (String, String, String, Vec<u8>, Vec<u8>, Vec<u8>, i64);

async fn retained_destination_row(
    connection: &mut sqlx::SqliteConnection,
    operation: &DestinationOperationIdentity,
) -> Result<RetainedDestinationRow, sqlx::Error> {
    sqlx::query_as(
        "SELECT destination, scope_id, operation_id, semantic_digest, payload_digest,
                outcome_digest, applied_at_ms
         FROM destination_operation_dedupe
         WHERE destination = ? AND scope_id = ? AND operation_id = ?",
    )
    .bind(operation.destination.as_str())
    .bind(operation.scope_id.as_str())
    .bind(operation.operation_id.as_str())
    .fetch_one(connection)
    .await
}

#[tokio::test]
async fn destination_semantic_conflict_releases_writer_before_returning()
-> Result<(), Box<dyn std::error::Error>> {
    use sqlx::Connection;

    let directory = tempfile::tempdir()?;
    let path = directory.path().join("destination.sqlite3");
    let store = DestinationDedupeStore::open_standalone(&path).await?;
    let original = identity(b"original payload");
    let receipt = apply_domain_row(&store, &original, b"original payload").await?;
    let (probe_pool, mut probe) = independent_writer_probe(&path).await?;
    let row_before = retained_destination_row(&mut probe, &original).await?;

    let changed = identity(b"changed payload");
    assert!(matches!(
        store.begin_apply(&changed).await,
        Err(DurableOperationError::Conflict(operation_id))
            if operation_id == original.operation_id
    ));
    let mut transaction = probe.begin_with("BEGIN IMMEDIATE").await?;
    let row_after = retained_destination_row(&mut transaction, &original).await?;
    assert_eq!(row_after, row_before);
    let payload: Vec<u8> =
        sqlx::query_scalar("SELECT payload FROM domain_effects WHERE operation_id = ?")
            .bind(original.operation_id.as_str())
            .fetch_one(&mut *transaction)
            .await?;
    assert_eq!(payload, b"original payload");
    let domain_count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM domain_effects")
        .fetch_one(&mut *transaction)
        .await?;
    let receipt_count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM destination_operation_dedupe")
            .fetch_one(&mut *transaction)
            .await?;
    assert_eq!((domain_count, receipt_count), (1, 1));
    transaction.rollback().await?;
    assert_eq!(store.observe(&original).await?, Some(receipt.clone()));
    let DestinationApplyStart::AlreadyApplied(replayed) = store.begin_apply(&original).await?
    else {
        return Err("the original committed identity must remain a historical replay".into());
    };
    assert_eq!(replayed, receipt);
    probe.close().await?;
    probe_pool.close().await;
    store.close().await;
    Ok(())
}

#[tokio::test]
async fn destination_invalid_receipt_releases_writer_before_returning()
-> Result<(), Box<dyn std::error::Error>> {
    use sqlx::Connection;

    let directory = tempfile::tempdir()?;
    let reference_path = directory.path().join("committed-reference.sqlite3");
    let reference_store = DestinationDedupeStore::open_standalone(&reference_path).await?;
    let original = identity(b"retained domain payload");
    let committed =
        apply_domain_row(&reference_store, &original, b"retained domain payload").await?;
    let invalid_semantic = Digest32::of_bytes(b"width-valid invalid semantic binding");
    assert_ne!(invalid_semantic, committed.semantic_digest);
    reference_store.close().await;

    // Load a controlled retained-state fixture into a second, fresh database.
    // Keep every schema constraint and immutable-row trigger. The reference
    // receipt came from a real owner commit; only its semantic digest differs
    // in this width-valid INSERT, as in the existing recovery fixture.
    let path = directory.path().join("destination.sqlite3");
    let store = DestinationDedupeStore::open_standalone(&path).await?;
    sqlx::query(
        "CREATE TABLE domain_effects (operation_id TEXT PRIMARY KEY, payload BLOB NOT NULL)",
    )
    .execute(&store.pool)
    .await?;
    let mut seed = store.pool.begin_with("BEGIN IMMEDIATE").await?;
    sqlx::query("INSERT INTO domain_effects (operation_id, payload) VALUES (?, ?)")
        .bind(original.operation_id.as_str())
        .bind(b"retained domain payload".as_slice())
        .execute(&mut *seed)
        .await?;
    let changed_rows = sqlx::query(
        "INSERT INTO destination_operation_dedupe
         (destination, scope_id, operation_id, semantic_digest, payload_digest,
          outcome_digest, applied_at_ms) VALUES (?, ?, ?, ?, ?, ?, ?)",
    )
    .bind(committed.identity.destination.as_str())
    .bind(committed.identity.scope_id.as_str())
    .bind(committed.identity.operation_id.as_str())
    .bind(invalid_semantic.as_array().as_slice())
    .bind(committed.identity.payload_digest.as_array().as_slice())
    .bind(committed.outcome_digest.as_array().as_slice())
    .bind(i64::try_from(committed.applied_at_unix_ms)?)
    .execute(&mut *seed)
    .await?
    .rows_affected();
    assert_eq!(changed_rows, 1);
    seed.commit().await?;
    let (probe_pool, mut probe) = independent_writer_probe(&path).await?;
    let row_before = retained_destination_row(&mut probe, &original).await?;

    assert!(matches!(
        store.begin_apply(&original).await,
        Err(DurableOperationError::Corrupt(_))
    ));
    let mut transaction = probe.begin_with("BEGIN IMMEDIATE").await?;
    let row_after = retained_destination_row(&mut transaction, &original).await?;
    assert_eq!(row_after, row_before);
    let payload: Vec<u8> =
        sqlx::query_scalar("SELECT payload FROM domain_effects WHERE operation_id = ?")
            .bind(original.operation_id.as_str())
            .fetch_one(&mut *transaction)
            .await?;
    assert_eq!(payload, b"retained domain payload");
    let domain_count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM domain_effects")
        .fetch_one(&mut *transaction)
        .await?;
    let receipt_count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM destination_operation_dedupe")
            .fetch_one(&mut *transaction)
            .await?;
    assert_eq!((domain_count, receipt_count), (1, 1));
    transaction.rollback().await?;
    assert!(matches!(
        store.observe(&original).await,
        Err(DurableOperationError::Corrupt(_))
    ));
    probe.close().await?;
    probe_pool.close().await;
    store.close().await;
    Ok(())
}

async fn assert_rejected_commit_releases_and_preserves_replay(
    store: &DestinationDedupeStore,
    probe: &mut sqlx::SqliteConnection,
    operation: &DestinationOperationIdentity,
    payload: &[u8],
) -> Result<(), Box<dyn std::error::Error>> {
    use sqlx::Connection;

    // This independent FULL/WAL probe was acquired before rejection. Its zero
    // busy timeout makes a still-held owner write lock an immediate error.
    let mut transaction = probe.begin_with("BEGIN IMMEDIATE").await?;
    let domain_count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM domain_effects")
        .fetch_one(&mut *transaction)
        .await?;
    let receipt_count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM destination_operation_dedupe")
            .fetch_one(&mut *transaction)
            .await?;
    assert_eq!((domain_count, receipt_count), (0, 0));
    transaction.rollback().await?;
    assert_eq!(store.observe(operation).await?, None);

    let DestinationApplyStart::Apply(mut apply) = store.begin_apply(operation).await? else {
        return Err("the rejected transaction must not leave a historical receipt".into());
    };
    sqlx::query("INSERT INTO domain_effects (operation_id, payload) VALUES (?, ?)")
        .bind(operation.operation_id.as_str())
        .bind(payload)
        .execute(&mut **apply.transaction()?)
        .await?;
    let receipt = apply.commit_applied(Digest32::of_bytes(payload)).await?;
    assert_eq!(&receipt.identity, operation);
    assert_eq!(store.observe(operation).await?, Some(receipt.clone()));
    let DestinationApplyStart::AlreadyApplied(replayed) = store.begin_apply(operation).await?
    else {
        return Err("the subsequent valid commit must replay its original receipt".into());
    };
    assert_eq!(replayed, receipt);
    let stored_payload: Vec<u8> =
        sqlx::query_scalar("SELECT payload FROM domain_effects WHERE operation_id = ?")
            .bind(operation.operation_id.as_str())
            .fetch_one(&store.pool)
            .await?;
    assert_eq!(stored_payload, payload);
    let domain_count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM domain_effects")
        .fetch_one(&store.pool)
        .await?;
    let receipt_count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM destination_operation_dedupe")
            .fetch_one(&store.pool)
            .await?;
    assert_eq!((domain_count, receipt_count), (1, 1));
    Ok(())
}

#[tokio::test]
async fn destination_zero_outcome_rolls_back_domain_and_releases_writer_before_returning()
-> Result<(), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("destination.sqlite3");
    let store = DestinationDedupeStore::open_standalone(&path).await?;
    sqlx::query(
        "CREATE TABLE domain_effects (operation_id TEXT PRIMARY KEY, payload BLOB NOT NULL)",
    )
    .execute(&store.pool)
    .await?;
    let payload = b"pending domain payload";
    let operation = identity(payload);
    let (probe_pool, mut probe) = independent_writer_probe(&path).await?;
    let DestinationApplyStart::Apply(mut apply) = store.begin_apply(&operation).await? else {
        return Err("first application must own a new transaction".into());
    };
    sqlx::query("INSERT INTO domain_effects (operation_id, payload) VALUES (?, ?)")
        .bind(operation.operation_id.as_str())
        .bind(payload.as_slice())
        .execute(&mut **apply.transaction()?)
        .await?;
    let invalid_outcome = Digest32::from_array([0; 32]);
    assert!(invalid_outcome.is_zero());
    assert!(matches!(
        apply.commit_applied(invalid_outcome).await,
        Err(DurableOperationError::Invalid("destination outcome digest"))
    ));
    assert_rejected_commit_releases_and_preserves_replay(&store, &mut probe, &operation, payload)
        .await?;
    probe.close().await?;
    probe_pool.close().await;
    store.close().await;
    Ok(())
}

#[tokio::test]
async fn destination_receipt_insert_error_rolls_back_domain_and_releases_writer_before_returning()
-> Result<(), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    let payload = b"pending domain payload";
    let operation = identity(payload);
    let reference_path = directory.path().join("committed-reference.sqlite3");
    let reference_store = DestinationDedupeStore::open_standalone(&reference_path).await?;
    let committed = apply_domain_row(&reference_store, &operation, payload).await?;
    reference_store.close().await;

    let path = directory.path().join("destination.sqlite3");
    let store = DestinationDedupeStore::open_standalone(&path).await?;
    sqlx::query(
        "CREATE TABLE domain_effects (operation_id TEXT PRIMARY KEY, payload BLOB NOT NULL)",
    )
    .execute(&store.pool)
    .await?;
    let (probe_pool, mut probe) = independent_writer_probe(&path).await?;
    let DestinationApplyStart::Apply(mut apply) = store.begin_apply(&operation).await? else {
        return Err("first application must own a new transaction".into());
    };
    sqlx::query("INSERT INTO domain_effects (operation_id, payload) VALUES (?, ?)")
        .bind(operation.operation_id.as_str())
        .bind(payload.as_slice())
        .execute(&mut **apply.transaction()?)
        .await?;
    // Seed an exact receipt from a real reference commit in this still-open
    // owner transaction. The next receipt INSERT hits the existing unique key;
    // the schema and immutable-row triggers remain unchanged.
    sqlx::query(
        "INSERT INTO destination_operation_dedupe
         (destination, scope_id, operation_id, semantic_digest, payload_digest,
          outcome_digest, applied_at_ms) VALUES (?, ?, ?, ?, ?, ?, ?)",
    )
    .bind(committed.identity.destination.as_str())
    .bind(committed.identity.scope_id.as_str())
    .bind(committed.identity.operation_id.as_str())
    .bind(committed.semantic_digest.as_array().as_slice())
    .bind(committed.identity.payload_digest.as_array().as_slice())
    .bind(committed.outcome_digest.as_array().as_slice())
    .bind(i64::try_from(committed.applied_at_unix_ms)?)
    .execute(&mut **apply.transaction()?)
    .await?;
    assert!(matches!(
        apply.commit_applied(Digest32::of_bytes(payload)).await,
        Err(DurableOperationError::Unavailable(message))
            if message.contains("UNIQUE constraint failed")
    ));
    assert_rejected_commit_releases_and_preserves_replay(&store, &mut probe, &operation, payload)
        .await?;
    probe.close().await?;
    probe_pool.close().await;
    store.close().await;
    Ok(())
}
