use std::time::Duration;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::DurableOperationError;
use crate::DurableOperationIntentV1 as OperationIntentV1;
use crate::DurableOperationRecord;
use crate::DurableOperationState;
use crate::DurableOperationStore;
use crate::DurableOutboxState;
use crate::MAX_DURABLE_OUTBOX_ATTEMPTS;
use crate::OutboxStatusV1;
use crate::durable_store::now_millis;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("stable id")
}

fn generation(value: u64) -> Generation {
    Generation::new(value).expect("generation")
}

fn intent(operation_id: &str) -> OperationIntentV1 {
    OperationIntentV1 {
        scope_id: id("scope:interactive"),
        operation_id: id(operation_id),
        expected_predecessor: None,
        destination: id("automation.taskflow"),
        payload_digest: Digest32::of_bytes(operation_id.as_bytes()),
        owner_generation: generation(1),
    }
}

#[tokio::test]
async fn exact_claim_never_consumes_an_older_queued_operation() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let store = DurableOperationStore::open(&path).await.expect("open");
    let older = intent("operation:0001");
    let requested = intent("operation:9999");
    store.prepare_intent(&older).await.expect("prepare older");
    store
        .prepare_intent(&requested)
        .await
        .expect("prepare requested");

    let claim = store
        .claim_operation(
            &requested.scope_id,
            &requested.operation_id,
            &id("worker:interactive"),
            generation(1),
            Duration::from_secs(5),
        )
        .await
        .expect("claim")
        .expect("claim row");
    assert_eq!(claim.intent.operation_id, requested.operation_id);

    let older_status = store
        .outbox_status(&older.destination, &older.scope_id, &older.operation_id)
        .await
        .expect("status")
        .expect("older row");
    assert_eq!(older_status.state.as_str(), "queued");
}

#[tokio::test]
async fn exact_claim_fences_lower_generation_and_allows_current_takeover() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let store = DurableOperationStore::open(&path).await.expect("open");
    let operation = intent("operation:takeover");
    store.prepare_intent(&operation).await.expect("prepare");
    let first = store
        .claim_operation(
            &operation.scope_id,
            &operation.operation_id,
            &id("worker:first"),
            generation(2),
            Duration::from_secs(30),
        )
        .await
        .expect("claim")
        .expect("row");
    expire_lease(&store, &operation).await;

    assert!(matches!(
        store
            .claim_operation(
                &operation.scope_id,
                &operation.operation_id,
                &id("worker:stale"),
                generation(1),
                Duration::from_secs(1),
            )
            .await,
        Err(DurableOperationError::StaleGeneration)
    ));
    let current = store
        .claim_operation(
            &operation.scope_id,
            &operation.operation_id,
            &id("worker:current"),
            generation(3),
            Duration::from_secs(1),
        )
        .await
        .expect("takeover")
        .expect("row");
    assert!(current.fence > first.fence);
    assert_eq!(current.owner_generation, generation(3));
}

async fn expire_lease(store: &DurableOperationStore, operation: &OperationIntentV1) {
    // Keep the real schema's lease_until_ms > updated_at_ms invariant even
    // when fixture creation and expiry happen in the same clock millisecond.
    let expires_at: i64 = sqlx::query_scalar(
        "UPDATE cross_owner_outbox SET lease_until_ms = updated_at_ms + 1
         WHERE destination = ? AND scope_id = ? AND operation_id = ?
         RETURNING lease_until_ms",
    )
    .bind(operation.destination.as_str())
    .bind(operation.scope_id.as_str())
    .bind(operation.operation_id.as_str())
    .fetch_one(&store.pool)
    .await
    .expect("expire lease fixture");
    tokio::time::timeout(Duration::from_secs(1), async {
        while now_millis().expect("expiry clock") < expires_at {
            tokio::time::sleep(Duration::from_millis(1)).await;
        }
    })
    .await
    .expect("clock reaches fixture expiry");
}

