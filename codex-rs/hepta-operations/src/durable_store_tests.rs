use super::*;
use pretty_assertions::assert_eq;

#[cfg(unix)]
use std::collections::BTreeSet;
use std::time::Duration;

#[cfg(unix)]
use codex_hepta_contracts::FinalUseGrant;
#[cfg(unix)]
use codex_hepta_contracts::FinalUseRevocations;
#[cfg(unix)]
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

#[path = "durable_clock_tests.rs"]
mod clock_tests;
#[cfg(unix)]
#[path = "durable_dispatch_error_tests.rs"]
mod dispatch_error_tests;

#[path = "terminal_transition_store_tests.rs"]
mod terminal_transition_tests;

fn stable_id(value: &str) -> StableId {
    StableId::new(value).expect("test identifier")
}

fn generation(value: u64) -> Generation {
    Generation::new(value).expect("test generation")
}

fn intent(payload: &[u8]) -> OperationIntentV1 {
    OperationIntentV1 {
        scope_id: stable_id("scope:test"),
        operation_id: stable_id("operation:test:durable"),
        expected_predecessor: None,
        destination: stable_id("automation.taskflow"),
        payload_digest: Digest32::of_bytes(payload),
        owner_generation: generation(/*value*/ 1),
    }
}

#[tokio::test]
async fn prepare_is_atomic_and_survives_reopen() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let operation = intent(b"payload");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    let prepared = store.prepare_intent(&operation).await.expect("prepare");
    assert_eq!(prepared.disposition, PrepareDisposition::Inserted);
    let counts: (i64, i64) = sqlx::query_as(
        "SELECT (SELECT COUNT(*) FROM operation_ledger),
                (SELECT COUNT(*) FROM cross_owner_outbox)",
    )
    .fetch_one(&store.pool)
    .await
    .expect("counts");
    assert_eq!(counts, (1, 1));
    store.close().await;

    let reopened = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("reopen");
    let record = reopened
        .operation(&operation.scope_id, &operation.operation_id)
        .await
        .expect("lookup")
        .expect("operation");
    assert_eq!(record.state, DurableOperationState::Prepared);
    let outbox = reopened
        .outbox_status(
            &operation.destination,
            &operation.scope_id,
            &operation.operation_id,
        )
        .await
        .expect("outbox")
        .expect("outbox row");
    assert_eq!(outbox.state, DurableOutboxState::Queued);
}

#[tokio::test]
async fn exact_multiwriter_prepare_is_idempotent_and_payload_drift_conflicts() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let first = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open one");
    let second = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open two");
    let operation = intent(b"payload");
    let a = operation.clone();
    let b = operation.clone();
    let (left, right) = tokio::join!(first.prepare_intent(&a), second.prepare_intent(&b));
    let left = left.expect("left");
    let right = right.expect("right");
    assert!(matches!(
        (left.disposition, right.disposition),
        (
            PrepareDisposition::Inserted,
            PrepareDisposition::AlreadyPresent
        ) | (
            PrepareDisposition::AlreadyPresent,
            PrepareDisposition::Inserted
        ) | (
            PrepareDisposition::AlreadyPresent,
            PrepareDisposition::AlreadyPresent
        )
    ));
    let changed = intent(b"changed");
    assert!(matches!(
        first.prepare_intent(&changed).await,
        Err(DurableOperationError::Conflict(_))
    ));
}

#[tokio::test]
async fn expired_safe_lease_can_be_taken_over_by_higher_generation() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let first = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open one");
    let second = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open two");
    let operation = intent(b"payload");
    first.prepare_intent(&operation).await.expect("prepare");
    let stale = first
        .claim_next(
            &operation.destination,
            &stable_id("worker:one"),
            generation(/*value*/ 1),
            Duration::from_millis(1),
        )
        .await
        .expect("claim")
        .expect("claim row");
    tokio::time::sleep(Duration::from_millis(5)).await;
    let current = second
        .claim_next(
            &operation.destination,
            &stable_id("worker:two"),
            generation(/*value*/ 2),
            Duration::from_secs(1),
        )
        .await
        .expect("takeover")
        .expect("current claim");
    assert!(current.fence > stale.fence);
    assert_eq!(current.owner_generation, generation(/*value*/ 2));
    assert!(matches!(
        first.renew_claim(&stale, Duration::from_secs(1)).await,
        Err(DurableOperationError::StaleLease)
    ));
}

