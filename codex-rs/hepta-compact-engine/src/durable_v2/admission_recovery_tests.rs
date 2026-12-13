//! Ordinary private SQLite recovery fixtures. Signed artifacts use the real
//! publication path; stored negative observations never authorize payload use.

use std::sync::atomic::AtomicU64;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use codex_state::SqliteConfig;
use sqlx::Connection;
use sqlx::SqlitePool;
use tempfile::TempDir;

use super::super::FENCE_SCHEMA;
use super::super::reserve_publication;
use crate::durable_v2::CompactionCoordinatorErrorV2;
use crate::durable_v2::CompactionOperationStatusV1;
use crate::durable_v2::CompactionPublicationReceiptV2;
use crate::durable_v2::DurableCompactionError;
use crate::durable_v2::MemoryCheckpointCoordinatorV2;
use crate::durable_v2::VerifiedCompactionPublicationV1;
use crate::durable_v2::durable::DurableCompactionStoreV1;
use crate::durable_v2::mutation_journal::MutationAttemptV4;
use crate::durable_v2::product_e2e_tests::ProductTrustFixture;
use crate::durable_v2::product_e2e_tests::sealed_publication;
use crate::operational_contract::MutationFenceContextV1;

const NOW: u64 = 1_800_000_000;
const LEASE_EXPIRES: u64 = NOW + 60;
struct FixtureClock(AtomicU64);
impl AuthorityClock for FixtureClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(self.0.load(Ordering::SeqCst))
    }
}
type RecoveryImage = (
    String,
    String,
    String,
    String,
    Option<String>,
    String,
    i64,
    i64,
);

struct Fixture {
    directory: TempDir,
    trust: ProductTrustFixture,
    coordinator: MemoryCheckpointCoordinatorV2,
    clock: FixtureClock,
}
impl Fixture {
    async fn new() -> Self {
        let directory = TempDir::new().expect("private admission fixture");
        let owner = StableId::new("agent:admission-recovery:owner").expect("owner");
        let trust = ProductTrustFixture::new(&owner);
        let coordinator = MemoryCheckpointCoordinatorV2::open(
            &format!(
                "sqlite://{}",
                directory.path().join("recovery.db").display()
            ),
            owner.as_str(),
            trust.root.verifying_key().to_bytes(),
            &trust.manifest_bytes,
            "lease:admission-recovery",
            /*lease_epoch*/ 1,
            LEASE_EXPIRES,
            NOW,
        )
        .await
        .expect("genuine owner");
        Self {
            directory,
            trust,
            coordinator,
            clock: FixtureClock(AtomicU64::new(NOW * 1_000 + 500)),
        }
    }