async fn snapshot(
    store: &DurableOperationStore,
    operation: &OperationIntentV1,
) -> (DurableOperationRecord, OutboxStatusV1) {
    (
        store
            .operation(&operation.scope_id, &operation.operation_id)
            .await
            .expect("operation lookup")
            .expect("operation row"),
        store
            .outbox_status(
                &operation.destination,
                &operation.scope_id,
                &operation.operation_id,
            )
            .await
            .expect("outbox lookup")
            .expect("outbox row"),
    )
}

#[tokio::test]
async fn exact_claim_recovers_only_requested_scope_and_operation() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let first = DurableOperationStore::open(&path)
        .await
        .expect("first owner");
    let survivor = DurableOperationStore::open(&path).await.expect("survivor");
    let requested = intent("operation:requested");
    let other_operation = intent("operation:other");
    let other_scope = OperationIntentV1 {
        scope_id: id("scope:other"),
        ..requested.clone()
    };
    let mut claims = Vec::new();
    for operation in [&requested, &other_operation, &other_scope] {
        first.prepare_intent(operation).await.expect("prepare");
        claims.push(
            first
                .claim_operation(
                    &operation.scope_id,
                    &operation.operation_id,
                    &id("worker:first"),
                    generation(1),
                    Duration::from_secs(30),
                )
                .await
                .expect("initial claim")
                .expect("claim row"),
        );
        expire_lease(&first, operation).await;
    }
    let untouched = [
        snapshot(&first, &other_operation).await,
        snapshot(&first, &other_scope).await,
    ];
    let current = survivor
        .claim_operation(
            &requested.scope_id,
            &requested.operation_id,
            &id("worker:survivor"),
            generation(2),
            Duration::from_secs(30),
        )
        .await
        .expect("recover exact expired lease")
        .expect("recovered claim");
    let expected_intent = OperationIntentV1 {
        owner_generation: generation(2),
        ..requested.clone()
    };
    assert_eq!(current.intent, expected_intent);
    assert_eq!(
        current.intent.semantic_digest(),
        requested.semantic_digest()
    );
    assert_eq!(current.attempts, claims[0].attempts + 1);
    assert_eq!(current.fence, claims[0].fence + 2);
    assert!(matches!(
        first.renew_claim(&claims[0], Duration::from_secs(30)).await,
        Err(DurableOperationError::StaleLease)
    ));
    assert_eq!(
        [
            snapshot(&first, &other_operation).await,
            snapshot(&first, &other_scope).await,
        ],
        untouched,
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn exact_claim_allows_only_one_concurrent_owner_to_recover_an_expired_lease() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let original = DurableOperationStore::open(&path)
        .await
        .expect("original owner");
    // Both independent pools are already open when the lease expires, so
    // recovery must happen in the exact claim itself, not during open().
    let owner_a = DurableOperationStore::open(&path).await.expect("owner a");
    let owner_b = DurableOperationStore::open(&path).await.expect("owner b");
    let operation = intent("operation:concurrent-recovery");
    original.prepare_intent(&operation).await.expect("prepare");
    let stale = original
        .claim_operation(
            &operation.scope_id,
            &operation.operation_id,
            &id("worker:expired"),
            generation(1),
            Duration::from_secs(30),
        )
        .await
        .expect("initial claim")
        .expect("initial claim row");
    expire_lease(&original, &operation).await;

    let contender_count = 2;
    let barrier = std::sync::Arc::new(tokio::sync::Barrier::new(contender_count));
    let mut tasks = Vec::new();
    for (worker_id, store) in [(id("worker:a"), owner_a), (id("worker:b"), owner_b)] {
        let barrier = std::sync::Arc::clone(&barrier);
        let operation = operation.clone();
        tasks.push(tokio::spawn(async move {
            barrier.wait().await;
            let result = store
                .claim_operation(
                    &operation.scope_id,
                    &operation.operation_id,
                    &worker_id,
                    generation(2),
                    Duration::from_secs(30),
                )
                .await;
            (worker_id, result)
        }));
    }

    let mut winner = None;
    let mut unclaimed = 0;
    for task in tasks {
        let (worker_id, result) = task.await.expect("claim task");
        if let Some(claim) = result.expect("concurrent claim") {
            assert!(winner.is_none(), "at most one owner receives the lease");
            assert_eq!(claim.worker_id, worker_id);
            winner = Some(claim);
        } else {
            unclaimed += 1;
        }
    }
    assert_eq!(unclaimed, 1);
    let winner = winner.expect("exactly one owner recovers the lease");
    let expected_intent = OperationIntentV1 {
        owner_generation: generation(2),
        ..operation.clone()
    };
    assert_eq!(winner.intent, expected_intent);
    assert_eq!(winner.attempts, stale.attempts + 1);
    assert_eq!(winner.fence, stale.fence + 2);
    let (record, outbox) = snapshot(&original, &operation).await;
    assert_eq!(record.intent, expected_intent);
    assert_eq!(record.state, DurableOperationState::Prepared);
    assert_eq!(record.writer_fence, winner.fence);
    assert_eq!(outbox.state, DurableOutboxState::Leased);
    assert_eq!(outbox.attempts, winner.attempts);
    assert_eq!(outbox.fence, winner.fence);
    assert_eq!(outbox.worker_id, Some(winner.worker_id));
    assert_eq!(outbox.lease_until_unix_ms, Some(winner.expires_at_unix_ms));
    assert!(matches!(
        original.renew_claim(&stale, Duration::from_secs(30)).await,
        Err(DurableOperationError::StaleLease)
    ));
}