#[cfg(unix)]
fn authority_fixture(
    operation: &OperationIntentV1,
    nonce: u8,
) -> (
    codex_hepta_contracts::FinalUseAuthority,
    SignedFinalUseGrant,
    tempfile::TempDir,
) {
    use ed25519_dalek::Signer;
    use ed25519_dalek::SigningKey;
    use std::os::unix::fs::PermissionsExt;
    use std::time::SystemTime;
    use std::time::UNIX_EPOCH;

    let signing = SigningKey::from_bytes(&[47; 32]);
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .expect("clock")
        .as_millis() as u64;
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "security-owner".to_owned(),
        authority_epoch: 9,
        grant_id: format!("grant-{nonce}"),
        nonce: [nonce; 32],
        binding: operation.final_use_binding(),
        not_before_unix_ms: now.saturating_sub(1_000),
        expires_at_unix_ms: now + 30_000,
    };
    let signature = signing
        .sign(&grant.signing_bytes().expect("signing bytes"))
        .to_bytes()
        .to_vec();
    let directory = tempfile::tempdir().expect("authority tempdir");
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))
        .expect("permissions");
    let authority = codex_hepta_contracts::FinalUseAuthority::open_state_dir(
        directory.path(),
        "security-owner".to_owned(),
        signing.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 9,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )
    .expect("authority");
    (
        authority,
        SignedFinalUseGrant { grant, signature },
        directory,
    )
}

#[cfg(unix)]
#[tokio::test]
async fn crash_after_dispatch_admission_recovers_as_indeterminate_not_retryable() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let operation = intent(b"payload");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    store.prepare_intent(&operation).await.expect("prepare");
    let claim = store
        .claim_next(
            &operation.destination,
            &stable_id("worker:one"),
            generation(/*value*/ 1),
            Duration::from_secs(30),
        )
        .await
        .expect("claim")
        .expect("row");
    let (authority, signed, _authority_dir) = authority_fixture(&claim.intent, /*nonce*/ 5);
    let authorized = store
        .authorize_dispatch(&authority, &signed, &claim)
        .await
        .expect("authorize dispatch");
    drop(authorized);
    // Expire only after the durable dispatch admission. Do not race a 1ms
    // lease against authority initialization, signing and filesystem sync.
    sqlx::query(
        "UPDATE cross_owner_outbox SET lease_until_ms = ?
         WHERE destination = ? AND scope_id = ? AND operation_id = ?",
    )
    .bind(now_millis().expect("expiry clock"))
    .bind(operation.destination.as_str())
    .bind(operation.scope_id.as_str())
    .bind(operation.operation_id.as_str())
    .execute(&store.pool)
    .await
    .expect("expire admitted dispatch fixture");
    store.close().await;

    let reopened = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("reopen");
    let record = reopened
        .operation(&operation.scope_id, &operation.operation_id)
        .await
        .expect("lookup")
        .expect("operation");
    assert_eq!(record.state, DurableOperationState::Indeterminate);
    assert!(
        reopened
            .claim_next(
                &operation.destination,
                &stable_id("worker:two"),
                generation(/*value*/ 2),
                Duration::from_secs(1),
            )
            .await
            .expect("claim query")
            .is_none()
    );
}

#[cfg(unix)]
#[tokio::test]
async fn acknowledgement_loss_stays_indeterminate_until_terminal_observer() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let operation = intent(b"payload");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    store.prepare_intent(&operation).await.expect("prepare");
    let (authority, signed, _authority_dir) = authority_fixture(&operation, /*nonce*/ 6);
    let claim = store
        .claim_next(
            &operation.destination,
            &stable_id("worker:one"),
            generation(/*value*/ 1),
            Duration::from_secs(30),
        )
        .await
        .expect("claim")
        .expect("row");
    let authorized = store
        .authorize_dispatch(&authority, &signed, &claim)
        .await
        .expect("authorize dispatch");
    let value = store
        .execute_authorized(authorized, |_| DispatchEffect::Dispatched {
            value: 7,
            dispatch_digest: Digest32::of_bytes(b"sent"),
            acknowledgement_digest: None,
        })
        .await
        .expect("effect");
    assert_eq!(value, 7);
    let unknown = store
        .operation(&operation.scope_id, &operation.operation_id)
        .await
        .expect("lookup")
        .expect("operation");
    assert_eq!(unknown.state, DurableOperationState::Indeterminate);
    let terminal = store
        .observe_terminal(
            &operation.scope_id,
            &operation.operation_id,
            &ReconciliationReceiptV1 {
                outcome: ReconciliationOutcome::Applied,
                evidence_digest: Digest32::of_bytes(b"destination-observed"),
                observer_id: stable_id("observer:automation"),
                observer_generation: generation(/*value*/ 1),
            },
        )
        .await
        .expect("reconcile");
    assert_eq!(terminal.state, DurableOperationState::Applied);
    let outbox = store
        .outbox_status(
            &operation.destination,
            &operation.scope_id,
            &operation.operation_id,
        )
        .await
        .expect("outbox")
        .expect("row");
    assert_eq!(outbox.state, DurableOutboxState::Acknowledged);
}

