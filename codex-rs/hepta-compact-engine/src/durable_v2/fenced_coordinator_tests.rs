use super::*;
use crate::durable_v2::product_e2e_tests::ProductTrustFixture;
use crate::durable_v2::product_e2e_tests::sealed_publication;
use ed25519_dalek::Signer;
use sqlx::sqlite::SqlitePoolOptions;
use std::sync::Arc;
use std::time::Duration;
use tempfile::TempDir;
use tokio::sync::Notify;
use tokio::sync::oneshot;

const NOW: u64 = 1_800_000_000;

struct Fixture {
    _temp: TempDir,
    url: String,
    trust: ProductTrustFixture,
    coordinator: MemoryCheckpointCoordinatorV2,
    checkpoint: Digest32,
    observer: SqlitePool,
}

impl Fixture {
    async fn new() -> Self {
        let temp = TempDir::new().expect("tempdir");
        let url = format!("sqlite://{}", temp.path().join("fence.db").display());
        let owner = codex_hepta_types::StableId::new("owner:race").expect("owner");
        let trust = ProductTrustFixture::new(&owner);
        let coordinator = MemoryCheckpointCoordinatorV2::open_with_manifest_chain(
            &url,
            owner.as_str(),
            trust.root.verifying_key().to_bytes(),
            std::slice::from_ref(&trust.manifest_bytes),
            "lease:old",
            /*lease_epoch*/ 1,
            NOW + 600,
            NOW,
        )
        .await
        .expect("open owner");
        let publication = sealed_publication(
            &trust,
            &["memory:a"],
            /*compact_generation*/ 1,
            /*checkpoint_generation*/ 1,
            /*predecessor*/ None,
            "first",
        );
        let checkpoint = publication.candidate().checkpoint().checkpoint_digest;
        coordinator
            .publish_verified_checkpoint("first", &publication, NOW + 5, NOW)
            .await
            .expect("publish");
        let observer = open_pool(&url).await.expect("observer");
        Self {
            _temp: temp,
            url,
            trust,
            coordinator,
            checkpoint,
            observer,
        }
    }

    async fn settle_retention(&self) {
        self.coordinator
            .revoke_checkpoint(self.checkpoint, Digest32::of_bytes(b"reason"), NOW + 1)
            .await
            .expect("revoke");
        while let Some(event) = self
            .coordinator
            .claim_next_outbox(NOW + 2, "settle")
            .await
            .expect("claim")
        {
            self.coordinator
                .complete_outbox(&event, NOW + 3)
                .await
                .expect("complete");
        }
    }

    fn successor(&self, different: bool) -> Vec<u8> {
        let mut manifest = self.trust.registry.manifest().clone();
        manifest.sequence = 2;
        manifest.predecessor_manifest_digest = Some(self.trust.registry.manifest_digest());
        if different {
            manifest.valid_until_unix_seconds -= 1;
        }
        manifest.signature = self
            .trust
            .root
            .sign(&manifest.signing_bytes().expect("signing bytes"))
            .to_bytes();
        manifest.encode().expect("manifest")
    }

    fn single_connection_pool(&self) -> SqlitePool {
        codex_state::SqliteConfig::open_existing_lazy_durable_evidence_url(
            &self.url,
            SqlitePoolOptions::new().max_connections(1),
        )
        .expect("one test connection")
    }
}

#[derive(Clone, Copy, Debug)]
enum Operation {
    Revoke,
    Claim,
    Complete,
    Reconcile,
    Recover,
    Release,
    Install,
    Publish,
}

#[derive(Clone, Copy, Debug)]
enum Replacement {
    Lease,
    Manifest,
}

#[derive(Debug, PartialEq)]
struct Snapshot {
    revocations: i64,
    outbox: Vec<(String, String, Option<String>, i64)>,
    admissions: Vec<(String, String, Option<i64>)>,
    nonces: i64,
    manifests: i64,
}

async fn snapshot(connection: &mut SqliteConnection) -> Snapshot {
    Snapshot {
        revocations: sqlx::query_scalar("SELECT COUNT(*) FROM compaction_checkpoint_revocations")
            .fetch_one(&mut *connection).await.expect("revocations"),
        outbox: sqlx::query_as("SELECT event_id, state, claim_token, attempt_count FROM compaction_outbox ORDER BY event_id")
            .fetch_all(&mut *connection).await.expect("outbox"),
        admissions: sqlx::query_as("SELECT idempotency_key, state, released_at_unix_seconds FROM compaction_publication_admissions_v2 ORDER BY idempotency_key")
            .fetch_all(&mut *connection).await.expect("admissions"),
        nonces: sqlx::query_scalar("SELECT COUNT(*) FROM compaction_nonce_reservations_v2")
            .fetch_one(&mut *connection).await.expect("nonces"),
        manifests: sqlx::query_scalar("SELECT COUNT(*) FROM compaction_manifest_log_v2")
            .fetch_one(&mut *connection).await.expect("manifests"),
    }
}