#[tokio::test]
async fn exact_claim_keeps_original_attempt_budget_across_warm_and_cold_recovery() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let operation = intent("operation:persistent-budget");
    let mut store = DurableOperationStore::open(&path).await.expect("open");
    store.prepare_intent(&operation).await.expect("prepare");
    let mut previous_fence = None;
    for expected_attempt in 1..=MAX_DURABLE_OUTBOX_ATTEMPTS {
        let claim = store
            .claim_operation(
                &operation.scope_id,
                &operation.operation_id,
                &id("worker:budget"),
                generation(1),
                Duration::from_secs(30),
            )
            .await
            .expect("claim original operation")
            .expect("claim row");
        assert_eq!(claim.intent, operation);
        assert_eq!(claim.attempts, expected_attempt);
        if let Some(fence) = previous_fence {
            assert_eq!(claim.fence, fence + 2);
        }
        previous_fence = Some(claim.fence);
        expire_lease(&store, &operation).await;
        if expected_attempt % 2 == 0 {
            store.close().await;
            store = DurableOperationStore::open(&path)
                .await
                .expect("cold reopen");
        }
    }
    for _ in 0..2 {
        assert!(matches!(
            store
                .claim_operation(
                    &operation.scope_id,
                    &operation.operation_id,
                    &id("worker:exhausted"),
                    generation(2),
                    Duration::from_secs(30),
                )
                .await,
            Err(DurableOperationError::Capacity)
        ));
        let (record, outbox) = snapshot(&store, &operation).await;
        assert_eq!(record.intent, operation);
        assert_eq!(record.semantic_digest, operation.semantic_digest());
        assert_eq!(outbox.attempts, MAX_DURABLE_OUTBOX_ATTEMPTS);
        store.close().await;
        store = DurableOperationStore::open(&path)
            .await
            .expect("reopen exhausted owner");
    }
}

