//! Ordinary, temporary-database tests for the original-operation query.
//! These fixtures do not claim to be a product source-owner validator.

use std::sync::atomic::AtomicU64;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use codex_state::SqliteConfig;
use ed25519_dalek::Signer;
use tempfile::TempDir;

use super::super::reserve_publication;
use super::CompactionOperationStatusV1;
use crate::durable_v2::CompactionCoordinatorErrorV2;
use crate::durable_v2::CompactionPublicationReceiptV2;
use crate::durable_v2::DurableCompactionError;
use crate::durable_v2::MemoryCheckpointCoordinatorV2;
use crate::durable_v2::VerifiedCompactionPublicationV1;
use crate::durable_v2::mutation_journal::MutationAttemptV4;
use crate::durable_v2::product_e2e_tests::ProductTrustFixture;
use crate::durable_v2::product_e2e_tests::sealed_publication;
use crate::operational_contract::MutationFenceContextV1;

const NOW: u64 = 1_800_000_000;
const LEASE_EXPIRES: u64 = NOW + 60;
const KEY: &str = "operation:query:first";

struct FixtureClock(AtomicU64);

impl AuthorityClock for FixtureClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(self.0.load(Ordering::SeqCst))
    }
}

struct QueryFixture {
    directory: TempDir,
    trust: ProductTrustFixture,
    coordinator: MemoryCheckpointCoordinatorV2,
    publication: VerifiedCompactionPublicationV1,
    clock: FixtureClock,
}

impl QueryFixture {
    async fn new() -> Self {
        let directory = TempDir::new().expect("private query fixture");
        let owner = StableId::new("agent:operation-query:owner").expect("owner id");
        let trust = ProductTrustFixture::new(&owner);
        let url = format!("sqlite://{}", directory.path().join("query.db").display());
        let coordinator = MemoryCheckpointCoordinatorV2::open(
            &url,
            owner.as_str(),
            trust.root.verifying_key().to_bytes(),
            &trust.manifest_bytes,
            "lease:operation-query",
            /*lease_epoch*/ 1,
            LEASE_EXPIRES,
            NOW,
        )
        .await
        .expect("open real owner");
        let publication = sealed_publication(
            &trust,
            &["memory:operation-query:first"],
            /*compact_generation*/ 1,
            /*checkpoint_generation*/ 1,
            /*predecessor*/ None,
            "operation-query-first",
        );
        Self {
            directory,
            trust,
            coordinator,
            publication,
            clock: FixtureClock(AtomicU64::new(NOW * 1_000 + 500)),
        }
    }

    async fn publish(&self) -> CompactionPublicationReceiptV2 {
        self.coordinator
            .publish_verified_checkpoint(KEY, &self.publication, NOW + 500, NOW)
            .await
            .expect("real verified publication")
    }

    async fn reserve_without_artifact(&self) -> MutationAttemptV4 {
        // Stop at the real publish path's durable reservation boundary.
        // No table, trigger, state or signature is edited to make this fixture.
        let raw = &self.coordinator.inner.inner;
        raw.inner
            .validate_publication(&self.publication, NOW + 500, NOW)
            .expect("same sealed-publication preflight");
        let fence = raw.publication_fence(NOW);
        let context = MutationFenceContextV1::new(
            raw.owner_id(),
            fence.root_key_digest,
            fence.manifest_digest,
            fence.lease_token_digest,
            fence.lease_epoch,
            fence.now_unix_seconds,
        )
        .expect("real mutation fence");
        reserve_publication(
            &raw.metadata,
            &context,
            KEY,
            &self.publication,
            NOW + 500,
            &raw.inner,
        )
        .await
        .expect("real reserved admission")
    }

    async fn admission_commit_time(&self) -> Option<i64> {
        let config = SqliteConfig::new_for_testing(
            self.directory.path().try_into().expect("absolute fixture"),
        );
        let pool = config
            .open_read_only_pool(&self.directory.path().join("query.db"))
            .await
            .expect("independent read-only observation");
        let time = sqlx::query_scalar::<_, Option<i64>>(
            "SELECT committed_at_unix_seconds FROM compaction_publication_admissions_v2
             WHERE owner_id = ? AND idempotency_key = ?",
        )
        .bind(self.coordinator.owner_id())
        .bind(KEY)
        .fetch_one(&pool)
        .await
        .expect("exact original admission");
        pool.close().await;
        time
    }