#[cfg(unix)]
#[tokio::test]
async fn newer_generation_adopts_unsettled_dispatch_and_fences_predecessor() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let operation = intent(b"owner-handoff-payload");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    store.prepare_intent(&operation).await.expect("prepare");
    let stale_claim = store
        .claim_next(
            &operation.destination,
            &stable_id("worker:old-generation"),
            generation(/*value*/ 1),
            Duration::from_secs(30),
        )
        .await
        .expect("claim")
        .expect("row");
    let (authority, signed, _authority_dir) =
        authority_fixture(&stale_claim.intent, /*nonce*/ 17);
    let authorized = store
        .authorize_dispatch(&authority, &signed, &stale_claim)
        .await
        .expect("authorize");
    store
        .execute_authorized(authorized, |_| DispatchEffect::Dispatched {
            value: (),
            dispatch_digest: Digest32::of_bytes(b"transport-dispatched"),
            acknowledgement_digest: Some(Digest32::of_bytes(b"transport-acknowledged")),
        })
        .await
        .expect("dispatch");

    let before = store
        .operation(&operation.scope_id, &operation.operation_id)
        .await
        .expect("lookup")
        .expect("operation");
    assert_eq!(before.state, DurableOperationState::Dispatched);
    assert_eq!(before.intent.owner_generation, generation(/*value*/ 1));

    let adopted = store
        .adopt_unsettled_generation(
            &operation.scope_id,
            &operation.operation_id,
            generation(/*value*/ 2),
        )
        .await
        .expect("adopt newer generation");
    assert_eq!(adopted.intent.owner_generation, generation(/*value*/ 2));
    assert_eq!(adopted.state, DurableOperationState::Indeterminate);
    assert!(adopted.writer_fence > stale_claim.fence);
    let outbox = store
        .outbox_status(
            &operation.destination,
            &operation.scope_id,
            &operation.operation_id,
        )
        .await
        .expect("outbox")
        .expect("row");
    assert_eq!(outbox.intent.owner_generation, generation(/*value*/ 2));
    assert_eq!(outbox.state, DurableOutboxState::Acknowledged);
    assert_eq!(outbox.fence, adopted.writer_fence);

    assert!(matches!(
        store
            .observe_terminal(
                &operation.scope_id,
                &operation.operation_id,
                &ReconciliationReceiptV1 {
                    outcome: ReconciliationOutcome::Applied,
                    evidence_digest: Digest32::of_bytes(b"stale-terminal-evidence"),
                    observer_id: stable_id("observer:old-generation"),
                    observer_generation: generation(/*value*/ 1),
                },
            )
            .await,
        Err(DurableOperationError::StaleGeneration)
    ));

    let replay = store
        .adopt_unsettled_generation(
            &operation.scope_id,
            &operation.operation_id,
            generation(/*value*/ 2),
        )
        .await
        .expect("same generation replay");
    assert_eq!(replay, adopted);

    let terminal = store
        .observe_terminal(
            &operation.scope_id,
            &operation.operation_id,
            &ReconciliationReceiptV1 {
                outcome: ReconciliationOutcome::Applied,
                evidence_digest: Digest32::of_bytes(b"destination-terminal-evidence"),
                observer_id: stable_id("observer:new-generation"),
                observer_generation: generation(/*value*/ 2),
            },
        )
        .await
        .expect("current generation terminal observation");
    assert_eq!(terminal.state, DurableOperationState::Applied);
}

#[cfg(unix)]
#[tokio::test]
async fn newer_generation_handoff_before_effect_entry_keeps_old_effect_count_zero() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let operation = intent(b"handoff-before-entry");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    store.prepare_intent(&operation).await.expect("prepare");
    let stale_claim = store
        .claim_next(
            &operation.destination,
            &stable_id("worker:old-generation"),
            generation(/*value*/ 1),
            Duration::from_secs(30),
        )
        .await
        .expect("claim")
        .expect("row");
    let (authority, signed, _authority_dir) =
        authority_fixture(&stale_claim.intent, /*nonce*/ 31);
    let authorized = store
        .authorize_dispatch(&authority, &signed, &stale_claim)
        .await
        .expect("authorize");

    let adopted = store
        .adopt_unsettled_generation(
            &operation.scope_id,
            &operation.operation_id,
            generation(/*value*/ 2),
        )
        .await
        .expect("handoff");
    assert_eq!(adopted.state, DurableOperationState::Indeterminate);

    let effect_count = std::cell::Cell::new(/*value*/ 0_u32);
    let result = store
        .execute_authorized(authorized, |_| {
            effect_count.set(effect_count.get() + 1);
            DispatchEffect::Dispatched {
                value: (),
                dispatch_digest: Digest32::of_bytes(b"must-not-dispatch"),
                acknowledgement_digest: None,
            }
        })
        .await;
    assert!(matches!(result, Err(DurableOperationError::StaleLease)));
    assert_eq!(
        effect_count.get(),
        0,
        "a predecessor generation must not cross the physical effect entry"
    );
}