    async fn use_original_structural_negative(
        &mut self,
    ) -> (TempDir, MemoryCheckpointCoordinatorV2) {
        let directory = TempDir::new().expect("separate original metadata fixture");
        let url = format!(
            "sqlite://{}",
            directory.path().join("recovery.db").display()
        );
        let store = DurableCompactionStoreV1::open(&url, self.coordinator.owner_id())
            .await
            .expect("real lower FULL store without mutation journal");
        let fixture_pool = SqliteConfig::open_durable_evidence_url(&url)
            .await
            .expect("separate FULL fixture pool on the lower owner database");
        let mut connection = fixture_pool.acquire().await.expect("one legacy connection");
        let mut transaction = connection
            .begin_with("BEGIN IMMEDIATE")
            .await
            .expect("atomic original metadata image");
        sqlx::raw_sql(FENCE_SCHEMA)
            .execute(&mut *transaction)
            .await
            .expect("unchanged original owner metadata schema");
        sqlx::query("ATTACH DATABASE ? AS signed_source")
            .bind(format!(
                "file:{}?mode=ro",
                self.directory.path().join("recovery.db").display()
            ))
            .execute(&mut *transaction)
            .await
            .expect("read-only actual signed owner and reservation");
        sqlx::raw_sql(
            "INSERT INTO compaction_owner_fence_v2 SELECT * FROM signed_source.compaction_owner_fence_v2;
             INSERT INTO compaction_manifest_log_v2 SELECT * FROM signed_source.compaction_manifest_log_v2;
             INSERT INTO active_compaction_manifest_v2 SELECT * FROM signed_source.active_compaction_manifest_v2;
             INSERT INTO compaction_nonce_reservations_v2 SELECT * FROM signed_source.compaction_nonce_reservations_v2;
             INSERT INTO compaction_publication_admissions_v2 SELECT * FROM signed_source.compaction_publication_admissions_v2;",
        )
        .execute(&mut *transaction)
        .await
        .expect("all original signed authority and reservation columns");
        let copied: Vec<String> = sqlx::query_scalar(
            "SELECT json_array(owner_id, idempotency_key, request_digest, archive_digest,
                    checkpoint_digest, root_key_digest, manifest_digest, publication_digest,
                    state, retain_source_until_unix_seconds, reserved_at_unix_seconds,
                    committed_at_unix_seconds, released_at_unix_seconds)
             FROM compaction_publication_admissions_v2 ORDER BY owner_id, idempotency_key",
        )
        .fetch_all(&mut *transaction)
        .await
        .expect("all thirteen copied admission columns");
        assert_eq!(copied, full_admission_image(self.pool()).await);
        // Only the original database receives this deliberately incomplete
        // metadata image. No live mutation guard is dropped or bypassed.
        sqlx::query(
            "UPDATE compaction_publication_admissions_v2
             SET state = 'committed', publication_digest = ?, committed_at_unix_seconds = ?
             WHERE owner_id = ? AND idempotency_key = 'damaged:commit'",
        )
        .bind(Digest32::of_bytes(b"missing persisted publication").to_string())
        .bind(i64::try_from(NOW).expect("time"))
        .bind(self.coordinator.owner_id())
        .execute(&mut *transaction)
        .await
        .expect("ordinary damaged original metadata image");
        let journals: i64 = sqlx::query_scalar(
            "SELECT COUNT(*) FROM sqlite_schema WHERE name GLOB 'compaction_mutation_*'
             OR name GLOB 'compaction_publication_mutation*'",
        )
        .fetch_one(&mut *transaction)
        .await
        .expect("pre-journal original schema");
        assert_eq!(journals, 0);
        transaction.commit().await.expect("persist original image");
        sqlx::query("DETACH DATABASE signed_source")
            .execute(&mut *connection)
            .await
            .expect("detach genuine source");
        drop(connection);
        let before = full_admission_image(&fixture_pool).await;
        let coordinator = MemoryCheckpointCoordinatorV2::open(
            &url,
            self.coordinator.owner_id(),
            self.trust.root.verifying_key().to_bytes(),
            &self.trust.manifest_bytes,
            "lease:admission-recovery",
            /*lease_epoch*/ 1,
            LEASE_EXPIRES,
            NOW,
        )
        .await
        .expect("actual product opener classifies legacy metadata");
        assert_eq!(
            full_admission_image(&coordinator.inner.inner.metadata).await,
            before
        );
        let classification: (i64, String, i64) = sqlx::query_as(
            "SELECT origin_version, management, legacy_terminal_at_unix_seconds
             FROM compaction_mutation_keys_v4
             WHERE owner_id = ? AND operation_id = 'damaged:commit'",
        )
        .bind(coordinator.owner_id())
        .fetch_one(&fixture_pool)
        .await
        .expect("explicit legacy classification is not artifact authority");
        assert_eq!(
            classification,
            (2, "legacy".to_owned(), i64::try_from(NOW).expect("time"))
        );
        fixture_pool.close().await;
        drop(store);
        (
            std::mem::replace(&mut self.directory, directory),
            std::mem::replace(&mut self.coordinator, coordinator),
        )
    }

    fn pool(&self) -> &SqlitePool {
        &self.coordinator.inner.inner.metadata
    }
    fn publication(&self, tag: &str) -> VerifiedCompactionPublicationV1 {
        let memory = format!("memory:admission-recovery:{tag}");
        sealed_publication(
            &self.trust,
            &[&memory],
            /*compact_generation*/ 1,
            /*checkpoint_generation*/ 1,
            /*predecessor*/ None,
            tag,
        )
    }
    async fn reserve(
        &self,
        key: &str,
        publication: &VerifiedCompactionPublicationV1,
    ) -> MutationAttemptV4 {
        let raw = &self.coordinator.inner.inner;
        raw.inner
            .validate_publication(publication, NOW + 500, NOW)
            .expect("signed preflight");
        let fence = raw.publication_fence(NOW);
        let context = MutationFenceContextV1::new(
            raw.owner_id(),
            fence.root_key_digest,
            fence.manifest_digest,
            fence.lease_token_digest,
            fence.lease_epoch,
            fence.now_unix_seconds,
        )
        .expect("original fence");
        reserve_publication(
            &raw.metadata,
            &context,
            key,
            publication,
            NOW + 500,
            &raw.inner,
        )
        .await
        .expect("actual original reservation")
    }
    async fn artifact(
        &self,
        key: &str,
        publication: &VerifiedCompactionPublicationV1,
    ) -> CompactionPublicationReceiptV2 {
        let mutation = self.reserve(key, publication).await;
        let raw = &self.coordinator.inner.inner;
        raw.inner
            .publish_verified_checkpoint(
                key,
                publication,
                NOW + 500,
                raw.publication_fence(NOW),
                &mutation,
            )
            .await
            .expect("actual artifact before admission finalization")
    }
    async fn commit_time(&self, key: &str) -> Option<i64> {
        sqlx::query_scalar(
            "SELECT committed_at_unix_seconds FROM compaction_publication_admissions_v2
             WHERE owner_id = ? AND idempotency_key = ?",
        )
        .bind(self.coordinator.owner_id())
        .bind(key)
        .fetch_one(self.pool())
        .await
        .expect("time")
    }
    async fn cursor(&self) -> Option<(i64, i64, i64, i64)> {
        sqlx::query_as(
            "SELECT round, last_sequence, high_sequence, observed_at_unix_seconds
             FROM compaction_admission_scan_v4 WHERE owner_id = ?",
        )
        .bind(self.coordinator.owner_id())
        .fetch_optional(self.pool())
        .await
        .expect("cursor")
    }
    async fn recovery_image(&self, key: &str) -> RecoveryImage {
        sqlx::query_as(
            "SELECT owner_id, idempotency_key, checkpoint_digest, recovery_state,
                    observed_publication_digest, detail_digest,
                    observation_revision, observed_at_unix_seconds
             FROM compaction_admission_recovery_v3 WHERE owner_id = ? AND idempotency_key = ?",
        )
        .bind(self.coordinator.owner_id())
        .bind(key)
        .fetch_one(self.pool())
        .await
        .expect("eight columns")
    }
    async fn seed_retained_negative(
        &self,
        key: &str,
        publication: &VerifiedCompactionPublicationV1,
    ) -> RecoveryImage {
        // Persist a historical hold, not a fabricated commit or authority proof.
        sqlx::query(
            "INSERT INTO compaction_admission_recovery_v3
             (owner_id, idempotency_key, checkpoint_digest, recovery_state,
              observed_publication_digest, detail_digest, observation_revision, observed_at_unix_seconds)
             VALUES (?, ?, ?, 'indeterminate', NULL, ?, 7, ?)",
        ).bind(self.coordinator.owner_id()).bind(key)
            .bind(publication.candidate().checkpoint().checkpoint_digest.to_string())
            .bind(Digest32::of_bytes(b"retained recovery observation").to_string())
            .bind(i64::try_from(NOW - 1).expect("time"))
            .execute(self.pool()).await.expect("retained negative image");
        self.recovery_image(key).await
    }
    async fn reopen(&self) -> MemoryCheckpointCoordinatorV2 {
        MemoryCheckpointCoordinatorV2::open(
            &format!(
                "sqlite://{}",
                self.directory.path().join("recovery.db").display()
            ),
            self.coordinator.owner_id(),
            self.trust.root.verifying_key().to_bytes(),
            &self.trust.manifest_bytes,
            "lease:admission-recovery",
            /*lease_epoch*/ 1,
            LEASE_EXPIRES,
            NOW + 1,
        )
        .await
        .expect("reopen durable owner")
    }
}

