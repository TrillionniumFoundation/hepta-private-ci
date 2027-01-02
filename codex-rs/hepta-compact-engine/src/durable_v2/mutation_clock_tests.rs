//! Ordinary signed-publication and real SQLite writer-wait regressions.
//! Explicit fixture clocks do not claim a production time authority.

use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::task::Poll;

use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use codex_state::SqliteConfig;
use ed25519_dalek::Signer;
use sqlx::Row;
use sqlx::SqlitePool;
use sqlx::sqlite::SqlitePoolOptions;
use tempfile::TempDir;

use crate::durable_v2::CompactionCoordinatorErrorV2;
use crate::durable_v2::DurableCompactionError;
use crate::durable_v2::MemoryCheckpointCoordinatorV2;
use crate::durable_v2::VerifiedCompactionPublicationV1;
use crate::durable_v2::VerifiedCompactionTrustRegistryV1;
use crate::durable_v2::durable::ClaimOperationClockV3;
use crate::durable_v2::durable::DurableCompactionStoreV1;
use crate::durable_v2::durable::PublicationFenceV2;
use crate::durable_v2::product_e2e_tests::ProductTrustFixture;
use crate::durable_v2::product_e2e_tests::sealed_publication;

const NOW: u64 = 1_800_000_000;
const LEASE_EXPIRES: u64 = NOW + 60;
const OPERATION_KEY: &str = "operation:mutation-clock:first";

#[tokio::test]
async fn clocked_write_fence_rejects_each_exact_identity_component() {
    let fixture = Fixture::new(/*published*/ true).await;
    let before = fixture.image().await;
    let make_fence = || PublicationFenceV2 {
        root_key_digest: fixture.publication.root_key_digest(),
        manifest_digest: fixture.publication.registry_digest(),
        lease_token_digest: Digest32::of_bytes(b"lease:mutation-clock"),
        lease_epoch: 1,
        minimum_expiry_unix_seconds: LEASE_EXPIRES,
        now_unix_seconds: NOW,
    };
    let correct_owner = "agent:mutation-clock:owner";
    let mut positive = fixture
        .writer_pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("positive writer");
    let mut clock = ClaimOperationClockV3::authority(&fixture.clock);
    let temporal = super::verify_mutation_fence_with_clock(
        &mut positive,
        correct_owner,
        &make_fence(),
        &mut clock,
    )
    .await
    .expect("positive full-identity control");
    assert_eq!(
        temporal
            .sample_seconds(&mut clock)
            .expect("positive sample"),
        NOW
    );
    positive
        .rollback()
        .await
        .expect("read-only positive transaction");

    for field in [
        "owner",
        "root",
        "manifest",
        "token",
        "epoch",
        "minimum_expiry",
    ] {
        let mut fence = make_fence();
        let mut owner = correct_owner;
        match field {
            "owner" => owner = "agent:mutation-clock:other-owner",
            "root" => fence.root_key_digest = Digest32::of_bytes(b"different root"),
            "manifest" => fence.manifest_digest = Digest32::of_bytes(b"different manifest"),
            "token" => fence.lease_token_digest = Digest32::of_bytes(b"different lease token"),
            "epoch" => fence.lease_epoch = 2,
            "minimum_expiry" => fence.minimum_expiry_unix_seconds = LEASE_EXPIRES + 1,
            _ => unreachable!(),
        }
        let mut transaction = fixture
            .writer_pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .expect("negative writer");
        let mut clock = ClaimOperationClockV3::authority(&fixture.clock);
        let rejected =
            super::verify_mutation_fence_with_clock(&mut transaction, owner, &fence, &mut clock)
                .await;
        assert!(
            matches!(rejected, Err(DurableCompactionError::Conflict(reason))
            if reason == "durable operation lost its owner lease or active manifest"),
            "{field} must be part of the actual transaction fence"
        );
        transaction
            .rollback()
            .await
            .expect("rollback rejected identity");
        assert_eq!(
            fixture.image().await,
            before,
            "{field} rejection must preserve durable facts"
        );
    }
}