#[cfg(unix)]
#[tokio::test]
async fn revocation_before_effect_entry_keeps_effect_count_zero_and_requeues() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let operation = intent(b"revoked-before-entry");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    store.prepare_intent(&operation).await.expect("prepare");
    let claim = store
        .claim_next(
            &operation.destination,
            &stable_id("worker:revoked"),
            generation(/*value*/ 1),
            Duration::from_secs(30),
        )
        .await
        .expect("claim")
        .expect("row");
    let (authority, signed, _authority_dir) = authority_fixture(&claim.intent, /*nonce*/ 32);
    let authorized = store
        .authorize_dispatch(&authority, &signed, &claim)
        .await
        .expect("authorize");
    authority
        .update_revocations(FinalUseRevocations {
            authority_epoch: 9,
            revision: 2,
            revoked_grant_ids: BTreeSet::from([signed.grant.grant_id.clone()]),
        })
        .expect("revoke before entry");

    let effect_count = std::cell::Cell::new(/*value*/ 0_u32);
    let result = store
        .execute_authorized(authorized, |_| {
            effect_count.set(effect_count.get() + 1);
            DispatchEffect::Dispatched {
                value: (),
                dispatch_digest: Digest32::of_bytes(b"must-not-dispatch"),
                acknowledgement_digest: None,
            }
        })
        .await;
    assert!(matches!(result, Err(DurableOperationError::Authority(_))));
    assert_eq!(effect_count.get(), 0);
    let record = store
        .operation(&operation.scope_id, &operation.operation_id)
        .await
        .expect("lookup")
        .expect("operation");
    assert_eq!(record.state, DurableOperationState::Prepared);
    let outbox = store
        .outbox_status(
            &operation.destination,
            &operation.scope_id,
            &operation.operation_id,
        )
        .await
        .expect("outbox")
        .expect("row");
    assert_eq!(outbox.state, DurableOutboxState::Queued);
    assert!(outbox.fence > claim.fence);
}

#[cfg(unix)]
#[tokio::test]
async fn proven_not_dispatched_requeues_with_a_new_fence() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let operation = intent(b"payload");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    store.prepare_intent(&operation).await.expect("prepare");
    let (authority, signed, _authority_dir) = authority_fixture(&operation, /*nonce*/ 7);
    let claim = store
        .claim_next(
            &operation.destination,
            &stable_id("worker:one"),
            generation(/*value*/ 1),
            Duration::from_secs(30),
        )
        .await
        .expect("claim")
        .expect("row");
    let authorized = store
        .authorize_dispatch(&authority, &signed, &claim)
        .await
        .expect("authorize");
    store
        .execute_authorized(authorized, |_| DispatchEffect::NotDispatched {
            value: (),
            reason_digest: Digest32::of_bytes(b"connection-refused-before-write"),
            retry_after: Duration::ZERO,
        })
        .await
        .expect("classify");
    let next = store
        .claim_next(
            &operation.destination,
            &stable_id("worker:two"),
            generation(/*value*/ 1),
            Duration::from_secs(30),
        )
        .await
        .expect("reclaim")
        .expect("row");
    assert!(next.fence > claim.fence);
    assert_eq!(next.attempts, 2);
}

#[tokio::test]
async fn terminal_gc_writes_tombstone_and_prevents_resurrection() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let operation = intent(b"payload");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    store.prepare_intent(&operation).await.expect("prepare");
    let claim = store
        .claim_next(
            &operation.destination,
            &stable_id("worker:one"),
            generation(/*value*/ 1),
            Duration::from_secs(1),
        )
        .await
        .expect("claim")
        .expect("row");
    sqlx::query(
        "UPDATE operation_ledger SET state = 'indeterminate', indeterminate_digest = ?,
         revision = revision + 1 WHERE scope_id = ? AND operation_id = ?",
    )
    .bind(Digest32::of_bytes(b"fixture").as_array().as_slice())
    .bind(operation.scope_id.as_str())
    .bind(operation.operation_id.as_str())
    .execute(&store.pool)
    .await
    .expect("fixture state");
    let terminal = store
        .observe_terminal(
            &operation.scope_id,
            &operation.operation_id,
            &ReconciliationReceiptV1 {
                outcome: ReconciliationOutcome::NotApplied,
                evidence_digest: Digest32::of_bytes(b"not-applied"),
                observer_id: stable_id("observer:test"),
                observer_generation: claim.owner_generation,
            },
        )
        .await
        .expect("terminal");
    let settled_at = terminal.terminal_at_unix_ms.expect("terminal timestamp");
    assert!(settled_at > 0);
    assert_eq!(
        store
            .prune_terminal(settled_at - 1, /*limit*/ 10)
            .await
            .expect("before inclusive cutoff"),
        0
    );
    let pruned = store
        .prune_terminal(settled_at, /*limit*/ 10)
        .await
        .expect("prune at inclusive cutoff");
    assert_eq!(pruned, 1);
    assert!(matches!(
        store.prepare_intent(&operation).await,
        Err(DurableOperationError::Retired(_))
    ));
}