async fn full_admission_image(pool: &SqlitePool) -> Vec<String> {
    sqlx::query_scalar(
        "SELECT json_array(owner_id, idempotency_key, request_digest, archive_digest,
                checkpoint_digest, root_key_digest, manifest_digest, publication_digest,
                state, retain_source_until_unix_seconds, reserved_at_unix_seconds,
                committed_at_unix_seconds, released_at_unix_seconds)
         FROM compaction_publication_admissions_v2 ORDER BY owner_id, idempotency_key",
    )
    .fetch_all(pool)
    .await
    .expect("all thirteen original admission columns")
}

#[tokio::test]
async fn finite_batches_reach_real_artifact_after_permanent_no_artifact_prefix() {
    let fixture = Fixture::new().await;
    for key in ["prefix:one", "prefix:two", "prefix:three"] {
        fixture.reserve(key, &fixture.publication(key)).await;
    }
    let publication = fixture.publication("valid:last");
    let receipt = fixture.artifact("valid:last", &publication).await;
    assert_eq!(fixture.commit_time("valid:last").await, None);
    fixture.clock.0.store((NOW + 5) * 1_000, Ordering::SeqCst);
    let first = fixture
        .coordinator
        .reconcile_admissions_bounded(/*limit*/ 2, &fixture.clock)
        .await
        .expect("first bounded page");
    assert_eq!(first.inspected, 2);
    assert_eq!(first.no_artifact, 2);
    assert!(!first.round_complete);
    assert_eq!(fixture.commit_time("valid:last").await, None);
    let second = fixture
        .coordinator
        .reconcile_admissions_bounded(/*limit*/ 2, &fixture.clock)
        .await
        .expect("next bounded page");
    assert_eq!(second.inspected, 2);
    assert_eq!(second.no_artifact, 1);
    assert_eq!(second.committed_unfinalized, 1);
    assert!(second.round_complete);
    assert!(!second.quarantine_present);
    assert_eq!(
        fixture.commit_time("valid:last").await,
        Some(i64::try_from(NOW + 5).expect("time"))
    );
    assert_eq!(
        fixture
            .coordinator
            .query_operation("valid:last", &fixture.clock)
            .await
            .expect("query"),
        CompactionOperationStatusV1::Committed {
            checkpoint_digest: publication.candidate().checkpoint().checkpoint_digest,
            publication_digest: receipt.publication_digest,
        },
    );
    for key in ["prefix:one", "prefix:two", "prefix:three"] {
        assert_eq!(fixture.commit_time(key).await, None);
        assert!(matches!(
            fixture
                .coordinator
                .query_operation(key, &fixture.clock)
                .await
                .expect("query"),
            CompactionOperationStatusV1::NoArtifact { .. },
        ));
    }
}