struct FixtureClock {
    milliseconds: Arc<AtomicU64>,
    samples: AtomicUsize,
}

impl FixtureClock {
    fn new() -> Self {
        Self {
            milliseconds: Arc::new(AtomicU64::new(NOW * 1_000 + 500)),
            samples: AtomicUsize::new(0),
        }
    }

    fn set(&self, milliseconds: u64) {
        self.milliseconds.store(milliseconds, Ordering::SeqCst);
    }
}

impl AuthorityClock for FixtureClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        self.samples.fetch_add(1, Ordering::SeqCst);
        Ok(self.milliseconds.load(Ordering::SeqCst))
    }
}

struct Fixture {
    _directory: TempDir,
    url: String,
    trust: ProductTrustFixture,
    coordinator: MemoryCheckpointCoordinatorV2,
    publication: VerifiedCompactionPublicationV1,
    observer: SqlitePool,
    writer_pool: SqlitePool,
    clock: FixtureClock,
}

impl Fixture {
    async fn new(published: bool) -> Self {
        let directory = TempDir::new().expect("private mutation fixture directory");
        let owner = StableId::new("agent:mutation-clock:owner").expect("owner id");
        let trust = ProductTrustFixture::new(&owner);
        let path = directory.path().join("mutation-clock.db");
        let url = format!("sqlite://{}", path.display());
        let coordinator = MemoryCheckpointCoordinatorV2::open(
            &url,
            owner.as_str(),
            trust.root.verifying_key().to_bytes(),
            &trust.manifest_bytes,
            "lease:mutation-clock",
            /*lease_epoch*/ 1,
            LEASE_EXPIRES,
            NOW,
        )
        .await
        .expect("open real durable owner");
        let publication = sealed_publication(
            &trust,
            &["memory:mutation-clock:a"],
            /*compact_generation*/ 1,
            /*checkpoint_generation*/ 1,
            None,
            "mutation-clock-first",
        );
        if published {
            coordinator
                .publish_verified_checkpoint(OPERATION_KEY, &publication, NOW + 5, NOW)
                .await
                .expect("original compatibility publication");
        }
        let config = SqliteConfig::new_for_testing(
            directory
                .path()
                .try_into()
                .expect("absolute private directory"),
        );
        let observer = config
            .open_read_only_pool(&path)
            .await
            .expect("read-only observer");
        let writer_pool = config
            .open_durable_evidence_pool(&path)
            .await
            .expect("independent FULL writer pool");
        Self {
            _directory: directory,
            url,
            trust,
            coordinator,
            publication,
            observer,
            writer_pool,
            clock: FixtureClock::new(),
        }
    }

    fn checkpoint(&self) -> Digest32 {
        self.publication.candidate().checkpoint().checkpoint_digest
    }

    async fn settle_for_release(&self) {
        self.coordinator
            .revoke_checkpoint(
                self.checkpoint(),
                Digest32::of_bytes(b"original reason"),
                NOW + 1,
            )
            .await
            .expect("original revocation");
        while let Some(event) = self
            .coordinator
            .claim_next_outbox(NOW + 2, "original-settlement")
            .await
            .expect("original compatibility claim")
        {
            self.coordinator
                .complete_outbox(&event, NOW + 3)
                .await
                .expect("exact settlement");
        }
        self.clock.set((NOW + 10) * 1_000 + 500);
    }

    async fn execute(
        &self,
        operation: Operation,
        clock: &dyn AuthorityClock,
    ) -> Result<(), CompactionCoordinatorErrorV2> {
        match operation {
            Operation::Publish => self
                .coordinator
                .publish_verified_checkpoint_with_clock(
                    OPERATION_KEY,
                    &self.publication,
                    NOW + 5,
                    clock,
                )
                .await
                .map(|_| ()),
            Operation::Revoke => self
                .coordinator
                .revoke_checkpoint_with_clock(
                    self.checkpoint(),
                    Digest32::of_bytes(b"clocked reason"),
                    NOW + 1,
                    clock,
                )
                .await
                .map(|_| ()),
            Operation::Release => {
                self.coordinator
                    .release_source_retention_with_clock(self.checkpoint(), clock)
                    .await
            }
        }
    }