async fn fence_race(operation: Operation, replacement: Replacement) {
    let mut fixture = Fixture::new().await;
    if matches!(operation, Operation::Release) {
        fixture.settle_retention().await;
    }
    let claimed = if matches!(
        operation,
        Operation::Complete | Operation::Reconcile | Operation::Recover
    ) {
        fixture
            .coordinator
            .claim_next_outbox(NOW + 1, "before-race")
            .await
            .expect("claim")
            .expect("event")
    } else {
        DurableCompactionOutboxEventV1 {
            event_id: Digest32::of_bytes(b"unused"),
            publication_digest: Digest32::of_bytes(b"unused"),
            event_kind: String::new(),
            payload: Vec::new(),
            attempt_count: 0,
            claim_token: String::new(),
        }
    };
    let next_manifest = fixture.successor(/*different*/ false);
    let next_publication = sealed_publication(
        &fixture.trust,
        &["memory:a", "memory:b"],
        /*compact_generation*/ 1,
        /*checkpoint_generation*/ 2,
        Some(fixture.checkpoint),
        "second",
    );

    // WAL readers still see the old owner while this replacement holds the write lock.
    let mut writer = fixture
        .observer
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("writer");
    match replacement {
        Replacement::Lease => {
            let updated = sqlx::query("UPDATE compaction_owner_fence_v2 SET lease_token_digest = ?, lease_epoch = 2, lease_expires_at_unix_seconds = ?, updated_at_unix_seconds = ? WHERE lease_epoch = 1 AND lease_expires_at_unix_seconds <= ?")
                .bind(Digest32::of_bytes(b"lease:new").to_string())
                .bind((NOW + 1_200) as i64).bind((NOW + 601) as i64).bind((NOW + 601) as i64)
                .execute(&mut *writer).await.expect("replace owner");
            assert_eq!(updated.rows_affected(), 1);
        }
        Replacement::Manifest => {
            let bytes = fixture.successor(/*different*/ true);
            let manifest = VerifiedCompactionTrustRegistryV1::verify(
                fixture.trust.root.verifying_key().to_bytes(),
                &bytes,
            )
            .expect("verified successor");
            sqlx::query("INSERT INTO compaction_manifest_log_v2 (owner_id, manifest_digest, sequence, predecessor_manifest_digest, root_key_digest, manifest_bytes, activated_at_unix_seconds) VALUES (?, ?, 2, ?, ?, ?, ?)")
                .bind(fixture.coordinator.owner_id()).bind(manifest.manifest_digest().to_string())
                .bind(fixture.trust.registry.manifest_digest().to_string()).bind(manifest.root_key_digest().to_string())
                .bind(&bytes).bind((NOW + 1) as i64).execute(&mut *writer).await.expect("manifest log");
            sqlx::query("UPDATE active_compaction_manifest_v2 SET manifest_digest = ?, sequence = 2, updated_at_unix_seconds = ? WHERE owner_id = ?")
                .bind(manifest.manifest_digest().to_string()).bind((NOW + 1) as i64)
                .bind(fixture.coordinator.owner_id()).execute(&mut *writer).await.expect("activate manifest");
        }
    }
    let expected = snapshot(&mut writer).await;

    // This is the actual pool used by verify_fence. Its release notification means
    // the old row has been read, before the separate write transaction can acquire its lock.
    let read_completed = Arc::new(Notify::new());
    let signal = read_completed.clone();
    fixture.coordinator.metadata =
        codex_state::SqliteConfig::open_existing_lazy_durable_evidence_url(
            &fixture.url,
            SqlitePoolOptions::new()
                .max_connections(1)
                .after_release(move |_, _| {
                    let signal = signal.clone();
                    Box::pin(async move {
                        signal.notify_one();
                        Ok(true)
                    })
                }),
        )
        .expect("notification test connection");

    let mut coordinator = fixture.coordinator.clone();
    let checkpoint = fixture.checkpoint;
    let task = tokio::spawn(async move {
        match operation {
            Operation::Revoke => coordinator
                .revoke_checkpoint(checkpoint, Digest32::of_bytes(b"stale"), NOW + 10)
                .await
                .map(|_| ()),
            Operation::Claim => coordinator
                .claim_next_outbox(NOW + 10, "stale")
                .await
                .map(|_| ()),
            Operation::Complete => coordinator.complete_outbox(&claimed, NOW + 10).await,
            Operation::Reconcile => coordinator.reconcile_claims(NOW + 10).await.map(|_| ()),
            Operation::Recover => coordinator
                .recover_current_checkpoint("scope:e2e", "purpose:e2e", NOW + 10)
                .await
                .map(|_| ()),
            Operation::Release => {
                coordinator
                    .release_source_retention(checkpoint, NOW + 10)
                    .await
            }
            Operation::Install => coordinator
                .install_successor_manifest(&next_manifest, NOW + 10)
                .await
                .map(|_| ()),
            Operation::Publish => coordinator
                .publish_verified_checkpoint("second", &next_publication, NOW + 500, NOW + 10)
                .await
                .map(|_| ()),
        }
    });
    tokio::time::timeout(Duration::from_secs(5), read_completed.notified())
        .await
        .expect("preflight read");
    writer.commit().await.expect("commit replacement");
    let result = tokio::time::timeout(Duration::from_secs(5), task)
        .await
        .expect("operation completed")
        .expect("task");
    let mut observer = fixture.observer.acquire().await.expect("observer");
    assert_eq!(
        snapshot(&mut observer).await,
        expected,
        "{operation:?} mutated state after {replacement:?} replacement: {result:?}"
    );
    assert!(
        result.is_err(),
        "{operation:?} accepted stale {replacement:?}"
    );
}