#[cfg(unix)]
fn authority_fixture(
    operation: &OperationIntentV1,
) -> (
    codex_hepta_contracts::FinalUseAuthority,
    codex_hepta_contracts::SignedFinalUseGrant,
    tempfile::TempDir,
) {
    use codex_hepta_contracts::FinalUseAuthority;
    use codex_hepta_contracts::FinalUseGrant;
    use codex_hepta_contracts::FinalUseRevocations;
    use codex_hepta_contracts::SignedFinalUseGrant;
    use ed25519_dalek::Signer;
    use ed25519_dalek::SigningKey;
    use std::collections::BTreeSet;
    use std::os::unix::fs::PermissionsExt;

    let signing = SigningKey::from_bytes(&[47; 32]);
    let now = u64::try_from(now_millis().expect("authority clock")).expect("positive clock");
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "security-owner".to_owned(),
        authority_epoch: 9,
        grant_id: "grant:exact-recovery".to_owned(),
        nonce: [77; 32],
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
        .expect("authority permissions");
    let authority = FinalUseAuthority::open_state_dir(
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
async fn exact_claim_preserves_unknown_dispatch_and_does_not_requeue_after_reopen() {
    for state in [
        DurableOperationState::Dispatching,
        DurableOperationState::Dispatched,
    ] {
        let directory = tempfile::tempdir().expect("tempdir");
        let path = directory.path().join("operations.sqlite3");
        let store = DurableOperationStore::open(&path).await.expect("open");
        let survivor = DurableOperationStore::open(&path).await.expect("survivor");
        let requested = intent("operation:unknown-dispatch");
        let unrelated = OperationIntentV1 {
            scope_id: id("scope:unrelated-dispatch"),
            ..requested.clone()
        };
        let mut claims = Vec::new();
        for operation in [&requested, &unrelated] {
            store.prepare_intent(operation).await.expect("prepare");
            let claim = store
                .claim_operation(
                    &operation.scope_id,
                    &operation.operation_id,
                    &id("worker:first"),
                    generation(1),
                    Duration::from_secs(30),
                )
                .await
                .expect("claim")
                .expect("claim row");
            let (authority, signed, _authority_dir) = authority_fixture(&claim.intent);
            let authorized = store
                .authorize_dispatch(&authority, &signed, &claim)
                .await
                .expect("durable dispatch admission");
            drop(authorized);
            if state == DurableOperationState::Dispatched {
                store
                    .record_dispatch(&claim, Digest32::of_bytes(b"downstream-dispatch"))
                    .await
                    .expect("durable dispatch record");
            }
            expire_lease(&store, operation).await;
            claims.push(claim);
        }
        let unrelated_before = snapshot(&store, &unrelated).await;
        assert!(
            survivor
                .claim_operation(
                    &requested.scope_id,
                    &requested.operation_id,
                    &id("worker:survivor"),
                    generation(2),
                    Duration::from_secs(30),
                )
                .await
                .expect("recover unknown effect")
                .is_none()
        );
        let recovered = snapshot(&store, &requested).await;
        assert_eq!(recovered.0.state, DurableOperationState::Indeterminate);
        assert_eq!(recovered.1.state, DurableOutboxState::Indeterminate);
        assert_eq!(recovered.0.intent, requested);
        assert!(recovered.0.indeterminate_digest.is_some());
        assert_eq!(recovered.1.attempts, claims[0].attempts);
        assert_eq!(recovered.1.fence, claims[0].fence + 1);
        assert_eq!(recovered.1.worker_id, None);
        assert_eq!(recovered.1.lease_until_unix_ms, None);
        assert_eq!(snapshot(&store, &unrelated).await, unrelated_before);
        assert!(matches!(
            store.renew_claim(&claims[0], Duration::from_secs(30)).await,
            Err(DurableOperationError::StaleLease)
        ));
        store.close().await;
        survivor.close().await;
        let reopened = DurableOperationStore::open(&path)
            .await
            .expect("cold reopen");
        assert_eq!(snapshot(&reopened, &requested).await, recovered);
        assert!(
            reopened
                .claim_operation(
                    &requested.scope_id,
                    &requested.operation_id,
                    &id("worker:reopened"),
                    generation(3),
                    Duration::from_secs(30),
                )
                .await
                .expect("must not repeat unknown effect")
                .is_none()
        );
        assert_eq!(snapshot(&reopened, &requested).await, recovered);
    }
}