#[tokio::test]
async fn retained_negative_prefix_advances_without_clearing_any_original_column() {
    let fixture = Fixture::new().await;
    let mut images = Vec::new();
    for key in ["negative:one", "negative:two", "negative:three"] {
        let publication = fixture.publication(key);
        fixture.reserve(key, &publication).await;
        images.push((key, fixture.seed_retained_negative(key, &publication).await));
    }
    let publication = fixture.publication("valid:after-negative");
    fixture.artifact("valid:after-negative", &publication).await;
    let first = fixture
        .coordinator
        .reconcile_admissions_bounded(/*limit*/ 2, &fixture.clock)
        .await
        .expect("negative page advances");
    assert_eq!(first.inspected, 2);
    assert_eq!(first.quarantined, 0);
    assert!(first.quarantine_present);
    assert!(!first.round_complete);
    let second = fixture
        .coordinator
        .reconcile_admissions_bounded(/*limit*/ 2, &fixture.clock)
        .await
        .expect("later original is reached");
    assert_eq!(second.inspected, 2);
    assert_eq!(second.committed_unfinalized, 1);
    assert_eq!(second.quarantined, 0);
    assert!(second.quarantine_present);
    assert!(second.round_complete);
    assert!(fixture.commit_time("valid:after-negative").await.is_some());
    for (key, original) in &images {
        assert_eq!(fixture.recovery_image(key).await, *original);
    }
    assert!(matches!(
        fixture
            .coordinator
            .reconcile_startup_with_clock(&fixture.clock)
            .await,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Corrupt(_)
        )),
    ));
    for (key, original) in images {
        assert_eq!(fixture.recovery_image(key).await, original);
    }
}