    async fn image(&self) -> Image {
        let rows = sqlx::query(
            "SELECT owner_id, idempotency_key, request_digest, archive_digest,
                    checkpoint_digest, root_key_digest, manifest_digest,
                    publication_digest, state, retain_source_until_unix_seconds,
                    reserved_at_unix_seconds, committed_at_unix_seconds,
                    released_at_unix_seconds
             FROM compaction_publication_admissions_v2 ORDER BY owner_id, idempotency_key",
        )
        .fetch_all(&self.observer)
        .await
        .expect("admission image");
        let admissions = rows
            .into_iter()
            .map(|row| AdmissionImage {
                owner: row.try_get("owner_id").expect("owner"),
                key: row.try_get("idempotency_key").expect("key"),
                request: row.try_get("request_digest").expect("request"),
                archive: row.try_get("archive_digest").expect("archive"),
                checkpoint: row.try_get("checkpoint_digest").expect("checkpoint"),
                root: row.try_get("root_key_digest").expect("root"),
                manifest: row.try_get("manifest_digest").expect("manifest"),
                publication: row.try_get("publication_digest").expect("publication"),
                state: row.try_get("state").expect("state"),
                retention: row
                    .try_get("retain_source_until_unix_seconds")
                    .expect("retention"),
                reserved: row.try_get("reserved_at_unix_seconds").expect("reserved"),
                committed: row.try_get("committed_at_unix_seconds").expect("committed"),
                released: row.try_get("released_at_unix_seconds").expect("released"),
            })
            .collect();
        Image {
            admissions,
            revocations: sqlx::query_as(
                "SELECT owner_id, checkpoint_digest, revocation_digest, reason_digest, revoked_at_unix_seconds
                 FROM compaction_checkpoint_revocations ORDER BY owner_id, checkpoint_digest",
            ).fetch_all(&self.observer).await.expect("revocation image"),
            outbox: sqlx::query_as(
                "SELECT event_id, publication_digest, event_kind, payload, state, attempt_count, claim_token
                 FROM compaction_outbox ORDER BY owner_id, event_id",
            ).fetch_all(&self.observer).await.expect("outbox image"),
            nonces: sqlx::query_as(
                "SELECT role, key_id, trust_epoch, nonce_digest, request_digest, idempotency_key, reserved_at_unix_seconds
                 FROM compaction_nonce_reservations_v2 ORDER BY owner_id, role, key_id, trust_epoch, nonce_digest",
            ).fetch_all(&self.observer).await.expect("nonce image"),
            checkpoints: sqlx::query_scalar("SELECT COUNT(*) FROM compaction_checkpoints")
                .fetch_one(&self.observer).await.expect("checkpoint count"),
            candidates: sqlx::query_scalar("SELECT COUNT(*) FROM compaction_candidates")
                .fetch_one(&self.observer).await.expect("candidate count"),
        }
    }
}

#[derive(Debug, Eq, PartialEq)]
struct AdmissionImage {
    owner: String,
    key: String,
    request: String,
    archive: String,
    checkpoint: String,
    root: String,
    manifest: String,
    publication: Option<String>,
    state: String,
    retention: i64,
    reserved: i64,
    committed: Option<i64>,
    released: Option<i64>,
}

type OutboxImage = (String, String, String, Vec<u8>, String, i64, Option<String>);

#[derive(Debug, Eq, PartialEq)]
struct Image {
    admissions: Vec<AdmissionImage>,
    revocations: Vec<(String, String, String, String, i64)>,
    outbox: Vec<OutboxImage>,
    nonces: Vec<(String, String, i64, String, String, String, i64)>,
    checkpoints: i64,
    candidates: i64,
}

