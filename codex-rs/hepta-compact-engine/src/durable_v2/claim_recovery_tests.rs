//! Normal private-database regressions, using the current signed owner API.
//! These do not execute the original bootstrap or mutation drivers.

use std::future::Future;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::task::Poll;

use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use tempfile::TempDir;

use super::ClaimOperationClockV3;
use super::CompactionOutboxClaimRequestV3;
use super::DurableCompactionError;
use super::DurableCompactionOutboxClaimV2;
use super::DurableCompactionStoreV1;
use crate::durable_v2::MemoryCheckpointCoordinatorV2;
use crate::durable_v2::product_e2e_tests::ProductTrustFixture;
use crate::durable_v2::product_e2e_tests::sealed_publication;

const NOW: u64 = 1_800_000_000;
const OWNER_EXPIRES: u64 = NOW + 5_000;

struct FixtureClock {
    milliseconds: AtomicU64,
    samples: AtomicUsize,
}

impl FixtureClock {
    fn new(milliseconds: u64) -> Self {
        Self {
            milliseconds: AtomicU64::new(milliseconds),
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

type EventImage = (
    String,
    String,
    String,
    Vec<u8>,
    String,
    String,
    i64,
    Option<String>,
    i64,
    i64,
    Option<i64>,
    i64,
);
type LeaseImage = (String, String, i64, i64, i64, Option<i64>, String);

struct Fixture {
    _directory: TempDir,
    url: String,
    trust: ProductTrustFixture,
    coordinator: MemoryCheckpointCoordinatorV2,
    store: DurableCompactionStoreV1,
    clock: FixtureClock,
    event_ids: Vec<Digest32>,
}

impl Fixture {
    async fn new(count: usize) -> Self {
        assert!((1..=3).contains(&count));
        let directory = TempDir::new().expect("private temporary database");
        let url = format!("sqlite://{}", directory.path().join("claims.db").display());
        let owner = StableId::new("agent:claims:owner").expect("owner");
        let trust = ProductTrustFixture::new(&owner);
        let coordinator = MemoryCheckpointCoordinatorV2::open(
            &url,
            owner.as_str(),
            trust.root.verifying_key().to_bytes(),
            &trust.manifest_bytes,
            "lease:claims",
            /*lease_epoch*/ 1,
            OWNER_EXPIRES,
            NOW,
        )
        .await
        .expect("open signed owner");
        let mut predecessor = None;
        let mut event_ids = Vec::new();
        let records: [&[&str]; 3] = [
            &["memory:claim:a"],
            &["memory:claim:a", "memory:claim:b"],
            &["memory:claim:a", "memory:claim:b", "memory:claim:c"],
        ];
        for (index, records) in records.into_iter().take(count).enumerate() {
            let publication = sealed_publication(
                &trust,
                records,
                /*compact_generation*/ 1,
                u64::try_from(index + 1).expect("bounded generation"),
                predecessor,
                &format!("claim-publication-{index}"),
            );
            let receipt = coordinator
                .publish_verified_checkpoint(
                    &format!("operation:claims:{index}"),
                    &publication,
                    NOW + 1_000,
                    NOW,
                )
                .await
                .expect("publish signed current checkpoint");
            predecessor = Some(receipt.checkpoint_digest);
            event_ids.push(receipt.outbox_event_id);
        }
        let store = DurableCompactionStoreV1::open(&url, owner.as_str())
            .await
            .expect("observe owner");
        Self {
            _directory: directory,
            url,
            trust,
            coordinator,
            store,
            clock: FixtureClock::new(NOW * 1_000 + 500),
            event_ids,
        }
    }

    async fn claim(
        &self,
        worker: &str,
        token: &str,
        deadline: u64,
    ) -> DurableCompactionOutboxClaimV2 {
        self.coordinator
            .claim_next_outbox_for_worker(
                CompactionOutboxClaimRequestV3 {
                    worker_id: worker,
                    claim_token: token,
                    claim_deadline_unix_seconds: deadline,
                },
                &self.clock,
            )
            .await
            .expect("claim")
            .expect("pending event")
    }

    async fn snapshot(&self, event_id: Digest32) -> (EventImage, Option<LeaseImage>) {
        let event = sqlx::query_as(
            "SELECT event_id, publication_digest, event_kind, payload, payload_digest,
                    state, attempt_count, claim_token, next_attempt_at_unix_seconds,
                    created_at_unix_seconds, delivered_at_unix_seconds, claim_protocol_version
             FROM compaction_outbox WHERE owner_id = ? AND event_id = ?",
        )
        .bind(self.coordinator.owner_id())
        .bind(event_id.to_string())
        .fetch_one(&self.store.pool)
        .await
        .expect("event snapshot");
        let lease = sqlx::query_as(
            "SELECT worker_id, claim_token_digest, lease_epoch, claim_deadline_unix_seconds,
                    claimed_at_unix_seconds, completed_at_unix_seconds, state
             FROM compaction_outbox_claim_leases_v3 WHERE owner_id = ? AND event_id = ?",
        )
        .bind(self.coordinator.owner_id())
        .bind(event_id.to_string())
        .fetch_optional(&self.store.pool)
        .await
        .expect("lease snapshot");
        (event, lease)
    }

    async fn reopen(&self) -> MemoryCheckpointCoordinatorV2 {
        MemoryCheckpointCoordinatorV2::open(
            &self.url,
            self.coordinator.owner_id(),
            self.trust.root.verifying_key().to_bytes(),
            &self.trust.manifest_bytes,
            "lease:claims",
            /*lease_epoch*/ 1,
            OWNER_EXPIRES,
            NOW,
        )
        .await
        .expect("reopen same owner and exact signed chain")
    }
}

#[tokio::test]
async fn new_compatibility_claim_preserves_original_300_second_boundary() {
    let fixture = Fixture::new(/*count*/ 1).await;
    let event = fixture
        .coordinator
        .claim_next_outbox(NOW, "legacy-claim")
        .await
        .expect("new compatibility claim")
        .expect("event");
    let initial = fixture.snapshot(event.event_id).await;
    let lease = initial.1.as_ref().expect("new claim has a lease");
    assert_eq!(lease.0, "legacy-product-worker");
    assert_eq!(lease.3, i64::try_from(NOW + 300).expect("deadline"));
    assert_eq!(initial.0.11, 3);
    assert_eq!(
        fixture
            .coordinator
            .reconcile_claims(NOW + 299)
            .await
            .expect("unexpired"),
        0
    );
    assert_eq!(fixture.snapshot(event.event_id).await, initial);
    assert!(
        fixture
            .coordinator
            .complete_outbox(&event, NOW + 300)
            .await
            .is_err()
    );
    assert_eq!(fixture.snapshot(event.event_id).await, initial);
    assert_eq!(
        fixture
            .coordinator
            .reconcile_claims(NOW + 300)
            .await
            .expect("expiry"),
        1
    );
    assert_eq!(
        fixture
            .coordinator
            .reconcile_claims(NOW + 300)
            .await
            .expect("repeat"),
        0
    );
    let reclaimed = fixture
        .coordinator
        .claim_next_outbox(NOW + 300, "legacy-reclaimed")
        .await
        .expect("reclaim")
        .expect("event");
    assert_eq!(reclaimed.event_id, event.event_id);
    assert_eq!(reclaimed.attempt_count, 2);
}

#[tokio::test]
async fn worker_claim_reopens_and_completes_once_without_rewriting_delivery_time() {
    let fixture = Fixture::new(/*count*/ 1).await;
    let claim = fixture.claim("worker:one", "token:one", NOW + 60).await;
    let before = fixture.snapshot(claim.event().event_id).await;
    let reopened = fixture.reopen().await;
    assert_eq!(
        reopened
            .reconcile_claims(NOW + 1)
            .await
            .expect("live lease preserved"),
        0
    );
    let recovered = reopened
        .recover_current_checkpoint("scope:e2e", "purpose:e2e", NOW + 1)
        .await
        .expect("normal existing recovery");
    assert!(recovered.is_some());
    assert_eq!(fixture.snapshot(claim.event().event_id).await, before);
    fixture.clock.set((NOW + 2) * 1_000);
    reopened
        .complete_outbox_claim(&claim, &fixture.clock)
        .await
        .expect("complete exact claim");
    let delivered = fixture.snapshot(claim.event().event_id).await;
    assert_eq!(delivered.0.5, "delivered");
    assert_eq!(
        delivered.0.10,
        Some(i64::try_from(NOW + 2).expect("delivery"))
    );
    assert_eq!(delivered.1.as_ref().expect("lease").6, "completed");
    fixture.clock.set((NOW + 3) * 1_000);
    assert!(
        reopened
            .complete_outbox_claim(&claim, &fixture.clock)
            .await
            .is_err()
    );
    assert_eq!(fixture.snapshot(claim.event().event_id).await, delivered);
}

#[tokio::test]
async fn full_event_worker_epoch_and_owner_mismatches_cannot_complete_a_claim() {
    let fixture = Fixture::new(/*count*/ 1).await;
    let claim = fixture.claim("worker:one", "token:one", NOW + 60).await;
    let before = fixture.snapshot(claim.event().event_id).await;
    let mut changed = Vec::new();
    let mut value = claim.clone();
    value.owner_id.push_str("-other");
    changed.push(value);
    let mut value = claim.clone();
    value.worker_id.push_str("-other");
    changed.push(value);
    let mut value = claim.clone();
    value.lease_epoch += 1;
    changed.push(value);
    let mut value = claim.clone();
    value.claim_deadline_unix_seconds += 1;
    changed.push(value);
    let mut value = claim.clone();
    value.claimed_at_unix_seconds += 1;
    changed.push(value);
    let mut value = claim.clone();
    value.event.event_id = Digest32::of_bytes(b"other-event");
    changed.push(value);
    let mut value = claim.clone();
    value.event.event_kind = "checkpoint-revoked".to_owned();
    changed.push(value);
    let mut value = claim.clone();
    value.event.payload.push(0);
    changed.push(value);
    let mut value = claim.clone();
    value.event.publication_digest = Digest32::of_bytes(b"other");
    changed.push(value);
    let mut value = claim.clone();
    value.event.attempt_count += 1;
    changed.push(value);
    let mut value = claim.clone();
    value.event.claim_token.push_str("-other");
    changed.push(value);
    for value in changed {
        assert!(
            fixture
                .coordinator
                .complete_outbox_claim(&value, &fixture.clock)
                .await
                .is_err()
        );
        assert_eq!(fixture.snapshot(claim.event().event_id).await, before);
    }
    // A read-only event cloned from a non-legacy worker does not acquire the
    // compatibility worker's authority.
    assert!(
        fixture
            .coordinator
            .complete_outbox(claim.event(), NOW)
            .await
            .is_err()
    );
    assert_eq!(fixture.snapshot(claim.event().event_id).await, before);
    fixture
        .coordinator
        .complete_outbox_claim(&claim, &fixture.clock)
        .await
        .expect("exact claim");
}

#[tokio::test]
async fn two_ordinary_workers_cannot_claim_the_same_event() {
    let fixture = Fixture::new(/*count*/ 1).await;
    let first = fixture.coordinator.claim_next_outbox_for_worker(
        CompactionOutboxClaimRequestV3 {
            worker_id: "worker:one",
            claim_token: "token:one",
            claim_deadline_unix_seconds: NOW + 60,
        },
        &fixture.clock,
    );
    let second = fixture.coordinator.claim_next_outbox_for_worker(
        CompactionOutboxClaimRequestV3 {
            worker_id: "worker:two",
            claim_token: "token:two",
            claim_deadline_unix_seconds: NOW + 60,
        },
        &fixture.clock,
    );
    let (first, second) = tokio::join!(first, second);
    let values = [first.expect("first worker"), second.expect("second worker")];
    assert_eq!(values.iter().filter(|value| value.is_some()).count(), 1);
    assert_eq!(fixture.snapshot(fixture.event_ids[0]).await.0.6, 1);
}

#[tokio::test]
async fn equality_during_real_begin_immediate_wait_rejects_the_new_claim() {
    let fixture = Fixture::new(/*count*/ 1).await;
    let before = fixture.snapshot(fixture.event_ids[0]).await;
    let mut writer = fixture
        .store
        .pool
        .acquire()
        .await
        .expect("independent SQLite writer");
    sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *writer)
        .await
        .expect("hold the real writer reservation");
    let baseline = fixture.clock.samples.load(Ordering::SeqCst);
    let pending = fixture.coordinator.claim_next_outbox_for_worker(
        CompactionOutboxClaimRequestV3 {
            worker_id: "worker:wait",
            claim_token: "token:wait",
            claim_deadline_unix_seconds: NOW + 1,
        },
        &fixture.clock,
    );
    tokio::pin!(pending);
    // Final wrapper samples once, the fenced wrapper samples before its SELECT,
    // and the store samples immediately before its BEGIN IMMEDIATE. Drive the
    // same future through both preceding SELECT waits to that exact phase.
    std::future::poll_fn(|context| {
        let state = pending.as_mut().poll(context);
        assert!(
            state.is_pending(),
            "claim completed while the writer is held"
        );
        let samples = fixture.clock.samples.load(Ordering::SeqCst);
        assert!(
            (baseline..=baseline + 3).contains(&samples),
            "unexpected clock phase"
        );
        if samples == baseline + 3 {
            Poll::Ready(())
        } else {
            Poll::Pending
        }
    })
    .await;
    assert!(
        std::future::poll_fn(|context| Poll::Ready(pending.as_mut().poll(context)))
            .await
            .is_pending()
    );
    assert_eq!(fixture.clock.samples.load(Ordering::SeqCst), baseline + 3);
    tokio::task::yield_now().await;
    assert!(
        std::future::poll_fn(|context| Poll::Ready(pending.as_mut().poll(context)))
            .await
            .is_pending()
    );
    assert_eq!(fixture.clock.samples.load(Ordering::SeqCst), baseline + 3);
    fixture.clock.set((NOW + 1) * 1_000);
    sqlx::query("ROLLBACK")
        .execute(&mut *writer)
        .await
        .expect("release original writer at equality");
    drop(writer);
    assert!(pending.await.is_err(), "equality cannot acquire the claim");
    assert!(fixture.clock.samples.load(Ordering::SeqCst) > baseline + 3);
    assert_eq!(fixture.snapshot(fixture.event_ids[0]).await, before);
}

#[tokio::test]
async fn exact_worker_deadline_expires_and_requeues_once() {
    let fixture = Fixture::new(/*count*/ 1).await;
    let claim = fixture.claim("worker:one", "token:one", NOW + 2).await;
    let before = fixture.snapshot(claim.event().event_id).await;
    fixture.clock.set((NOW + 2) * 1_000 - 1);
    let live = fixture
        .coordinator
        .reconcile_claims_bounded(/*limit*/ 1, &fixture.clock)
        .await
        .expect("before deadline");
    assert_eq!(live.requeued, 0);
    assert_eq!(fixture.snapshot(claim.event().event_id).await, before);
    fixture.clock.set((NOW + 2) * 1_000);
    assert!(
        fixture
            .coordinator
            .complete_outbox_claim(&claim, &fixture.clock)
            .await
            .is_err()
    );
    assert_eq!(fixture.snapshot(claim.event().event_id).await, before);
    let expired = fixture
        .coordinator
        .reconcile_claims_bounded(/*limit*/ 1, &fixture.clock)
        .await
        .expect("expiry reconciliation");
    assert_eq!(expired.inspected, 1);
    assert_eq!(expired.requeued, 1);
    assert_eq!(expired.quarantined_orphans, 0);
    let repeated = fixture
        .coordinator
        .reconcile_claims_bounded(/*limit*/ 1, &fixture.clock)
        .await
        .expect("idempotent reconciliation");
    assert_eq!(repeated.requeued, 0);
    assert_eq!(repeated.quarantined_orphans, 0);
}

#[tokio::test]
async fn missing_adopted_lease_is_durably_quarantined_instead_of_reauthorized() {
    let fixture = Fixture::new(/*count*/ 1).await;
    let claim = fixture.claim("worker:one", "token:one", NOW + 60).await;
    let old = fixture.snapshot(claim.event().event_id).await;
    sqlx::query(
        "DELETE FROM compaction_outbox_claim_leases_v3 WHERE owner_id = ? AND event_id = ?",
    )
    .bind(fixture.coordinator.owner_id())
    .bind(claim.event().event_id.to_string())
    .execute(&fixture.store.pool)
    .await
    .expect("isolated missing-metadata fixture");
    let missing = fixture.snapshot(claim.event().event_id).await;
    assert!(missing.1.is_none());
    assert_eq!(missing.0, old.0);
    assert!(
        fixture
            .coordinator
            .complete_outbox_claim(&claim, &fixture.clock)
            .await
            .is_err()
    );
    assert_eq!(fixture.snapshot(claim.event().event_id).await, missing);
    let summary = fixture
        .coordinator
        .reconcile_claims_bounded(/*limit*/ 1, &fixture.clock)
        .await
        .expect("persist quarantine");
    assert_eq!(summary.quarantined_orphans, 1);
    assert_eq!(summary.requeued, 0);
    assert!(summary.quarantine_present);
    assert!(!summary.quarantine_pending);
    let quarantined = fixture.snapshot(claim.event().event_id).await;
    assert_eq!(quarantined.0.5, "terminal-failure");
    assert_eq!(quarantined.0.3, missing.0.3);
    assert_eq!(quarantined.0.6, missing.0.6);
    assert_eq!(quarantined.0.9, missing.0.9);
    assert_eq!(quarantined.0.10, missing.0.10);
    let repeated = fixture
        .coordinator
        .reconcile_claims_bounded(/*limit*/ 1, &fixture.clock)
        .await
        .expect("read retained quarantine");
    assert_eq!(repeated.quarantined_orphans, 0);
    assert!(repeated.quarantine_present);
    assert_eq!(fixture.snapshot(claim.event().event_id).await, quarantined);
    assert!(fixture.coordinator.reconcile_claims(NOW).await.is_err());
}

#[tokio::test]
async fn mismatched_token_metadata_is_quarantined_without_legacy_reset() {
    let fixture = Fixture::new(/*count*/ 1).await;
    let claim = fixture.claim("worker:one", "token:one", NOW + 60).await;
    sqlx::query(
        "UPDATE compaction_outbox_claim_leases_v3 SET claim_token_digest = ?
         WHERE owner_id = ? AND event_id = ?",
    )
    .bind(Digest32::of_bytes(b"displaced-token").to_string())
    .bind(fixture.coordinator.owner_id())
    .bind(claim.event().event_id.to_string())
    .execute(&fixture.store.pool)
    .await
    .expect("isolated mismatched-metadata fixture");
    let before = fixture.snapshot(claim.event().event_id).await;
    assert!(
        fixture
            .coordinator
            .complete_outbox(claim.event(), NOW)
            .await
            .is_err()
    );
    assert_eq!(fixture.snapshot(claim.event().event_id).await, before);
    let summary = fixture
        .coordinator
        .reconcile_claims_bounded(/*limit*/ 1, &fixture.clock)
        .await
        .expect("quarantine mismatched pair");
    assert_eq!(summary.requeued, 0);
    assert_eq!(summary.quarantined_orphans, 1);
    assert_eq!(
        fixture
            .snapshot(claim.event().event_id)
            .await
            .1
            .expect("lease")
            .6,
        "quarantined"
    );
}

#[tokio::test]
async fn bounded_scan_advances_past_live_claims_and_keeps_uninspected_orphans_blocked() {
    let fixture = Fixture::new(/*count*/ 3).await;
    for index in 0..3 {
        fixture
            .claim(
                &format!("worker:{index}"),
                &format!("token:{index}"),
                NOW + 60,
            )
            .await;
    }
    let mut ids = fixture.event_ids.clone();
    ids.sort_by_key(ToString::to_string);
    let orphan = ids[2];
    sqlx::query(
        "DELETE FROM compaction_outbox_claim_leases_v3 WHERE owner_id = ? AND event_id = ?",
    )
    .bind(fixture.coordinator.owner_id())
    .bind(orphan.to_string())
    .execute(&fixture.store.pool)
    .await
    .expect("later-page missing-metadata fixture");
    let first = fixture
        .coordinator
        .reconcile_claims_bounded(/*limit*/ 1, &fixture.clock)
        .await
        .expect("first live page");
    assert_eq!(first.inspected, 1);
    assert_eq!(first.quarantined_orphans, 0);
    assert!(first.quarantine_pending);
    let second = fixture
        .coordinator
        .reconcile_claims_bounded(/*limit*/ 1, &fixture.clock)
        .await
        .expect("second live page");
    assert_eq!(second.inspected, 1);
    assert_eq!(second.quarantined_orphans, 0);
    assert!(second.quarantine_pending);
    let third = fixture
        .coordinator
        .reconcile_claims_bounded(/*limit*/ 1, &fixture.clock)
        .await
        .expect("later orphan page");
    assert_eq!(third.inspected, 1);
    assert_eq!(third.quarantined_orphans, 1);
    assert!(!third.quarantine_pending);
    assert!(third.quarantine_present);
    assert_eq!(fixture.snapshot(ids[0]).await.0.5, "claimed");
    assert_eq!(fixture.snapshot(ids[1]).await.0.5, "claimed");
    assert_eq!(fixture.snapshot(orphan).await.0.5, "terminal-failure");
}

#[tokio::test]
async fn original_attempt_and_batch_caps_reject_without_partial_claims() {
    let fixture = Fixture::new(/*count*/ 1).await;
    sqlx::query("UPDATE compaction_outbox SET attempt_count = 1000 WHERE owner_id = ?")
        .bind(fixture.coordinator.owner_id())
        .execute(&fixture.store.pool)
        .await
        .expect("attempt ceiling");
    let before = fixture.snapshot(fixture.event_ids[0]).await;
    let claim = fixture
        .coordinator
        .claim_next_outbox_for_worker(
            CompactionOutboxClaimRequestV3 {
                worker_id: "worker:cap",
                claim_token: "token:cap",
                claim_deadline_unix_seconds: NOW + 60,
            },
            &fixture.clock,
        )
        .await;
    assert!(claim.is_err());
    assert_eq!(fixture.snapshot(fixture.event_ids[0]).await, before);
    for limit in [0, 1_001] {
        assert!(
            fixture
                .coordinator
                .reconcile_claims_bounded(limit, &fixture.clock)
                .await
                .is_err()
        );
        assert_eq!(fixture.snapshot(fixture.event_ids[0]).await, before);
    }
    for deadline in [NOW, NOW + 3_601] {
        assert!(
            fixture
                .coordinator
                .claim_next_outbox_for_worker(
                    CompactionOutboxClaimRequestV3 {
                        worker_id: "worker:cap",
                        claim_token: "token:cap",
                        claim_deadline_unix_seconds: deadline,
                    },
                    &fixture.clock
                )
                .await
                .is_err()
        );
        assert_eq!(fixture.snapshot(fixture.event_ids[0]).await, before);
    }
}

#[test]
fn worker_clock_rejects_rollback_hidden_by_whole_second_projection() {
    let source = FixtureClock::new(/*milliseconds*/ 500);
    let mut clock = ClaimOperationClockV3::authority(&source);
    assert_eq!(clock.sample_seconds().expect("first sample"), 0);
    source.set(/*milliseconds*/ 499);
    assert!(matches!(
        clock.sample_seconds(),
        Err(DurableCompactionError::ClockRollback)
    ));
}

#[test]
fn worker_clock_unavailability_never_supplies_a_timestamp() {
    struct Unavailable;
    impl AuthorityClock for Unavailable {
        fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
            Err(AuthorityTrustError::Unavailable)
        }
    }
    let mut clock = ClaimOperationClockV3::authority(&Unavailable);
    assert!(matches!(
        clock.sample_seconds(),
        Err(DurableCompactionError::ClockUnavailable)
    ));
}

#[tokio::test]
async fn preexisting_v3_schema_never_relabels_a_missing_lease_as_legacy_authority() {
    let directory = TempDir::new().expect("private pre-upgrade database");
    let url = format!("sqlite://{}", directory.path().join("old-v3.db").display());
    let owner = StableId::new("agent:claims:old-v3").expect("owner");
    let trust = ProductTrustFixture::new(&owner);
    let pool = codex_state::SqliteConfig::open_durable_evidence_url(&url)
        .await
        .expect("private pool");
    let mut transaction = pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("old V3 transaction");
    sqlx::raw_sql(include_str!("compaction_schema.sql"))
        .execute(&mut *transaction)
        .await
        .expect("original unmarked outbox schema");
    sqlx::raw_sql(include_str!("claim_lease_legacy_v3_fixture.sql"))
        .execute(&mut *transaction)
        .await
        .expect("exact original V3 lease table, not a new lease");
    let publication = Digest32::of_bytes(b"pre-upgrade-publication");
    super::super::insert_outbox_raw(
        &mut transaction,
        owner.as_str(),
        &publication.to_string(),
        "checkpoint-published",
        b"pre-upgrade-event".to_vec(),
        NOW,
    )
    .await
    .expect("old outbox row");
    let event_id = super::super::outbox_event_id(publication, "checkpoint-published");
    sqlx::query(
        "UPDATE compaction_outbox SET state = 'claimed', claim_token = 'old-v3-token', attempt_count = 1
         WHERE owner_id = ? AND event_id = ?",
    ).bind(owner.as_str()).bind(event_id.to_string())
        .execute(&mut *transaction).await.expect("pre-upgrade missing-lease fixture");
    transaction
        .commit()
        .await
        .expect("persist exact old-schema fixture");
    pool.close().await;
    let coordinator = MemoryCheckpointCoordinatorV2::open(
        &url,
        owner.as_str(),
        trust.root.verifying_key().to_bytes(),
        &trust.manifest_bytes,
        "lease:old-v3",
        /*lease_epoch*/ 1,
        OWNER_EXPIRES,
        NOW,
    )
    .await
    .expect("migrate without granting a new worker lease");
    let store = DurableCompactionStoreV1::open(&url, owner.as_str())
        .await
        .expect("observe migration");
    let observed: (i64, String, Option<String>, i64, i64) = sqlx::query_as(
        "SELECT claim_protocol_version, state, claim_token, attempt_count, created_at_unix_seconds
         FROM compaction_outbox WHERE owner_id = ? AND event_id = ?",
    )
    .bind(owner.as_str())
    .bind(event_id.to_string())
    .fetch_one(&store.pool)
    .await
    .expect("adopted row");
    assert_eq!(
        observed,
        (
            3,
            "claimed".to_owned(),
            Some("old-v3-token".to_owned()),
            1,
            i64::try_from(NOW).expect("historical creation time")
        )
    );
    let lease_count: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM compaction_outbox_claim_leases_v3 WHERE owner_id = ?",
    )
    .bind(owner.as_str())
    .fetch_one(&store.pool)
    .await
    .expect("no invented lease");
    assert_eq!(lease_count, 0);
    let clock = FixtureClock::new(NOW * 1_000);
    let summary = coordinator
        .reconcile_claims_bounded(/*limit*/ 1, &clock)
        .await
        .expect("actual durable quarantine");
    assert_eq!(summary.requeued, 0);
    assert_eq!(summary.legacy_requeued, 0);
    assert_eq!(summary.quarantined_orphans, 1);
    assert!(summary.quarantine_present);
    assert!(coordinator.reconcile_claims(NOW).await.is_err());
    assert!(
        coordinator
            .claim_next_outbox(NOW, "not-a-renewal")
            .await
            .is_err()
    );
}