#[tokio::test]
async fn newly_inserted_admission_waits_for_the_next_finite_round() {
    let fixture = Fixture::new().await;
    for key in ["old:one", "old:two", "old:three"] {
        fixture.reserve(key, &fixture.publication(key)).await;
    }
    let first = fixture
        .coordinator
        .reconcile_admissions_bounded(/*limit*/ 1, &fixture.clock)
        .await
        .expect("capture finite round");
    assert_eq!(first.inspected, 1);
    assert_eq!(fixture.cursor().await.expect("cursor").2, 3);
    let publication = fixture.publication("new:after-high-water");
    fixture.artifact("new:after-high-water", &publication).await;
    let second = fixture
        .coordinator
        .reconcile_admissions_bounded(/*limit*/ 2, &fixture.clock)
        .await
        .expect("complete original round");
    assert_eq!(second.inspected, 2);
    assert!(second.round_complete);
    assert_eq!(second.committed_unfinalized, 0);
    assert_eq!(fixture.cursor().await.expect("cursor").2, 3);
    assert_eq!(fixture.commit_time("new:after-high-water").await, None);
    let next = fixture
        .coordinator
        .reconcile_admissions_bounded(/*limit*/ 4, &fixture.clock)
        .await
        .expect("next round includes the new key");
    assert_eq!(next.inspected, 4);
    assert_eq!(next.committed_unfinalized, 1);
    assert!(next.round_complete);
    let cursor = fixture.cursor().await.expect("cursor");
    assert_eq!((cursor.0, cursor.1, cursor.2), (2, 4, 4));
}

#[tokio::test]
async fn reopen_continues_cursor_and_preserves_known_historical_commit_time() {
    let fixture = Fixture::new().await;
    for key in ["pending:one", "pending:two"] {
        fixture.reserve(key, &fixture.publication(key)).await;
    }
    fixture
        .coordinator
        .publish_verified_checkpoint(
            "known:commit",
            &fixture.publication("known:commit"),
            NOW + 500,
            NOW,
        )
        .await
        .expect("real fully finalized publication");
    let original_time = fixture.commit_time("known:commit").await;
    assert_eq!(original_time, Some(i64::try_from(NOW).expect("time")));
    fixture
        .coordinator
        .reconcile_admissions_bounded(/*limit*/ 1, &fixture.clock)
        .await
        .expect("first page");
    let cursor = fixture.cursor().await;
    let reopened = fixture.reopen().await;
    assert_eq!(fixture.cursor().await, cursor);
    fixture.clock.0.store((NOW + 5) * 1_000, Ordering::SeqCst);
    let next = reopened
        .reconcile_admissions_bounded(/*limit*/ 2, &fixture.clock)
        .await
        .expect("continue, do not reset");
    assert_eq!(next.inspected, 2);
    assert_eq!(next.no_artifact, 1);
    assert_eq!(next.already_committed, 1);
    assert!(next.round_complete);
    assert_eq!(fixture.commit_time("known:commit").await, original_time);
}