macro_rules! race_test {
    ($name:ident, $operation:ident, $replacement:ident) => {
        #[tokio::test]
        async fn $name() {
            fence_race(Operation::$operation, Replacement::$replacement).await;
        }
    };
}
race_test!(fence_race_revoke_after_lease_replacement, Revoke, Lease);
race_test!(fence_race_claim_after_lease_replacement, Claim, Lease);
race_test!(fence_race_complete_after_lease_replacement, Complete, Lease);
race_test!(
    fence_race_reconcile_after_lease_replacement,
    Reconcile,
    Lease
);
race_test!(fence_race_recover_after_lease_replacement, Recover, Lease);
race_test!(fence_race_release_after_lease_replacement, Release, Lease);
race_test!(fence_race_install_after_lease_replacement, Install, Lease);
race_test!(fence_race_publish_after_lease_replacement, Publish, Lease);
race_test!(
    fence_race_revoke_after_manifest_replacement,
    Revoke,
    Manifest
);
race_test!(fence_race_claim_after_manifest_replacement, Claim, Manifest);
race_test!(
    fence_race_complete_after_manifest_replacement,
    Complete,
    Manifest
);
race_test!(
    fence_race_reconcile_after_manifest_replacement,
    Reconcile,
    Manifest
);
race_test!(
    fence_race_recover_after_manifest_replacement,
    Recover,
    Manifest
);
race_test!(
    fence_race_release_after_manifest_replacement,
    Release,
    Manifest
);
race_test!(
    fence_race_install_after_manifest_replacement,
    Install,
    Manifest
);
race_test!(
    fence_race_publish_after_manifest_replacement,
    Publish,
    Manifest
);

async fn assert_retention_rolled_back(pool: &SqlitePool) {
    let mut connection = pool.acquire().await.expect("reuse connection");
    let released: Option<i64> = sqlx::query_scalar(
        "SELECT released_at_unix_seconds FROM compaction_publication_admissions_v2",
    )
    .fetch_one(&mut *connection)
    .await
    .expect("retention state");
    assert_eq!(
        released, None,
        "a returned pool connection retained the abandoned write"
    );
    sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *connection)
        .await
        .expect("connection has no abandoned transaction");
    sqlx::query("ROLLBACK")
        .execute(&mut *connection)
        .await
        .expect("rollback probe");
}