#[tokio::test]
async fn retirement_never_discards_an_unreconciled_external_effect() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let operation = intent(b"retirement-payload");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    store.prepare_intent(&operation).await.expect("prepare");
    let claim = store
        .claim_next(
            &operation.destination,
            &stable_id("worker:retirement"),
            generation(/*value*/ 1),
            Duration::from_secs(1),
        )
        .await
        .expect("claim")
        .expect("row");

    sqlx::query(
        "UPDATE operation_ledger SET state = 'indeterminate', indeterminate_digest = ?,
         revision = revision + 1 WHERE scope_id = ? AND operation_id = ?",
    )
    .bind(
        Digest32::of_bytes(b"effect-may-have-crossed")
            .as_array()
            .as_slice(),
    )
    .bind(operation.scope_id.as_str())
    .bind(operation.operation_id.as_str())
    .execute(&store.pool)
    .await
    .expect("fixture indeterminate");

    assert_eq!(
        store
            .prune_terminal(u64::MAX, /*limit*/ 10)
            .await
            .expect("prune"),
        0,
        "retirement/GC must not erase an unresolved external effect",
    );
    let still_open = store
        .operation(&operation.scope_id, &operation.operation_id)
        .await
        .expect("lookup")
        .expect("operation remains");
    assert_eq!(still_open.state, DurableOperationState::Indeterminate);

    store
        .observe_terminal(
            &operation.scope_id,
            &operation.operation_id,
            &ReconciliationReceiptV1 {
                outcome: ReconciliationOutcome::Applied,
                evidence_digest: Digest32::of_bytes(b"terminal-retirement-observation"),
                observer_id: stable_id("observer:retirement"),
                observer_generation: claim.owner_generation,
            },
        )
        .await
        .expect("reconcile before retirement");
    assert_eq!(
        store
            .prune_terminal(u64::MAX, /*limit*/ 10)
            .await
            .expect("prune"),
        1
    );
    assert!(matches!(
        store.prepare_intent(&operation).await,
        Err(DurableOperationError::Retired(_))
    ));
}

#[tokio::test]
async fn migration_checksum_tamper_fails_reopen() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    store.close().await;
    let pool = crate::sqlite::open_durable_pool(&path)
        .await
        .expect("raw open");
    sqlx::query("UPDATE _sqlx_migrations SET checksum = X'00' WHERE version = 1")
        .execute(&pool)
        .await
        .expect("tamper");
    pool.close().await;
    assert!(matches!(
        StandaloneSqliteOperationStore::open(&path).await,
        Err(DurableOperationError::Corrupt(_))
    ));
}

#[tokio::test]
async fn future_migration_lineage_blocks_old_binary_reopen() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    store.close().await;
    let pool = crate::sqlite::open_durable_pool(&path)
        .await
        .expect("raw open");
    sqlx::query(
        "INSERT INTO _sqlx_migrations
         (version, description, success, checksum, execution_time)
         VALUES (999, 'future_kernel_operations_schema', 1, X'00', 0)",
    )
    .execute(&pool)
    .await
    .expect("install future migration marker");
    pool.close().await;

    assert!(matches!(
        StandaloneSqliteOperationStore::open(&path).await,
        Err(DurableOperationError::Corrupt(_))
    ));
}

#[tokio::test]
async fn corrupt_database_fails_closed() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    store.close().await;
    std::fs::write(&path, b"not a sqlite database").expect("corrupt");
    assert!(StandaloneSqliteOperationStore::open(&path).await.is_err());
}

#[tokio::test]
async fn retirement_cutoff_range_never_retires_pending_work_or_relaxes_batch_limits() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let operation = intent(b"pending cutoff boundary");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    store.prepare_intent(&operation).await.expect("prepare");
    for cutoff in [0, 1, i64::MAX as u64, (i64::MAX as u64) + 1, u64::MAX] {
        assert_eq!(
            store
                .prune_terminal(cutoff, /*limit*/ 1)
                .await
                .expect("cutoff"),
            0
        );
        assert_eq!(
            store
                .operation(&operation.scope_id, &operation.operation_id)
                .await
                .expect("lookup")
                .expect("pending identity retained")
                .state,
            DurableOperationState::Prepared
        );
    }
    for limit in [0, MAX_DURABLE_CLAIM_BATCH + 1] {
        assert!(matches!(
            store.prune_terminal(u64::MAX, limit).await,
            Err(DurableOperationError::Invalid("prune limit"))
        ));
    }
    // The query-bound rule is not a permissive replacement for value storage.
    assert!(matches!(
        to_i64(u64::MAX),
        Err(DurableOperationError::Capacity)
    ));
    store.close().await;
}

#[cfg(unix)]
#[path = "durable_dispatch_tests.rs"]
mod final_entry;

#[cfg(all(feature = "hia-native", unix))]
#[path = "owner_handoff_store_tests.rs"]
mod owner_handoff_tests;

// Compatible archive controls retained from the reviewed historical proposal.
// Existing controls above remain unchanged.

fn named_intent(
    operation_id: &str,
    payload: &[u8],
    expected_predecessor: Option<StableId>,
) -> OperationIntentV1 {
    OperationIntentV1 {
        operation_id: stable_id(operation_id),
        expected_predecessor,
        ..intent(payload)
    }
}