#[tokio::test]
async fn fresh_structural_negative_is_durably_quarantined_once() {
    let mut fixture = Fixture::new().await;
    let publication = fixture.publication("damaged:commit");
    fixture.reserve("damaged:commit", &publication).await;
    // Retain the genuine signed source owner and its directory for the full
    // test while the separate old database goes through the real migration.
    let _source_owner = fixture.use_original_structural_negative().await;
    let first = fixture
        .coordinator
        .reconcile_admissions_bounded(/*limit*/ 1, &fixture.clock)
        .await
        .expect("record actual quarantine");
    assert_eq!(first.terminal_failure, 1);
    assert_eq!(first.quarantined, 1);
    assert!(first.quarantine_present);
    let image = fixture.recovery_image("damaged:commit").await;
    assert_eq!(image.3, "quarantined");
    let reopened = fixture.reopen().await;
    fixture.clock.0.store((NOW + 2) * 1_000, Ordering::SeqCst);
    let second = reopened
        .reconcile_admissions_bounded(/*limit*/ 1, &fixture.clock)
        .await
        .expect("retained hold");
    assert_eq!(second.inspected, 1);
    assert_eq!(second.quarantined, 0);
    assert!(second.quarantine_present);
    assert_eq!(fixture.recovery_image("damaged:commit").await, image);
    assert!(matches!(
        reopened.reconcile_startup_with_clock(&fixture.clock).await,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Corrupt(_)
        )),
    ));
    assert_eq!(fixture.recovery_image("damaged:commit").await, image);
}

#[tokio::test]
async fn admission_recovery_rejects_original_lease_equality_without_progress() {
    let fixture = Fixture::new().await;
    fixture
        .reserve("pending", &fixture.publication("pending"))
        .await;
    fixture
        .clock
        .0
        .store(LEASE_EXPIRES * 1_000, Ordering::SeqCst);
    assert!(matches!(
        fixture
            .coordinator
            .reconcile_admissions_bounded(/*limit*/ 1, &fixture.clock)
            .await,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Conflict(_)
        )),
    ));
    assert_eq!(fixture.cursor().await, None);
    assert_eq!(fixture.commit_time("pending").await, None);
}

#[tokio::test]
async fn admission_recovery_rejects_full_millisecond_rollback() {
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
    let fixture = Fixture::new().await;
    fixture
        .reserve("pending", &fixture.publication("pending"))
        .await;
    let clock = RollbackClock(AtomicUsize::new(0));
    assert!(matches!(
        fixture
            .coordinator
            .reconcile_admissions_bounded(/*limit*/ 1, &clock)
            .await,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::ClockRollback
        )),
    ));
    assert_eq!(clock.0.load(Ordering::SeqCst), 2);
    assert_eq!(fixture.cursor().await, None);
    assert_eq!(fixture.commit_time("pending").await, None);
}