#[tokio::test]
async fn cancelled_retention_write_rolls_back_before_pool_reuse() {
    let mut fixture = Fixture::new().await;
    fixture.settle_retention().await;
    fixture.coordinator.metadata = fixture.single_connection_pool();
    let (written_tx, written_rx) = oneshot::channel();
    let (resume_tx, resume_rx) = std::sync::mpsc::channel();
    let mut written_tx = Some(written_tx);
    // The admission table is WITHOUT ROWID, so observe its write through an
    // AFTER trigger on an ordinary rowid table within the same transaction.
    sqlx::raw_sql(
        "CREATE TABLE retention_write_probe (id INTEGER PRIMARY KEY, released_at INTEGER NOT NULL);
         CREATE TRIGGER observe_retention_write AFTER UPDATE OF released_at_unix_seconds
         ON compaction_publication_admissions_v2 WHEN NEW.released_at_unix_seconds IS NOT NULL
         BEGIN INSERT INTO retention_write_probe(released_at) VALUES (NEW.released_at_unix_seconds); END;"
    ).execute(&fixture.coordinator.metadata).await.expect("write observer fixture");
    let mut connection = fixture
        .coordinator
        .metadata
        .acquire()
        .await
        .expect("hook connection");
    connection
        .lock_handle()
        .await
        .expect("lock handle")
        .set_update_hook(move |change| {
            if change.table == "retention_write_probe"
                && let Some(written_tx) = written_tx.take()
            {
                let _ = written_tx.send(());
                let _ = resume_rx.recv_timeout(Duration::from_secs(5));
            }
        });
    drop(connection);
    let coordinator = fixture.coordinator.clone();
    let checkpoint = fixture.checkpoint;
    let task = tokio::spawn(async move {
        coordinator
            .release_source_retention(checkpoint, NOW + 10)
            .await
    });
    tokio::time::timeout(Duration::from_secs(5), written_rx)
        .await
        .expect("write barrier")
        .expect("write notification");
    task.abort();
    assert!(task.await.expect_err("cancelled task").is_cancelled());
    resume_tx.send(()).expect("release SQLite worker");
    assert_retention_rolled_back(&fixture.coordinator.metadata).await;
    let observed_writes: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM retention_write_probe")
        .fetch_one(&fixture.coordinator.metadata)
        .await
        .expect("observer rolled back");
    assert_eq!(
        observed_writes, 0,
        "the triggering write and its observer roll back together"
    );
}

#[tokio::test]
async fn failed_retention_commit_rolls_back_before_pool_reuse() {
    let mut fixture = Fixture::new().await;
    fixture.settle_retention().await;
    fixture.coordinator.metadata = fixture.single_connection_pool();
    sqlx::raw_sql(
        "CREATE TABLE commit_parent (id INTEGER PRIMARY KEY);
         CREATE TABLE commit_child (parent_id INTEGER REFERENCES commit_parent(id) DEFERRABLE INITIALLY DEFERRED);
         CREATE TRIGGER fail_retention_commit AFTER UPDATE OF released_at_unix_seconds
         ON compaction_publication_admissions_v2 WHEN NEW.released_at_unix_seconds IS NOT NULL
         BEGIN INSERT INTO commit_child(parent_id) VALUES (123); END;"
    ).execute(&fixture.coordinator.metadata).await.expect("deferred failure fixture");
    let result = fixture
        .coordinator
        .release_source_retention(fixture.checkpoint, NOW + 10)
        .await;
    assert!(
        result.is_err(),
        "deferred constraint must fail the actual COMMIT"
    );
    assert_retention_rolled_back(&fixture.coordinator.metadata).await;
}

#[tokio::test]
async fn replaced_manifest_cannot_extend_the_old_owner_lease() {
    let fixture = Fixture::new().await;
    let mut installer = fixture.coordinator.clone();
    installer
        .install_successor_manifest(&fixture.successor(/*different*/ false), NOW + 1)
        .await
        .expect("install successor");
    let before: (String, i64, i64) = sqlx::query_as(
        "SELECT lease_token_digest, lease_epoch, lease_expires_at_unix_seconds FROM compaction_owner_fence_v2 WHERE owner_id = ?"
    ).bind(fixture.coordinator.owner_id()).fetch_one(&fixture.observer).await.expect("lease before");
    let result = fixture.coordinator.renew_lease(NOW + 1_200, NOW + 2).await;
    let after: (String, i64, i64) = sqlx::query_as(
        "SELECT lease_token_digest, lease_epoch, lease_expires_at_unix_seconds FROM compaction_owner_fence_v2 WHERE owner_id = ?"
    ).bind(fixture.coordinator.owner_id()).fetch_one(&fixture.observer).await.expect("lease after");
    assert_eq!(after, before, "stale manifest must not change the lease");
    assert!(result.is_err(), "stale manifest must reject renewal");
}