async fn terminalize_not_applied(
    store: &StandaloneSqliteOperationStore,
    operation: &OperationIntentV1,
    worker: &str,
) -> Result<DurableOperationRecord, DurableOperationError> {
    store.prepare_intent(operation).await?;
    let claim = store
        .claim_next(
            &operation.destination,
            &stable_id(worker),
            operation.owner_generation,
            Duration::from_secs(/*secs*/ 1),
        )
        .await?
        .ok_or_else(|| DurableOperationError::Missing(operation.operation_id.clone()))?;
    // Establish both sides of the fixture's uncertainty state in one transaction.
    // This fixture is not a product dispatch or a final-use authorization.
    let mut tx = store
        .pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .map_err(sqlx_error)?;
    let now = now_millis()?;
    sqlx::query(
        "UPDATE operation_ledger SET state = 'indeterminate', indeterminate_digest = ?,
         revision = revision + 1, updated_at_ms = ?
         WHERE scope_id = ? AND operation_id = ?",
    )
    .bind(
        Digest32::of_bytes(b"test-indeterminate")
            .as_array()
            .as_slice(),
    )
    .bind(now)
    .bind(operation.scope_id.as_str())
    .bind(operation.operation_id.as_str())
    .execute(&mut *tx)
    .await
    .map_err(sqlx_error)?;
    sqlx::query(
        "UPDATE cross_owner_outbox SET state = 'indeterminate', fence = fence + 1,
         worker_id = NULL, lease_until_ms = NULL, updated_at_ms = ?, terminal_at_ms = ?
         WHERE destination = ? AND scope_id = ? AND operation_id = ?",
    )
    .bind(now)
    .bind(now)
    .bind(operation.destination.as_str())
    .bind(operation.scope_id.as_str())
    .bind(operation.operation_id.as_str())
    .execute(&mut *tx)
    .await
    .map_err(sqlx_error)?;
    tx.commit().await.map_err(sqlx_error)?;
    store
        .observe_terminal(
            &operation.scope_id,
            &operation.operation_id,
            &ReconciliationReceiptV1 {
                outcome: ReconciliationOutcome::NotApplied,
                evidence_digest: Digest32::of_bytes(operation.operation_id.as_str().as_bytes()),
                observer_id: stable_id("observer:test"),
                observer_generation: claim.owner_generation,
            },
        )
        .await
}

#[tokio::test]
async fn predecessor_requires_existing_same_scope_and_survives_compaction() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    let pending = named_intent(
        "operation:test:pending-predecessor",
        b"pending",
        /*expected_predecessor*/ None,
    );
    store
        .prepare_intent(&pending)
        .await
        .expect("prepare pending");
    let blocked = named_intent(
        "operation:test:blocked-child",
        b"blocked child",
        Some(pending.operation_id.clone()),
    );
    let prepared = store
        .prepare_intent(&blocked)
        .await
        .expect("existing pending predecessor accepted");
    assert_eq!(prepared.record.intent, blocked);
    assert_eq!(prepared.record.state, DurableOperationState::Prepared);

    let missing = named_intent(
        "operation:test:missing-child",
        b"missing child",
        Some(stable_id("operation:test:missing-predecessor")),
    );
    assert!(matches!(
        store.prepare_intent(&missing).await,
        Err(DurableOperationError::Missing(_))
    ));

    let predecessor = named_intent(
        "operation:test:terminal-predecessor",
        b"terminal",
        /*expected_predecessor*/ None,
    );
    let terminal = terminalize_not_applied(&store, &predecessor, "worker:predecessor")
        .await
        .expect("terminal fixture");
    let child = named_intent(
        "operation:test:terminal-child",
        b"terminal child",
        Some(predecessor.operation_id.clone()),
    );
    store
        .prepare_intent(&child)
        .await
        .expect("terminal predecessor accepted");
    let terminal_at = terminal.terminal_at_unix_ms.expect("terminal timestamp");
    assert_eq!(
        store
            .prune_terminal(terminal_at, MAX_DURABLE_CLAIM_BATCH)
            .await
            .expect("prune predecessor"),
        1
    );
    let after_compaction = named_intent(
        "operation:test:tombstone-child",
        b"tombstone child",
        Some(predecessor.operation_id.clone()),
    );
    store
        .prepare_intent(&after_compaction)
        .await
        .expect("tombstone predecessor accepted");
    store.close().await;
    StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("reopen exact predecessor graph")
        .close()
        .await;
}