#[derive(Clone, Copy, Debug)]
enum Operation {
    Publish,
    Revoke,
    Release,
}

#[tokio::test]
async fn clocked_publication_replay_preserves_all_original_admission_fields() {
    let fixture = Fixture::new(/*published*/ false).await;
    let first = fixture
        .coordinator
        .publish_verified_checkpoint_with_clock(
            OPERATION_KEY,
            &fixture.publication,
            NOW + 5,
            &fixture.clock,
        )
        .await
        .expect("first clocked publication");
    let before = fixture.image().await;
    assert_eq!(before.admissions.len(), 1);
    assert_eq!(before.admissions[0].committed, Some(NOW as i64));
    fixture.clock.set((NOW + 1) * 1_000 + 500);
    let repeated = fixture
        .coordinator
        .publish_verified_checkpoint_with_clock(
            OPERATION_KEY,
            &fixture.publication,
            NOW + 5,
            &fixture.clock,
        )
        .await
        .expect("exact original-key replay");
    assert_eq!(first.checkpoint_digest, repeated.checkpoint_digest);
    assert_eq!(first.publication_digest, repeated.publication_digest);
    assert_eq!(first.outbox_event_id, repeated.outbox_event_id);
    assert_eq!(fixture.image().await, before);
}

#[tokio::test]
async fn clocked_revocation_preserves_original_event_time_and_rejects_drift() {
    let fixture = Fixture::new(/*published*/ true).await;
    let reason = Digest32::of_bytes(b"immutable reason");
    fixture.clock.set((NOW + 2) * 1_000);
    let first = fixture
        .coordinator
        .revoke_checkpoint_with_clock(fixture.checkpoint(), reason, NOW + 1, &fixture.clock)
        .await
        .expect("clocked revocation");
    let before = fixture.image().await;
    assert_eq!(before.revocations.len(), 1);
    assert_eq!(before.revocations[0].4, (NOW + 1) as i64);
    fixture.clock.set((NOW + 3) * 1_000);
    let repeated = fixture
        .coordinator
        .revoke_checkpoint_with_clock(fixture.checkpoint(), reason, NOW + 1, &fixture.clock)
        .await
        .expect("same immutable revocation");
    assert_eq!(repeated, first);
    assert_eq!(fixture.image().await, before);
    let drift = fixture
        .coordinator
        .revoke_checkpoint_with_clock(fixture.checkpoint(), reason, NOW + 2, &fixture.clock)
        .await;
    assert!(matches!(
        drift,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Conflict(_)
        ))
    ));
    assert_eq!(fixture.image().await, before);
}

#[tokio::test]
async fn clocked_retention_release_preserves_known_terminal_timestamp() {
    let fixture = Fixture::new(/*published*/ true).await;
    fixture.settle_for_release().await;
    fixture
        .execute(Operation::Release, &fixture.clock)
        .await
        .expect("clocked retention release");
    let before = fixture.image().await;
    assert_eq!(before.admissions[0].released, Some((NOW + 10) as i64));
    fixture.clock.set((NOW + 11) * 1_000);
    fixture
        .execute(Operation::Release, &fixture.clock)
        .await
        .expect("known release replay");
    assert_eq!(fixture.image().await, before);
}