    fn expected_commit(
        &self,
        receipt: &CompactionPublicationReceiptV2,
    ) -> CompactionOperationStatusV1 {
        CompactionOperationStatusV1::Committed {
            checkpoint_digest: self.publication.candidate().checkpoint().checkpoint_digest,
            publication_digest: receipt.publication_digest,
        }
    }
}

#[tokio::test]
async fn query_keeps_original_commit_identity_and_time_after_reopen() {
    let fixture = QueryFixture::new().await;
    let receipt = fixture.publish().await;
    let before = fixture.admission_commit_time().await;
    assert_eq!(before, Some(i64::try_from(NOW).expect("fixture time")));
    assert_eq!(
        fixture
            .coordinator
            .query_operation(KEY, &fixture.clock)
            .await
            .expect("query"),
        fixture.expected_commit(&receipt),
    );
    assert_eq!(fixture.admission_commit_time().await, before);

    let reopened = MemoryCheckpointCoordinatorV2::open(
        &format!(
            "sqlite://{}",
            fixture.directory.path().join("query.db").display()
        ),
        fixture.coordinator.owner_id(),
        fixture.trust.root.verifying_key().to_bytes(),
        &fixture.trust.manifest_bytes,
        "lease:operation-query",
        /*lease_epoch*/ 1,
        LEASE_EXPIRES,
        NOW + 1,
    )
    .await
    .expect("independently reopen the same durable owner");
    fixture.clock.0.store((NOW + 5) * 1_000, Ordering::SeqCst);
    assert_eq!(
        reopened
            .query_operation(KEY, &fixture.clock)
            .await
            .expect("query reopened owner"),
        fixture.expected_commit(&receipt),
    );
    assert_eq!(fixture.admission_commit_time().await, before);
}

#[tokio::test]
async fn reserved_admission_is_not_a_committed_artifact() {
    let fixture = QueryFixture::new().await;
    fixture.reserve_without_artifact().await;
    assert_eq!(fixture.admission_commit_time().await, None);
    assert_eq!(
        fixture
            .coordinator
            .query_operation(KEY, &fixture.clock)
            .await
            .expect("reserved query"),
        CompactionOperationStatusV1::Reserved {
            checkpoint_digest: fixture
                .publication
                .candidate()
                .checkpoint()
                .checkpoint_digest,
        },
    );
    assert_eq!(fixture.admission_commit_time().await, None);
}

#[tokio::test]
async fn real_artifact_before_finalize_is_verified_without_rewriting_admission() {
    let fixture = QueryFixture::new().await;
    let mutation = fixture.reserve_without_artifact().await;
    let raw = &fixture.coordinator.inner.inner;
    // Execute the genuine artifact transaction, stopping before the next
    // admission-finalization transaction just as a response-loss boundary can.
    let receipt = raw
        .inner
        .publish_verified_checkpoint(
            KEY,
            &fixture.publication,
            NOW + 500,
            raw.publication_fence(NOW),
            &mutation,
        )
        .await
        .expect("real atomic artifact publication");
    assert_eq!(fixture.admission_commit_time().await, None);
    assert_eq!(
        fixture
            .coordinator
            .query_operation(KEY, &fixture.clock)
            .await
            .expect("exact artifact query"),
        CompactionOperationStatusV1::CommittedUnfinalized {
            checkpoint_digest: fixture
                .publication
                .candidate()
                .checkpoint()
                .checkpoint_digest,
            publication_digest: receipt.publication_digest,
        },
    );
    assert_eq!(fixture.admission_commit_time().await, None);
}