#[tokio::test]
async fn reopen_recomputes_operation_semantics_after_trigger_preserving_tamper() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let operation = intent(b"semantic tamper");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    store.prepare_intent(&operation).await.expect("prepare");
    store.close().await;

    let pool = crate::sqlite::open_durable_pool(&path)
        .await
        .expect("raw open");
    sqlx::query("DROP TRIGGER operation_ledger_identity_immutable")
        .execute(&pool)
        .await
        .expect("drop guard");
    sqlx::query(
        "UPDATE operation_ledger SET semantic_digest = ?
         WHERE scope_id = ? AND operation_id = ?",
    )
    .bind(
        Digest32::of_bytes(b"tampered semantic")
            .as_array()
            .as_slice(),
    )
    .bind(operation.scope_id.as_str())
    .bind(operation.operation_id.as_str())
    .execute(&pool)
    .await
    .expect("tamper semantic digest");
    sqlx::query(concat!(
        "CREATE TRIGGER operation_ledger_identity_immutable BEFORE UPDATE OF\n",
        "    scope_id, operation_id, semantic_digest, predecessor_operation_id,\n",
        "    destination, payload_digest, created_at_ms\n",
        "    ON operation_ledger\n",
        "BEGIN\n",
        "    SELECT RAISE(ABORT, 'operation identity is immutable');\n",
        "END",
    ))
    .execute(&pool)
    .await
    .expect("restore exact guard");
    pool.close().await;
    assert!(matches!(
        StandaloneSqliteOperationStore::open(&path).await,
        Err(DurableOperationError::Corrupt(_))
    ));
}

#[tokio::test]
async fn reopen_rejects_ledger_outbox_parity_loss() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let operation = intent(b"parity tamper");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    store.prepare_intent(&operation).await.expect("prepare");
    store.close().await;

    let pool = crate::sqlite::open_durable_pool(&path)
        .await
        .expect("raw open");
    sqlx::query("DROP TRIGGER cross_owner_outbox_active_no_delete")
        .execute(&pool)
        .await
        .expect("drop delete guard");
    sqlx::query("DELETE FROM cross_owner_outbox")
        .execute(&pool)
        .await
        .expect("delete outbox");
    sqlx::query(concat!(
        "CREATE TRIGGER cross_owner_outbox_active_no_delete BEFORE DELETE ON cross_owner_outbox\n",
        "WHEN OLD.state IN ('queued', 'leased')\n",
        "BEGIN\n",
        "    SELECT RAISE(ABORT, 'active outbox rows cannot be deleted');\n",
        "END",
    ))
    .execute(&pool)
    .await
    .expect("restore delete guard");
    pool.close().await;
    assert!(matches!(
        StandaloneSqliteOperationStore::open(&path).await,
        Err(DurableOperationError::Corrupt(_))
    ));
}

#[tokio::test]
async fn reopen_rejects_missing_schema_trigger() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    store.close().await;
    let pool = crate::sqlite::open_durable_pool(&path)
        .await
        .expect("raw open");
    sqlx::query("DROP TRIGGER operation_ledger_terminal_immutable")
        .execute(&pool)
        .await
        .expect("drop required trigger");
    pool.close().await;
    assert!(matches!(
        StandaloneSqliteOperationStore::open(&path).await,
        Err(DurableOperationError::Corrupt(_))
    ));
}

#[tokio::test]
async fn tombstone_archive_is_bounded_deterministic_and_verified_on_reopen() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    let first = named_intent(
        "operation:test:archive-one",
        b"archive one",
        /*expected_predecessor*/ None,
    );
    let second = named_intent(
        "operation:test:archive-two",
        b"archive two",
        /*expected_predecessor*/ None,
    );
    terminalize_not_applied(&store, &first, "worker:archive-one")
        .await
        .expect("terminal fixture");
    terminalize_not_applied(&store, &second, "worker:archive-two")
        .await
        .expect("terminal fixture");
    assert_eq!(
        store
            .prune_terminal(u64::MAX, MAX_DURABLE_CLAIM_BATCH)
            .await
            .expect("prune"),
        2
    );
    let segment = store
        .archive_tombstones(u64::MAX, MAX_DURABLE_CLAIM_BATCH)
        .await
        .expect("archive")
        .expect("segment");
    assert_eq!(segment.entry_count, 2);
    assert!(
        store
            .archive_tombstones(u64::MAX, MAX_DURABLE_CLAIM_BATCH)
            .await
            .expect("archive replay")
            .is_none()
    );
    store.close().await;
    let reopened = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("reopen verified archive");
    let stored: Vec<u8> =
        sqlx::query_scalar("SELECT segment_digest FROM operation_tombstone_segments")
            .fetch_one(&reopened.pool)
            .await
            .expect("stored segment");
    assert_eq!(
        decode_digest(stored).expect("digest"),
        segment.segment_digest
    );
}