async fn writer_wait_boundary(operation: Operation, rollback: bool) {
    let fixture = Fixture::new(!matches!(operation, Operation::Publish)).await;
    if matches!(operation, Operation::Release) {
        fixture.settle_for_release().await;
    }
    let before = fixture.image().await;
    let mut writer = fixture
        .writer_pool
        .acquire()
        .await
        .expect("independent FULL writer");
    sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *writer)
        .await
        .expect("hold real writer lock");
    let baseline = fixture.clock.samples.load(Ordering::SeqCst);
    let original_milliseconds = fixture.clock.milliseconds.load(Ordering::SeqCst);
    let mut mutation = Box::pin(fixture.execute(operation, &fixture.clock));
    observe_first_writer_wait(mutation.as_mut(), &fixture.clock, baseline).await;

    if rollback {
        fixture.clock.set(original_milliseconds - 1);
        assert_eq!(
            (original_milliseconds - 1) / 1_000,
            original_milliseconds / 1_000
        );
    } else {
        fixture.clock.set(LEASE_EXPIRES * 1_000);
    }
    sqlx::query("ROLLBACK")
        .execute(&mut *writer)
        .await
        .expect("release writer after boundary");
    let result = mutation.await;
    if rollback {
        assert!(matches!(
            result,
            Err(CompactionCoordinatorErrorV2::Durable(
                DurableCompactionError::ClockRollback
            ))
        ));
    } else {
        assert!(matches!(
            result,
            Err(CompactionCoordinatorErrorV2::Durable(
                DurableCompactionError::Conflict(_)
            ))
        ));
    }
    assert!(fixture.clock.samples.load(Ordering::SeqCst) > baseline + 3);
    assert_eq!(
        fixture.image().await,
        before,
        "{operation:?} changed durable facts after boundary"
    );
}

async fn observe_first_writer_wait(
    mut mutation: Pin<&mut impl Future>,
    clock: &FixtureClock,
    baseline: usize,
) {
    // Follow the full public call, including its initial manifest read. The
    // facade samples once; verify_fence samples before and after its awaited
    // read. Exactly three samples therefore reach the first write-transaction
    // wait. A fourth sample can only follow the actual BEGIN IMMEDIATE await.
    std::future::poll_fn(|context| {
        assert!(matches!(mutation.as_mut().poll(context), Poll::Pending));
        let observed = clock.samples.load(Ordering::SeqCst);
        assert!(observed >= baseline && observed <= baseline + 3);
        if observed == baseline + 3 {
            Poll::Ready(())
        } else {
            Poll::Pending
        }
    })
    .await;
    std::future::poll_fn(|context| {
        assert!(matches!(mutation.as_mut().poll(context), Poll::Pending));
        assert_eq!(clock.samples.load(Ordering::SeqCst), baseline + 3);
        Poll::Ready(())
    })
    .await;
    tokio::task::yield_now().await;
    std::future::poll_fn(|context| {
        assert!(matches!(mutation.as_mut().poll(context), Poll::Pending));
        assert_eq!(clock.samples.load(Ordering::SeqCst), baseline + 3);
        Poll::Ready(())
    })
    .await;
}

#[tokio::test]
async fn publication_rejects_lease_equality_after_real_writer_wait() {
    writer_wait_boundary(Operation::Publish, /*rollback*/ false).await;
}

#[tokio::test]
async fn revocation_rejects_lease_equality_after_real_writer_wait() {
    writer_wait_boundary(Operation::Revoke, /*rollback*/ false).await;
}

#[tokio::test]
async fn retention_release_rejects_lease_equality_after_real_writer_wait() {
    writer_wait_boundary(Operation::Release, /*rollback*/ false).await;
}

#[tokio::test]
async fn publication_rejects_same_second_rollback_after_real_writer_wait() {
    writer_wait_boundary(Operation::Publish, /*rollback*/ true).await;
}

#[tokio::test]
async fn revocation_rejects_same_second_rollback_after_real_writer_wait() {
    writer_wait_boundary(Operation::Revoke, /*rollback*/ true).await;
}

#[tokio::test]
async fn retention_release_rejects_same_second_rollback_after_real_writer_wait() {
    writer_wait_boundary(Operation::Release, /*rollback*/ true).await;
}

