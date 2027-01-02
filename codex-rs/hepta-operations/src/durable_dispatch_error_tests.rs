use super::*;

use codex_hepta_contracts::FinalUseError;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn entry_rejection_preserves_primary_when_release_also_fails() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    let operation = intent(b"revoked entry with unavailable release");
    store.prepare_intent(&operation).await.expect("prepare");
    let (authority, signed, _authority_dir) = authority_fixture(&operation, /*nonce*/ 41);
    let claim = store
        .claim_next(
            &operation.destination,
            &stable_id("worker:double-error"),
            generation(/*value*/ 1),
            Duration::from_millis(MAX_DURABLE_LEASE_MS),
        )
        .await
        .expect("claim")
        .expect("claim row");
    let authorized = store
        .authorize_dispatch(&authority, &signed, &claim)
        .await
        .expect("authorize");
    authority
        .update_revocations(FinalUseRevocations {
            authority_epoch: signed.grant.authority_epoch,
            revision: 2,
            revoked_grant_ids: BTreeSet::from([signed.grant.grant_id.clone()]),
        })
        .expect("revoke before entry");
    // The current dispatcher begins its writer transaction before FinalUse
    // entry. Reject only the actual release UPDATE, so the primary rejection
    // and cleanup failure both occur inside that unchanged transaction.
    sqlx::query(
        "CREATE TRIGGER reject_dispatch_release
         BEFORE UPDATE OF state ON operation_ledger
         WHEN OLD.state = 'dispatching' AND NEW.state = 'prepared'
         BEGIN
             SELECT RAISE(ABORT, 'injected dispatch release failure');
         END",
    )
    .execute(&store.pool)
    .await
    .expect("install release failure");
    let mut effect_entered = false;
    let error = store
        .execute_authorized(authorized, |_| {
            effect_entered = true;
            DispatchEffect::Dispatched {
                value: (),
                dispatch_digest: Digest32::of_bytes(b"must-not-dispatch"),
                acknowledgement_digest: None,
            }
        })
        .await
        .expect_err("entry rejection and failed release");
    assert!(!effect_entered);
    let DurableOperationError::DispatchCleanup { primary, cleanup } = &error else {
        panic!("both typed errors must survive: {error:?}");
    };
    assert!(matches!(
        primary.as_ref(),
        DurableOperationError::Authority(FinalUseError::Revoked)
    ));
    assert!(matches!(
        cleanup.as_ref(),
        DurableOperationError::Unavailable(_)
    ));
    let source = std::error::Error::source(&error)
        .expect("primary source")
        .downcast_ref::<DurableOperationError>()
        .expect("original primary type");
    assert!(std::ptr::eq(source, primary.as_ref()));
    store.close().await;

    // The failed cleanup is not a successful requeue or terminal observation.
    let pool = crate::sqlite::open_durable_pool(&path)
        .await
        .expect("read original durable state");
    let states: (String, String) = sqlx::query_as(
        "SELECT l.state, o.state FROM operation_ledger l
         JOIN cross_owner_outbox o
           ON o.scope_id = l.scope_id AND o.operation_id = l.operation_id
         WHERE l.scope_id = ? AND l.operation_id = ? AND o.destination = ?",
    )
    .bind(operation.scope_id.as_str())
    .bind(operation.operation_id.as_str())
    .bind(operation.destination.as_str())
    .fetch_one(&pool)
    .await
    .expect("durable state");
    assert_eq!(states, ("dispatching".to_owned(), "leased".to_owned()));
    pool.close().await;
}

#[tokio::test]
async fn entry_rejection_keeps_original_error_when_release_succeeds() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    let operation = intent(b"revoked entry with successful release");
    store.prepare_intent(&operation).await.expect("prepare");
    let (authority, signed, _authority_dir) = authority_fixture(&operation, /*nonce*/ 42);
    let claim = store
        .claim_next(
            &operation.destination,
            &stable_id("worker:entry-rejected"),
            generation(/*value*/ 1),
            Duration::from_millis(MAX_DURABLE_LEASE_MS),
        )
        .await
        .expect("claim")
        .expect("claim row");
    let authorized = store
        .authorize_dispatch(&authority, &signed, &claim)
        .await
        .expect("authorize");
    authority
        .update_revocations(FinalUseRevocations {
            authority_epoch: signed.grant.authority_epoch,
            revision: 2,
            revoked_grant_ids: BTreeSet::from([signed.grant.grant_id.clone()]),
        })
        .expect("revoke before entry");
    let mut effect_entered = false;
    let error = store
        .execute_authorized(authorized, |_| {
            effect_entered = true;
            DispatchEffect::Dispatched {
                value: (),
                dispatch_digest: Digest32::of_bytes(b"must-not-dispatch"),
                acknowledgement_digest: None,
            }
        })
        .await
        .expect_err("original entry rejection");
    assert!(!effect_entered);
    assert!(matches!(
        error,
        DurableOperationError::Authority(FinalUseError::Revoked)
    ));
    let record = store
        .operation(&operation.scope_id, &operation.operation_id)
        .await
        .expect("operation lookup")
        .expect("operation retained");
    assert_eq!(
        (
            &record.intent,
            record.semantic_digest,
            record.state,
            record.authority_epoch,
            record.authority_digest,
        ),
        (
            &operation,
            operation.semantic_digest(),
            DurableOperationState::Prepared,
            None,
            None,
        )
    );
    let reclaimed = store
        .claim_next(
            &operation.destination,
            &stable_id("worker:after-rejected-entry"),
            generation(/*value*/ 1),
            Duration::from_millis(MAX_DURABLE_LEASE_MS),
        )
        .await
        .expect("requeue lookup")
        .expect("safely requeued");
    assert!(reclaimed.fence > claim.fence);
    assert_eq!(reclaimed.intent, operation);
    store.close().await;
}