#[tokio::test]
async fn admission_recovery_rechecks_lease_after_real_writer_wait() {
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
    let fixture = Fixture::new().await;
    fixture
        .reserve("pending", &fixture.publication("pending"))
        .await;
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
        .open_durable_evidence_pool(&fixture.directory.path().join("recovery.db"))
        .await
        .expect("independent FULL writer");
    let mut writer = writer_pool.acquire().await.expect("connection");
    sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *writer)
        .await
        .expect("hold writer");
    let mut recovery = Box::pin(
        fixture
            .coordinator
            .reconcile_admissions_bounded(/*limit*/ 1, &clock),
    );
    // The facade samples before its awaited manifest check; sample two is
    // the raw reconciler's pre-BEGIN boundary. Earlier Pending is insufficient.
    std::future::poll_fn(|context| {
        assert!(matches!(
            std::future::Future::poll(recovery.as_mut(), context),
            std::task::Poll::Pending,
        ));
        let samples = clock.samples.load(Ordering::SeqCst);
        if samples == 2 {
            std::task::Poll::Ready(())
        } else {
            assert_eq!(samples, 1);
            std::task::Poll::Pending
        }
    })
    .await;
    std::future::poll_fn(|context| {
        assert!(matches!(
            std::future::Future::poll(recovery.as_mut(), context),
            std::task::Poll::Pending,
        ));
        assert_eq!(clock.samples.load(Ordering::SeqCst), 2);
        std::task::Poll::Ready(())
    })
    .await;
    tokio::task::yield_now().await;
    std::future::poll_fn(|context| {
        assert!(matches!(
            std::future::Future::poll(recovery.as_mut(), context),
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
        .expect("release at equality");
    assert!(matches!(
        recovery.await,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Conflict(_)
        )),
    ));
    assert!(clock.samples.load(Ordering::SeqCst) > 2);
    drop(writer);
    writer_pool.close().await;
    assert_eq!(fixture.cursor().await, None);
    assert_eq!(fixture.commit_time("pending").await, None);
}

#[tokio::test]
async fn immutable_order_and_cursor_progress_reject_rewrites() {
    let fixture = Fixture::new().await;
    for key in ["original:one", "original:two"] {
        fixture.reserve(key, &fixture.publication(key)).await;
    }
    assert!(
        sqlx::query("UPDATE compaction_admission_sequence_v4 SET sequence = sequence + 10",)
            .execute(fixture.pool())
            .await
            .is_err()
    );
    assert!(
        sqlx::query("DELETE FROM compaction_admission_sequence_v4")
            .execute(fixture.pool())
            .await
            .is_err()
    );
    fixture
        .coordinator
        .reconcile_admissions_bounded(/*limit*/ 1, &fixture.clock)
        .await
        .expect("initial progress");
    let before = fixture.cursor().await;
    assert!(
        sqlx::query("UPDATE compaction_admission_scan_v4 SET last_sequence = 0")
            .execute(fixture.pool())
            .await
            .is_err()
    );
    assert!(
        sqlx::query("UPDATE compaction_admission_scan_v4 SET high_sequence = high_sequence + 1",)
            .execute(fixture.pool())
            .await
            .is_err()
    );
    assert!(
        sqlx::query("DELETE FROM compaction_admission_scan_v4")
            .execute(fixture.pool())
            .await
            .is_err()
    );
    assert_eq!(fixture.cursor().await, before);
    let next = fixture
        .coordinator
        .reconcile_admissions_bounded(/*limit*/ 1, &fixture.clock)
        .await
        .expect("original exact order is intact");
    assert_eq!(next.inspected, 1);
    assert!(next.round_complete);
}

#[tokio::test]
async fn bounds_and_empty_owner_round_do_not_invent_operation_records() {
    let fixture = Fixture::new().await;
    for limit in [0, 1_001] {
        assert!(matches!(
            fixture
                .coordinator
                .reconcile_admissions_bounded(limit, &fixture.clock)
                .await,
            Err(CompactionCoordinatorErrorV2::Invalid(_)),
        ));
    }
    assert_eq!(fixture.cursor().await, None);
    for expected_round in [1, 2] {
        let summary = fixture
            .coordinator
            .reconcile_admissions_bounded(/*limit*/ 1, &fixture.clock)
            .await
            .expect("empty round");
        assert_eq!(summary.inspected, 0);
        assert!(summary.round_complete);
        assert!(!summary.quarantine_present);
        let cursor = fixture.cursor().await.expect("durable empty-round cursor");
        assert_eq!((cursor.0, cursor.1, cursor.2), (expected_round, 0, 0));
    }
    let count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM compaction_publication_admissions_v2")
            .fetch_one(fixture.pool())
            .await
            .expect("original records");
    assert_eq!(count, 0);
}