#[tokio::test]
async fn unavailable_mutation_clock_does_not_grant_any_write() {
    struct Unavailable;
    impl AuthorityClock for Unavailable {
        fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
            Err(AuthorityTrustError::Unavailable)
        }
    }
    for operation in [Operation::Publish, Operation::Revoke, Operation::Release] {
        let fixture = Fixture::new(!matches!(operation, Operation::Publish)).await;
        if matches!(operation, Operation::Release) {
            fixture.settle_for_release().await;
        }
        let before = fixture.image().await;
        let result = fixture.execute(operation, &Unavailable).await;
        assert!(matches!(
            result,
            Err(CompactionCoordinatorErrorV2::Durable(
                DurableCompactionError::ClockUnavailable
            ))
        ));
        assert_eq!(fixture.image().await, before);
    }
}

async fn precommit_boundary(rollback: bool) {
    let fixture = Fixture::new(/*published*/ true).await;
    let before = fixture.image().await;
    let mut store = DurableCompactionStoreV1::open(&fixture.url, fixture.coordinator.owner_id())
        .await
        .expect("same real durable store");
    store.pool = SqliteConfig::open_existing_lazy_durable_evidence_url(
        &fixture.url,
        SqlitePoolOptions::new().max_connections(1),
    )
    .expect("single real writer connection for the ordinary update hook");
    sqlx::raw_sql(
        "CREATE TABLE mutation_write_probe (id INTEGER PRIMARY KEY, checkpoint_digest TEXT NOT NULL);
         CREATE TRIGGER observe_mutation_write AFTER INSERT ON compaction_checkpoint_revocations
         BEGIN INSERT INTO mutation_write_probe(checkpoint_digest) VALUES (NEW.checkpoint_digest); END;",
    ).execute(&store.pool).await.expect("real transactional write observer");
    let observed = Arc::new(AtomicUsize::new(0));
    let hook_observed = Arc::clone(&observed);
    let milliseconds = Arc::clone(&fixture.clock.milliseconds);
    let target = if rollback {
        NOW * 1_000 + 499
    } else {
        LEASE_EXPIRES * 1_000
    };
    let mut connection = store
        .pool
        .acquire()
        .await
        .expect("actual hooked connection");
    connection
        .lock_handle()
        .await
        .expect("SQLite hook handle")
        .set_update_hook(move |change| {
            if change.table == "mutation_write_probe" {
                hook_observed.fetch_add(1, Ordering::SeqCst);
                milliseconds.store(target, Ordering::SeqCst);
            }
        });
    drop(connection);
    let fence = PublicationFenceV2 {
        root_key_digest: fixture.publication.root_key_digest(),
        manifest_digest: fixture.publication.registry_digest(),
        lease_token_digest: Digest32::of_bytes(b"lease:mutation-clock"),
        lease_epoch: 1,
        minimum_expiry_unix_seconds: LEASE_EXPIRES,
        now_unix_seconds: NOW,
    };
    let mut clock = ClaimOperationClockV3::authority(&fixture.clock);
    clock
        .sample_seconds()
        .expect("initial full-millisecond observation");
    let result = store
        .revoke_checkpoint_with_clock(
            fixture.checkpoint(),
            Digest32::of_bytes(b"precommit reason"),
            NOW + 1,
            &fence,
            &mut clock,
            |_| Ok::<(), DurableCompactionError>(()),
        )
        .await;
    assert_eq!(
        observed.load(Ordering::SeqCst),
        1,
        "the original revocation write really executed before the boundary"
    );
    if rollback {
        assert!(matches!(result, Err(DurableCompactionError::ClockRollback)));
    } else {
        assert!(matches!(result, Err(DurableCompactionError::Conflict(_))));
    }
    let probes: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM mutation_write_probe")
        .fetch_one(&store.pool)
        .await
        .expect("writer connection reused after rollback");
    assert_eq!(
        probes, 0,
        "the triggering write and its observer roll back together"
    );
    assert_eq!(fixture.image().await, before);
}

#[tokio::test]
async fn exact_expiry_after_a_real_revocation_write_rolls_back_before_commit() {
    precommit_boundary(/*rollback*/ false).await;
}

#[tokio::test]
async fn same_second_rollback_after_a_real_revocation_write_rolls_back_before_commit() {
    precommit_boundary(/*rollback*/ true).await;
}