#[tokio::test]
async fn committed_manifest_keeps_stale_snapshot_rejected_until_latest_chain_reopen() {
    let fixture = Fixture::new().await;
    let mut stale = crate::durable_v2::MemoryCheckpointCoordinatorV2::open_with_manifest_chain(
        &fixture.url,
        fixture.coordinator.owner_id(),
        fixture.trust.root.verifying_key().to_bytes(),
        std::slice::from_ref(&fixture.trust.manifest_bytes),
        "lease:old",
        /*lease_epoch*/ 1,
        NOW + 600,
        NOW,
    )
    .await
    .expect("open the public coordinator");
    let publication = sealed_publication(
        &fixture.trust,
        &["memory:a"],
        /*compact_generation*/ 1,
        /*checkpoint_generation*/ 1,
        /*predecessor*/ None,
        "first",
    );
    let checkpoint = publication.candidate().checkpoint();
    let scope = checkpoint.source_snapshot.vector.scope_id.as_str();
    let purpose = checkpoint.source_snapshot.vector.purpose_id.as_str();
    let successor = fixture.successor(/*different*/ false);
    let mut installer = stale.clone();
    let committed_digest = installer
        .install_successor_manifest(&successor, NOW + 1)
        .await
        .expect("commit the successor manifest");
    drop(installer);

    // Keep the old snapshot, as when a task is cancelled after the durable
    // commit but before the host publishes its newly built in-memory snapshot.
    let before = snapshot(&mut fixture.observer.acquire().await.expect("observer")).await;
    assert_ne!(stale.active_registry_digest(), committed_digest);
    assert!(matches!(
        stale.verify_integrity(NOW + 2).await,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Conflict(_)
        ))
    ));
    assert!(matches!(
        stale
            .recover_current_checkpoint(scope, purpose, NOW + 2)
            .await,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Conflict(_)
        ))
    ));
    assert!(matches!(
        stale.install_successor_manifest(&successor, NOW + 2).await,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Conflict(_)
        ))
    ));
    let after = snapshot(&mut fixture.observer.acquire().await.expect("observer")).await;
    assert_eq!(
        after, before,
        "the stale snapshot must not change durable state"
    );

    let reopened = crate::durable_v2::MemoryCheckpointCoordinatorV2::open_with_manifest_chain(
        &fixture.url,
        fixture.coordinator.owner_id(),
        fixture.trust.root.verifying_key().to_bytes(),
        &[fixture.trust.manifest_bytes.clone(), successor],
        "lease:old",
        /*lease_epoch*/ 1,
        NOW + 600,
        NOW + 2,
    )
    .await
    .expect("reopen with the committed manifest chain");
    assert_eq!(reopened.active_registry_digest(), committed_digest);
    reopened.verify_integrity(NOW + 2).await.expect("integrity");
    let selected = reopened
        .recover_current_checkpoint(scope, purpose, NOW + 2)
        .await
        .expect("recover the committed checkpoint")
        .expect("a checkpoint was published before rotation");
    assert_eq!(selected.checkpoint_digest(), fixture.checkpoint);
}

#[tokio::test]
async fn rejected_owner_open_cannot_install_a_successor_manifest() {
    let fixture = Fixture::new().await;
    let before = snapshot(&mut fixture.observer.acquire().await.expect("observer")).await;
    let chain = vec![
        fixture.trust.manifest_bytes.clone(),
        fixture.successor(/*different*/ false),
    ];
    let result = MemoryCheckpointCoordinatorV2::open_with_manifest_chain(
        &fixture.url,
        fixture.coordinator.owner_id(),
        fixture.trust.root.verifying_key().to_bytes(),
        &chain,
        "other-lease",
        /*lease_epoch*/ 2,
        NOW + 1_200,
        NOW + 1,
    )
    .await;
    assert!(result.is_err(), "a live owner must prevent another lease");
    let after = snapshot(&mut fixture.observer.acquire().await.expect("observer")).await;
    assert_eq!(
        after, before,
        "rejected lease acquisition must not activate a manifest"
    );
}