#[tokio::test]
async fn historical_status_survives_successor_and_revocation_without_reauthorizing_payload() {
    let mut fixture = QueryFixture::new().await;
    let receipt = fixture.publish().await;
    let before = fixture.admission_commit_time().await;
    let mut manifest = fixture.trust.registry.manifest().clone();
    manifest.sequence += 1;
    manifest.predecessor_manifest_digest = Some(fixture.trust.registry.manifest_digest());
    manifest.signature = fixture
        .trust
        .root
        .sign(&manifest.signing_bytes().expect("successor signing bytes"))
        .to_bytes();
    fixture
        .coordinator
        .install_successor_manifest(&manifest.encode().expect("successor"), NOW + 1)
        .await
        .expect("real signed successor");
    fixture
        .coordinator
        .revoke_checkpoint(
            receipt.checkpoint_digest,
            Digest32::of_bytes(b"ordinary historical-query revocation"),
            NOW + 2,
        )
        .await
        .expect("real revoked checkpoint");
    fixture.clock.0.store((NOW + 2) * 1_000, Ordering::SeqCst);
    assert_eq!(
        fixture
            .coordinator
            .query_operation(KEY, &fixture.clock)
            .await
            .expect("historical status"),
        fixture.expected_commit(&receipt),
    );
    assert!(
        fixture
            .coordinator
            .prepare_current_source_use("scope:e2e", "purpose:e2e", &fixture.clock)
            .await
            .expect("current payload selection remains separate")
            .is_none()
    );
    assert_eq!(fixture.admission_commit_time().await, before);
}

#[tokio::test]
async fn operation_query_is_bound_to_owner_and_original_key() {
    let fixture = QueryFixture::new().await;
    let first_receipt = fixture.publish().await;
    let second_owner = StableId::new("agent:operation-query:second-owner").expect("second owner");
    let second_trust = ProductTrustFixture::new(&second_owner);
    let second = MemoryCheckpointCoordinatorV2::open(
        &format!(
            "sqlite://{}",
            fixture.directory.path().join("query.db").display()
        ),
        second_owner.as_str(),
        second_trust.root.verifying_key().to_bytes(),
        &second_trust.manifest_bytes,
        "lease:operation-query:second",
        /*lease_epoch*/ 1,
        LEASE_EXPIRES,
        NOW,
    )
    .await
    .expect("second real owner in the same database");
    let second_publication = sealed_publication(
        &second_trust,
        &["memory:operation-query:second"],
        /*compact_generation*/ 1,
        /*checkpoint_generation*/ 1,
        /*predecessor*/ None,
        "operation-query-second",
    );
    let second_receipt = second
        .publish_verified_checkpoint(KEY, &second_publication, NOW + 500, NOW)
        .await
        .expect("same operation key under the other owner");
    assert_ne!(
        first_receipt.publication_digest,
        second_receipt.publication_digest
    );
    assert_eq!(
        fixture
            .coordinator
            .query_operation(KEY, &fixture.clock)
            .await
            .expect("first owner"),
        fixture.expected_commit(&first_receipt),
    );
    assert_eq!(
        second
            .query_operation(KEY, &fixture.clock)
            .await
            .expect("second owner"),
        CompactionOperationStatusV1::Committed {
            checkpoint_digest: second_publication
                .candidate()
                .checkpoint()
                .checkpoint_digest,
            publication_digest: second_receipt.publication_digest,
        },
    );
    for owner in [&fixture.coordinator, &second] {
        assert_eq!(
            owner
                .query_operation("operation:query:absent", &fixture.clock)
                .await
                .expect("absent"),
            CompactionOperationStatusV1::Absent,
        );
    }
    assert_eq!(
        fixture.admission_commit_time().await,
        Some(i64::try_from(NOW).expect("time"))
    );
}

#[tokio::test]
async fn operation_query_rejects_exact_owner_lease_expiry() {
    let fixture = QueryFixture::new().await;
    fixture.publish().await;
    let before = fixture.admission_commit_time().await;
    fixture
        .clock
        .0
        .store(LEASE_EXPIRES * 1_000, Ordering::SeqCst);
    assert!(matches!(
        fixture
            .coordinator
            .query_operation(KEY, &fixture.clock)
            .await,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Conflict(_)
        )),
    ));
    assert_eq!(fixture.admission_commit_time().await, before);
}

#[tokio::test]
async fn operation_query_rejects_rollback_within_one_second() {
    struct RollbackClock(AtomicUsize);
    impl AuthorityClock for RollbackClock {
        fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
            Ok(NOW * 1_000
                + if self.0.fetch_add(1, Ordering::SeqCst) == 0 {
                    500
                } else {
                    499
                })
        }
    }
    let fixture = QueryFixture::new().await;
    fixture.publish().await;
    let before = fixture.admission_commit_time().await;
    let clock = RollbackClock(AtomicUsize::new(0));
    assert!(matches!(
        fixture.coordinator.query_operation(KEY, &clock).await,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::ClockRollback
        )),
    ));
    assert_eq!(clock.0.load(Ordering::SeqCst), 2);
    assert_eq!(fixture.admission_commit_time().await, before);
}