async fn manifest_wait_boundary(operation: Operation) {
    let fixture = Fixture::new(!matches!(operation, Operation::Publish)).await;
    if matches!(operation, Operation::Release) {
        fixture.settle_for_release().await;
    }
    fixture.clock.set((NOW + 10) * 1_000 + 500);
    let before = fixture.image().await;
    let mut successor = fixture.trust.registry.manifest().clone();
    successor.sequence = 2;
    successor.predecessor_manifest_digest = Some(fixture.trust.registry.manifest_digest());
    successor.signature = fixture
        .trust
        .root
        .sign(&successor.signing_bytes().expect("successor signing bytes"))
        .to_bytes();
    let bytes = successor.encode().expect("signed successor");
    let verified = VerifiedCompactionTrustRegistryV1::verify(
        fixture.trust.root.verifying_key().to_bytes(),
        &bytes,
    )
    .expect("genuine root-signed successor");
    verified
        .validate_successor_of(&fixture.trust.registry)
        .expect("exact predecessor");
    let mut writer = fixture
        .writer_pool
        .acquire()
        .await
        .expect("independent FULL writer");
    sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *writer)
        .await
        .expect("hold real writer lock");
    sqlx::query(
        "INSERT INTO compaction_manifest_log_v2
         (owner_id, manifest_digest, sequence, predecessor_manifest_digest, root_key_digest, manifest_bytes, activated_at_unix_seconds)
         VALUES (?, ?, 2, ?, ?, ?, ?)",
    ).bind(fixture.coordinator.owner_id())
        .bind(verified.manifest_digest().to_string())
        .bind(fixture.trust.registry.manifest_digest().to_string())
        .bind(verified.root_key_digest().to_string())
        .bind(&bytes).bind((NOW + 1) as i64)
        .execute(&mut *writer).await.expect("immutable signed manifest log");
    let changed = sqlx::query(
        "UPDATE active_compaction_manifest_v2 SET manifest_digest = ?, sequence = 2, updated_at_unix_seconds = ?
         WHERE owner_id = ? AND manifest_digest = ? AND sequence = 1",
    ).bind(verified.manifest_digest().to_string()).bind((NOW + 1) as i64)
        .bind(fixture.coordinator.owner_id()).bind(fixture.trust.registry.manifest_digest().to_string())
        .execute(&mut *writer).await.expect("exact successor activation");
    assert_eq!(changed.rows_affected(), 1);
    let baseline = fixture.clock.samples.load(Ordering::SeqCst);
    let mut mutation = Box::pin(fixture.execute(operation, &fixture.clock));
    observe_first_writer_wait(mutation.as_mut(), &fixture.clock, baseline).await;
    // The original preflight read the old committed manifest. Only the exact
    // identity selected after this real write-lock wait can see the successor.
    sqlx::query("COMMIT")
        .execute(&mut *writer)
        .await
        .expect("publish successor after preflight");
    let result = mutation.await;
    assert!(matches!(
        result,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Conflict(_)
        ))
    ));
    assert_eq!(fixture.image().await, before);
    let active: String = sqlx::query_scalar(
        "SELECT manifest_digest FROM active_compaction_manifest_v2 WHERE owner_id = ?",
    )
    .bind(fixture.coordinator.owner_id())
    .fetch_one(&fixture.observer)
    .await
    .expect("active successor");
    assert_eq!(active, verified.manifest_digest().to_string());
}

#[tokio::test]
async fn publication_rechecks_exact_manifest_after_real_writer_wait() {
    manifest_wait_boundary(Operation::Publish).await;
}

#[tokio::test]
async fn revocation_rechecks_exact_manifest_after_real_writer_wait() {
    manifest_wait_boundary(Operation::Revoke).await;
}

#[tokio::test]
async fn retention_release_rechecks_exact_manifest_after_real_writer_wait() {
    manifest_wait_boundary(Operation::Release).await;
}

#[path = "terminal_replay_tests.rs"]
mod terminal_replay;