#[tokio::test]
async fn reopen_rejects_archive_metadata_tamper_with_schema_restored() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    let first = named_intent(
        "operation:test:archive-tamper-one",
        b"one",
        /*expected_predecessor*/ None,
    );
    let second = named_intent(
        "operation:test:archive-tamper-two",
        b"two",
        /*expected_predecessor*/ None,
    );
    terminalize_not_applied(&store, &first, "worker:tamper-one")
        .await
        .expect("terminal fixture");
    terminalize_not_applied(&store, &second, "worker:tamper-two")
        .await
        .expect("terminal fixture");
    store
        .prune_terminal(u64::MAX, MAX_DURABLE_CLAIM_BATCH)
        .await
        .expect("prune");
    store
        .archive_tombstones(u64::MAX, MAX_DURABLE_CLAIM_BATCH)
        .await
        .expect("archive")
        .expect("segment");
    store.close().await;

    let pool = crate::sqlite::open_durable_pool(&path)
        .await
        .expect("raw open");
    sqlx::query("DROP TRIGGER operation_tombstone_segments_immutable")
        .execute(&pool)
        .await
        .expect("drop segment guard");
    sqlx::query("UPDATE operation_tombstone_segments SET entry_count = 1")
        .execute(&pool)
        .await
        .expect("tamper segment metadata");
    sqlx::query(concat!(
        "CREATE TRIGGER operation_tombstone_segments_immutable\n",
        "BEFORE UPDATE ON operation_tombstone_segments\n",
        "BEGIN\n",
        "    SELECT RAISE(ABORT, 'operation tombstone archive segments are immutable');\n",
        "END",
    ))
    .execute(&pool)
    .await
    .expect("restore segment guard");
    pool.close().await;
    assert!(matches!(
        StandaloneSqliteOperationStore::open(&path).await,
        Err(DurableOperationError::Corrupt(_))
    ));
}

#[tokio::test]
async fn verified_backup_reopens_with_the_exact_operation_snapshot() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let backup = directory.path().join("operations.backup.sqlite3");
    let operation = intent(b"backup payload");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    store.prepare_intent(&operation).await.expect("prepare");
    store
        .checkpoint_and_backup(&backup)
        .await
        .expect("verified backup");
    let restored = StandaloneSqliteOperationStore::open(&backup)
        .await
        .expect("reopen backup");
    let record = restored
        .operation(&operation.scope_id, &operation.operation_id)
        .await
        .expect("lookup")
        .expect("backed-up operation");
    assert_eq!(record.semantic_digest, operation.semantic_digest());
    assert_eq!(record.state, DurableOperationState::Prepared);
}

#[tokio::test]
async fn terminal_observation_requires_outbox_before_ledger_mutation() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let operation = intent(b"missing-outbox terminal observation");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    store.prepare_intent(&operation).await.expect("prepare");
    sqlx::query(
        "UPDATE operation_ledger SET state = 'indeterminate', indeterminate_digest = ?
         WHERE scope_id = ? AND operation_id = ?",
    )
    .bind(
        Digest32::of_bytes(b"unknown-dispatch")
            .as_array()
            .as_slice(),
    )
    .bind(operation.scope_id.as_str())
    .bind(operation.operation_id.as_str())
    .execute(&store.pool)
    .await
    .expect("create indeterminate fault fixture");
    let before = store
        .operation(&operation.scope_id, &operation.operation_id)
        .await
        .expect("read before")
        .expect("prepared row");
    // Model parity loss in this private fixture while leaving the actual
    // production schema and guard restored before the owner is observed.
    let mut fault = store
        .pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("fault transaction");
    let guard_sql: String = sqlx::query_scalar(
        "SELECT sql FROM sqlite_master
         WHERE type = 'trigger' AND name = 'cross_owner_outbox_active_no_delete'",
    )
    .fetch_one(&mut *fault)
    .await
    .expect("save exact delete guard");
    sqlx::query("DROP TRIGGER cross_owner_outbox_active_no_delete")
        .execute(&mut *fault)
        .await
        .expect("remove fixture delete guard");
    let deleted =
        sqlx::query("DELETE FROM cross_owner_outbox WHERE scope_id = ? AND operation_id = ?")
            .bind(operation.scope_id.as_str())
            .bind(operation.operation_id.as_str())
            .execute(&mut *fault)
            .await
            .expect("remove exact outbox fault fixture");
    assert_eq!(deleted.rows_affected(), 1);
    sqlx::query(sqlx::AssertSqlSafe(guard_sql.clone()))
        .execute(&mut *fault)
        .await
        .expect("restore complete original delete guard");
    let restored: String = sqlx::query_scalar(
        "SELECT sql FROM sqlite_master
         WHERE type = 'trigger' AND name = 'cross_owner_outbox_active_no_delete'",
    )
    .fetch_one(&mut *fault)
    .await
    .expect("read restored guard");
    assert_eq!(restored, guard_sql);
    fault
        .commit()
        .await
        .expect("commit private parity-loss fixture");
    let receipt = ReconciliationReceiptV1 {
        outcome: ReconciliationOutcome::Applied,
        evidence_digest: Digest32::of_bytes(b"observed-terminal"),
        observer_id: stable_id("observer:terminal"),
        observer_generation: operation.owner_generation,
    };
    assert!(matches!(
        store
            .observe_terminal(&operation.scope_id, &operation.operation_id, &receipt)
            .await,
        Err(DurableOperationError::Missing(id)) if id == operation.operation_id
    ));
    let after = store
        .operation(&operation.scope_id, &operation.operation_id)
        .await
        .expect("read after")
        .expect("unchanged row");
    assert_eq!(
        after, before,
        "missing outbox must not commit a terminal ledger state"
    );
}