#[tokio::test]
async fn operation_query_rechecks_expiry_after_real_sqlite_writer_wait() {
    struct ObservedClock<'a> {
        clock: &'a FixtureClock,
        samples: AtomicUsize,
    }
    impl AuthorityClock for ObservedClock<'_> {
        fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
            self.samples.fetch_add(1, Ordering::SeqCst);
            self.clock.now_unix_ms()
        }
    }
    let fixture = QueryFixture::new().await;
    fixture.publish().await;
    let before = fixture.admission_commit_time().await;
    let clock = ObservedClock {
        clock: &fixture.clock,
        samples: AtomicUsize::new(0),
    };
    let config = SqliteConfig::new_for_testing(
        fixture
            .directory
            .path()
            .try_into()
            .expect("absolute private directory"),
    );
    let writer_pool = config
        .open_durable_evidence_pool(&fixture.directory.path().join("query.db"))
        .await
        .expect("independent FULL writer pool");
    let mut writer = writer_pool.acquire().await.expect("independent writer");
    sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *writer)
        .await
        .expect("hold actual SQLite write reservation");
    let mut query = Box::pin(fixture.coordinator.query_operation(KEY, &clock));

    // The outer facade samples once before an awaited manifest check. The
    // second sample is the raw query's pre-BEGIN boundary. An earlier Pending
    // is not proof that BEGIN IMMEDIATE is waiting behind the real writer.
    std::future::poll_fn(|context| {
        assert!(matches!(
            std::future::Future::poll(query.as_mut(), context),
            std::task::Poll::Pending,
        ));
        let observed = clock.samples.load(Ordering::SeqCst);
        if observed == 2 {
            std::task::Poll::Ready(())
        } else {
            assert_eq!(observed, 1);
            std::task::Poll::Pending
        }
    })
    .await;
    std::future::poll_fn(|context| {
        assert!(matches!(
            std::future::Future::poll(query.as_mut(), context),
            std::task::Poll::Pending,
        ));
        assert_eq!(clock.samples.load(Ordering::SeqCst), 2);
        std::task::Poll::Ready(())
    })
    .await;
    tokio::task::yield_now().await;
    std::future::poll_fn(|context| {
        assert!(matches!(
            std::future::Future::poll(query.as_mut(), context),
            std::task::Poll::Pending,
        ));
        assert_eq!(clock.samples.load(Ordering::SeqCst), 2);
        std::task::Poll::Ready(())
    })
    .await;

    fixture
        .clock
        .0
        .store(LEASE_EXPIRES * 1_000, Ordering::SeqCst);
    sqlx::query("ROLLBACK")
        .execute(&mut *writer)
        .await
        .expect("release only at original lease equality");
    assert!(matches!(
        query.await,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Conflict(_)
        )),
    ));
    assert!(clock.samples.load(Ordering::SeqCst) > 2);
    drop(writer);
    writer_pool.close().await;
    assert_eq!(fixture.admission_commit_time().await, before);
}

#[tokio::test]
async fn stale_manifest_snapshot_cannot_query_an_original_operation() {
    let fixture = QueryFixture::new().await;
    let receipt = fixture.publish().await;
    let before = fixture.admission_commit_time().await;
    let mut current = fixture.coordinator.clone();
    let mut successor = fixture.trust.registry.manifest().clone();
    successor.sequence += 1;
    successor.predecessor_manifest_digest = Some(fixture.trust.registry.manifest_digest());
    successor.signature = fixture
        .trust
        .root
        .sign(&successor.signing_bytes().expect("successor signing bytes"))
        .to_bytes();
    current
        .install_successor_manifest(&successor.encode().expect("successor"), NOW + 1)
        .await
        .expect("real active manifest successor");
    fixture.clock.0.store((NOW + 1) * 1_000, Ordering::SeqCst);
    assert!(matches!(
        fixture
            .coordinator
            .query_operation(KEY, &fixture.clock)
            .await,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Conflict(_)
        )),
    ));
    assert_eq!(
        current
            .query_operation(KEY, &fixture.clock)
            .await
            .expect("current owner query"),
        fixture.expected_commit(&receipt),
    );
    assert_eq!(fixture.admission_commit_time().await, before);
}