#[tokio::test]
async fn rejected_stale_open_cannot_extend_the_owner_lease() {
    let fixture = Fixture::new().await;
    let mut installer = fixture.coordinator.clone();
    installer
        .install_successor_manifest(&fixture.successor(/*different*/ false), NOW + 1)
        .await
        .expect("install successor");
    let before: i64 = sqlx::query_scalar(
        "SELECT lease_expires_at_unix_seconds FROM compaction_owner_fence_v2 WHERE owner_id = ?",
    )
    .bind(fixture.coordinator.owner_id())
    .fetch_one(&fixture.observer)
    .await
    .expect("lease before");
    let result = MemoryCheckpointCoordinatorV2::open_with_manifest_chain(
        &fixture.url,
        fixture.coordinator.owner_id(),
        fixture.trust.root.verifying_key().to_bytes(),
        std::slice::from_ref(&fixture.trust.manifest_bytes),
        "lease:old",
        /*lease_epoch*/ 1,
        NOW + 1_200,
        NOW + 2,
    )
    .await;
    let after: i64 = sqlx::query_scalar(
        "SELECT lease_expires_at_unix_seconds FROM compaction_owner_fence_v2 WHERE owner_id = ?",
    )
    .bind(fixture.coordinator.owner_id())
    .fetch_one(&fixture.observer)
    .await
    .expect("lease after");
    assert_eq!(
        after, before,
        "stale chain must roll back even a matching-token lease change"
    );
    assert!(result.is_err(), "opening an older manifest must fail");
}

#[tokio::test]
async fn rejected_publication_does_not_reserve_its_nonces() {
    let fixture = Fixture::new().await;
    let before = snapshot(&mut fixture.observer.acquire().await.expect("observer")).await;
    let publication = sealed_publication(
        &fixture.trust,
        &["memory:a", "memory:b"],
        /*compact_generation*/ 1,
        /*checkpoint_generation*/ 2,
        Some(fixture.checkpoint),
        "invalid-retention",
    );
    let result = fixture
        .coordinator
        .publish_verified_checkpoint("invalid-retention", &publication, NOW - 1, NOW)
        .await;
    assert!(
        result.is_err(),
        "retention must not precede publication acceptance"
    );
    let after = snapshot(&mut fixture.observer.acquire().await.expect("observer")).await;
    assert_eq!(
        after, before,
        "rejected input must not consume admission or nonce state"
    );
}

#[tokio::test]
async fn rejected_noncanonical_keys_leave_the_same_publication_retriable() {
    for key in [" key", "key ", "bad\0key"] {
        let fixture = Fixture::new().await;
        let publication = sealed_publication(
            &fixture.trust,
            &["memory:a", "memory:b"],
            /*compact_generation*/ 1,
            /*checkpoint_generation*/ 2,
            Some(fixture.checkpoint),
            "canonical-retry",
        );
        let before = snapshot(&mut fixture.observer.acquire().await.expect("observer")).await;
        let result = fixture
            .coordinator
            .publish_verified_checkpoint(key, &publication, NOW + 100, NOW)
            .await;
        assert!(result.is_err(), "noncanonical key must fail");
        let after = snapshot(&mut fixture.observer.acquire().await.expect("observer")).await;
        assert_eq!(
            after, before,
            "rejected key must not consume nonce or admission state"
        );
        fixture
            .coordinator
            .publish_verified_checkpoint("canonical-retry", &publication, NOW + 100, NOW)
            .await
            .expect("the same publication must remain retriable");
    }
}

#[tokio::test]
async fn expired_owner_epoch_cannot_be_revived_but_next_epoch_can_take_over() {
    let fixture = Fixture::new().await;
    let expired_at = NOW + 601;
    let result = MemoryCheckpointCoordinatorV2::open_with_manifest_chain(
        &fixture.url,
        fixture.coordinator.owner_id(),
        fixture.trust.root.verifying_key().to_bytes(),
        std::slice::from_ref(&fixture.trust.manifest_bytes),
        "lease:old",
        /*lease_epoch*/ 1,
        NOW + 1_200,
        expired_at,
    )
    .await;
    assert!(
        result.is_err(),
        "an expired epoch must not become live again"
    );
    let successor = MemoryCheckpointCoordinatorV2::open_with_manifest_chain(
        &fixture.url,
        fixture.coordinator.owner_id(),
        fixture.trust.root.verifying_key().to_bytes(),
        std::slice::from_ref(&fixture.trust.manifest_bytes),
        "lease:next",
        /*lease_epoch*/ 2,
        NOW + 1_200,
        expired_at,
    )
    .await
    .expect("next epoch takes over the expired owner");
    assert!(
        fixture
            .coordinator
            .verify_integrity(expired_at)
            .await
            .is_err(),
        "old clones remain fenced out"
    );
    let event = successor
        .claim_next_outbox(expired_at, "successor-claim")
        .await
        .expect("new epoch can claim")
        .expect("published event");
    successor
        .complete_outbox(&event, expired_at + 1)
        .await
        .expect("new epoch can complete");
}
