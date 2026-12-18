//! Ordinary product calls and exact durable images for the private journal.
//! A journal record is metadata; these fixtures still use genuinely signed
//! publications and the current fenced coordinator for every business write.

use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_types::StableId;
use tempfile::TempDir;

use super::*;
use crate::durable_v2::MemoryCheckpointCoordinatorV2 as PublicCoordinator;
use crate::durable_v2::product_e2e_tests::ProductTrustFixture;
use crate::durable_v2::product_e2e_tests::sealed_publication;

const NOW: u64 = 1_800_000_000;
const RETAIN_UNTIL: u64 = NOW + 5;
const LEASE_EXPIRES: u64 = NOW + 60;
const KEY: &str = "operation:journal:first";

struct Clock(AtomicU64);

impl AuthorityClock for Clock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(self.0.load(Ordering::SeqCst))
    }
}

struct Fixture {
    directory: TempDir,
    url: String,
    trust: ProductTrustFixture,
    owner: PublicCoordinator,
    publication: VerifiedCompactionPublicationV1,
    clock: Clock,
}

impl Fixture {
    async fn new() -> Self {
        let directory = TempDir::new().expect("private journal fixture");
        let url = format!("sqlite://{}", directory.path().join("journal.db").display());
        let owner_id = StableId::new("agent:journal:owner").expect("owner");
        let trust = ProductTrustFixture::new(&owner_id);
        let owner = PublicCoordinator::open(
            &url,
            owner_id.as_str(),
            trust.root.verifying_key().to_bytes(),
            &trust.manifest_bytes,
            "lease:journal",
            /*lease_epoch*/ 1,
            LEASE_EXPIRES,
            NOW,
        )
        .await
        .expect("genuine signed owner");
        let publication = sealed_publication(
            &trust,
            &["memory:journal:first"],
            /*compact_generation*/ 1,
            /*checkpoint_generation*/ 1,
            /*predecessor*/ None,
            "journal-first",
        );
        Self {
            directory,
            url,
            trust,
            owner,
            publication,
            clock: Clock(AtomicU64::new(NOW * 1_000 + 500)),
        }
    }

    fn raw(&self) -> &MemoryCheckpointCoordinatorV2 {
        &self.owner.inner.inner
    }
    fn pool(&self) -> &SqlitePool {
        &self.raw().metadata
    }
    fn checkpoint(&self) -> Digest32 {
        self.publication.candidate().checkpoint().checkpoint_digest
    }

    async fn publish(&self, key: &str) -> CompactionPublicationReceiptV2 {
        self.owner
            .publish_verified_checkpoint_with_clock(
                key,
                &self.publication,
                RETAIN_UNTIL,
                &self.clock,
            )
            .await
            .expect("genuine clocked product publication")
    }

    async fn reserve(&self) -> MutationAttemptV4 {
        let raw = self.raw();
        raw.inner
            .validate_publication(&self.publication, RETAIN_UNTIL, NOW)
            .expect("sealed preflight");
        let fence = raw.publication_fence(NOW);
        let context = MutationFenceContextV1::new(
            raw.owner_id(),
            fence.root_key_digest,
            fence.manifest_digest,
            fence.lease_token_digest,
            fence.lease_epoch,
            NOW,
        )
        .expect("real live mutation fence");
        reserve_publication(
            &raw.metadata,
            &context,
            KEY,
            &self.publication,
            RETAIN_UNTIL,
            &raw.inner,
        )
        .await
        .expect("actual durable reservation boundary")
    }

    async fn artifact(&self) -> CompactionPublicationReceiptV2 {
        let attempt = self.reserve().await;
        self.raw()
            .inner
            .publish_verified_checkpoint(
                KEY,
                &self.publication,
                RETAIN_UNTIL,
                self.raw().publication_fence(NOW),
                &attempt,
            )
            .await
            .expect("actual artifact transaction before finalization")
    }

    async fn reopen(&self, url: &str) -> PublicCoordinator {
        PublicCoordinator::open(
            url,
            self.owner.owner_id(),
            self.trust.root.verifying_key().to_bytes(),
            &self.trust.manifest_bytes,
            "lease:journal",
            /*lease_epoch*/ 1,
            LEASE_EXPIRES,
            NOW + 1,
        )
        .await
        .expect("same root and live lease after reopen")
    }

    async fn settle(&self) {
        self.owner
            .revoke_checkpoint(
                self.checkpoint(),
                Digest32::of_bytes(b"original journal reason"),
                NOW + 1,
            )
            .await
            .expect("real revocation");
        while let Some(event) = self
            .owner
            .claim_next_outbox(NOW + 2, "journal-settlement")
            .await
            .expect("real claim")
        {
            self.owner
                .complete_outbox(&event, NOW + 3)
                .await
                .expect("actual acknowledgement");
        }
        self.clock
            .0
            .store((NOW + 10) * 1_000 + 500, Ordering::SeqCst);
    }
}

#[derive(Debug, Eq, PartialEq)]
struct JournalImage {
    keys: Vec<String>,
    attempts: Vec<String>,
    publications: Vec<String>,
}

async fn journal_image(pool: &SqlitePool) -> JournalImage {
    JournalImage {
        keys: sqlx::query_scalar(
            "SELECT json_array(owner_id, operation_id, operation_kind, target_digest, auxiliary_digest,
                    origin_version, management, legacy_terminal_at_unix_seconds, journal_owner_id, journal_operation_id)
             FROM compaction_mutation_keys_v4 ORDER BY owner_id, operation_id",
        ).fetch_all(pool).await.expect("all ten immutable key columns"),
        attempts: sqlx::query_scalar(
            "SELECT json_array(owner_id, operation_id, operation_kind, target_digest, auxiliary_digest,
                    root_key_digest, manifest_digest, lease_token_digest, lease_epoch,
                    execution_now_unix_seconds, guard_revision, state, committed_at_unix_seconds)
             FROM compaction_mutation_fences_v4 ORDER BY owner_id, operation_id",
        ).fetch_all(pool).await.expect("all thirteen journal columns"),
        publications: sqlx::query_scalar(
            "SELECT json_array(owner_id, idempotency_key, request_digest, archive_digest, scope_id, purpose_id,
                    generation, payload_digest, candidate_digest, evaluation_digest, proof_digest, checkpoint_digest,
                    selector_key_id, selector_trust_epoch, generator_key_id, generator_trust_epoch,
                    tokenizer_key_id, tokenizer_trust_epoch, evaluator_key_id, evaluator_trust_epoch,
                    retain_source_until_unix_seconds)
             FROM compaction_publication_mutations_v4 ORDER BY owner_id, idempotency_key",
        ).fetch_all(pool).await.expect("all twenty-one original publication columns"),
    }
}

async fn admission_image(pool: &SqlitePool) -> Vec<String> {
    sqlx::query_scalar(
        "SELECT json_array(owner_id, idempotency_key, request_digest, archive_digest, checkpoint_digest,
                root_key_digest, manifest_digest, publication_digest, state, retain_source_until_unix_seconds,
                reserved_at_unix_seconds, committed_at_unix_seconds, released_at_unix_seconds)
         FROM compaction_publication_admissions_v2 ORDER BY owner_id, idempotency_key",
    ).fetch_all(pool).await.expect("all thirteen original admission columns")
}

#[tokio::test]
async fn product_publication_reopen_and_replay_keep_the_complete_terminal_journal() {
    let fixture = Fixture::new().await;
    let receipt = fixture.publish(KEY).await;
    let before = journal_image(fixture.pool()).await;
    let admission = admission_image(fixture.pool()).await;
    assert_eq!(before.keys.len(), 1);
    assert_eq!(before.attempts.len(), 1);
    assert_eq!(before.publications.len(), 1);
    let terminal: (String, i64, i64) = sqlx::query_as(
        "SELECT state, committed_at_unix_seconds, guard_revision FROM compaction_mutation_fences_v4
         WHERE owner_id = ? AND operation_id = ?",
    )
    .bind(fixture.owner.owner_id())
    .bind(KEY)
    .fetch_one(fixture.pool())
    .await
    .expect("actual terminal row");
    assert_eq!(terminal, ("committed".to_owned(), NOW as i64, 2));
    let reopened = fixture.reopen(&fixture.url).await;
    fixture.clock.0.store((NOW + 2) * 1_000, Ordering::SeqCst);
    let repeated = reopened
        .publish_verified_checkpoint_with_clock(
            KEY,
            &fixture.publication,
            RETAIN_UNTIL,
            &fixture.clock,
        )
        .await
        .expect("read-only exact terminal retry");
    assert_eq!(repeated.publication_digest, receipt.publication_digest);
    assert_eq!(repeated.checkpoint_digest, receipt.checkpoint_digest);
    assert_eq!(journal_image(fixture.pool()).await, before);
    assert_eq!(admission_image(fixture.pool()).await, admission);
}

#[tokio::test]
async fn real_revocation_and_release_keep_original_event_and_success_times() {
    let fixture = Fixture::new().await;
    fixture.publish(KEY).await;
    fixture.settle().await;
    fixture
        .owner
        .release_source_retention_with_clock(fixture.checkpoint(), &fixture.clock)
        .await
        .expect("settled retention release");
    let before = journal_image(fixture.pool()).await;
    let admission = admission_image(fixture.pool()).await;
    let times: Vec<(String, i64)> = sqlx::query_as(
        "SELECT operation_kind, committed_at_unix_seconds FROM compaction_mutation_fences_v4 ORDER BY operation_kind",
    ).fetch_all(fixture.pool()).await.expect("three actual terminal operations");
    assert_eq!(
        times,
        vec![
            ("publish-checkpoint".to_owned(), NOW as i64),
            ("release-retention".to_owned(), (NOW + 10) as i64),
            ("revoke-checkpoint".to_owned(), (NOW + 1) as i64),
        ]
    );
    let event_before: Vec<(String, i64)> = sqlx::query_as(
        "SELECT revocation_digest, revoked_at_unix_seconds FROM compaction_checkpoint_revocations",
    )
    .fetch_all(fixture.pool())
    .await
    .expect("original revocation facts");
    fixture.clock.0.store((NOW + 11) * 1_000, Ordering::SeqCst);
    fixture
        .owner
        .revoke_checkpoint_with_clock(
            fixture.checkpoint(),
            Digest32::of_bytes(b"original journal reason"),
            NOW + 1,
            &fixture.clock,
        )
        .await
        .expect("settled revocation retry");
    fixture
        .owner
        .release_source_retention_with_clock(fixture.checkpoint(), &fixture.clock)
        .await
        .expect("known release retry");
    assert_eq!(journal_image(fixture.pool()).await, before);
    assert_eq!(admission_image(fixture.pool()).await, admission);
    let event_after: Vec<(String, i64)> = sqlx::query_as(
        "SELECT revocation_digest, revoked_at_unix_seconds FROM compaction_checkpoint_revocations",
    )
    .fetch_all(fixture.pool())
    .await
    .expect("same event facts");
    assert_eq!(event_after, event_before);
}

#[tokio::test]
async fn original_key_artifact_recovery_completes_only_the_prepared_journal() {
    let fixture = Fixture::new().await;
    let receipt = fixture.artifact().await;
    let state: (String, Option<i64>) = sqlx::query_as(
        "SELECT state, committed_at_unix_seconds FROM compaction_mutation_fences_v4 WHERE operation_id = ?",
    ).bind(KEY).fetch_one(fixture.pool()).await.expect("pending journal");
    assert_eq!(state, ("prepared".to_owned(), None));
    assert_eq!(
        fixture
            .owner
            .query_operation(KEY, &fixture.clock)
            .await
            .expect("actual artifact query"),
        CompactionOperationStatusV1::CommittedUnfinalized {
            checkpoint_digest: fixture.checkpoint(),
            publication_digest: receipt.publication_digest,
        }
    );
    let selection = fixture
        .owner
        .recover_current_checkpoint("scope:e2e", "purpose:e2e", NOW + 1)
        .await
        .expect("ordinary exact recovery")
        .expect("published selection");
    assert_eq!(selection.checkpoint_digest(), fixture.checkpoint());
    let terminal: (String, i64) = sqlx::query_as(
        "SELECT state, committed_at_unix_seconds FROM compaction_mutation_fences_v4 WHERE operation_id = ?",
    ).bind(KEY).fetch_one(fixture.pool()).await.expect("completed journal");
    assert_eq!(terminal, ("committed".to_owned(), (NOW + 1) as i64));
    assert_eq!(
        fixture
            .owner
            .query_operation(KEY, &fixture.clock)
            .await
            .expect("terminal query"),
        CompactionOperationStatusV1::Committed {
            checkpoint_digest: fixture.checkpoint(),
            publication_digest: receipt.publication_digest,
        }
    );
}

#[tokio::test]
async fn bounded_admission_recovery_completes_the_same_journal_and_original_key() {
    let fixture = Fixture::new().await;
    let receipt = fixture.artifact().await;
    fixture.clock.0.store((NOW + 1) * 1_000, Ordering::SeqCst);
    let summary = fixture
        .owner
        .reconcile_admissions_bounded(/*limit*/ 1, &fixture.clock)
        .await
        .expect("actual bounded recovery pass");
    assert_eq!(summary.committed_unfinalized, 1);
    assert_eq!(
        fixture
            .owner
            .query_operation(KEY, &fixture.clock)
            .await
            .expect("original operation"),
        CompactionOperationStatusV1::Committed {
            checkpoint_digest: fixture.checkpoint(),
            publication_digest: receipt.publication_digest,
        }
    );
    let state: (String, i64) = sqlx::query_as(
        "SELECT state, committed_at_unix_seconds FROM compaction_mutation_fences_v4 WHERE operation_id = ?",
    ).bind(KEY).fetch_one(fixture.pool()).await.expect("journal agrees with actual finalization");
    assert_eq!(state, ("committed".to_owned(), (NOW + 1) as i64));
}

#[tokio::test]
async fn a_refreshed_attempt_rejects_the_original_private_artifact_handle() {
    let fixture = Fixture::new().await;
    let first = fixture.reserve().await;
    let second = fixture.reserve().await;
    assert_ne!(first, second);
    let before = journal_image(fixture.pool()).await;
    let rejected = fixture
        .raw()
        .inner
        .publish_verified_checkpoint(
            KEY,
            &fixture.publication,
            RETAIN_UNTIL,
            fixture.raw().publication_fence(NOW),
            &first,
        )
        .await;
    assert!(matches!(
        rejected,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Conflict(_)
        ))
    ));
    assert_eq!(journal_image(fixture.pool()).await, before);
    assert_eq!(
        fixture
            .owner
            .query_operation(KEY, &fixture.clock)
            .await
            .expect("still reserved"),
        CompactionOperationStatusV1::Reserved {
            checkpoint_digest: fixture.checkpoint()
        }
    );
    fixture
        .raw()
        .inner
        .publish_verified_checkpoint(
            KEY,
            &fixture.publication,
            RETAIN_UNTIL,
            fixture.raw().publication_fence(NOW),
            &second,
        )
        .await
        .expect("same artifact under the current exact handle");
}

#[tokio::test]
async fn owner_operation_namespace_rejects_cross_kind_reuse_without_effect_writes() {
    let fixture = Fixture::new().await;
    // Deliberately use the original release operation namespace as the public
    // publication key. A same-owner key may not silently acquire another kind.
    let key = Digest32::of_parts(&[
        b"hepta.compaction.release-operation.v1\0",
        fixture.owner.owner_id().as_bytes(),
        fixture.checkpoint().as_array(),
    ])
    .to_string();
    fixture.publish(&key).await;
    fixture.settle().await;
    let before = journal_image(fixture.pool()).await;
    let admission = admission_image(fixture.pool()).await;
    let result = fixture
        .owner
        .release_source_retention_with_clock(fixture.checkpoint(), &fixture.clock)
        .await;
    assert!(matches!(
        result,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Conflict(_)
        ))
    ));
    assert_eq!(journal_image(fixture.pool()).await, before);
    assert_eq!(admission_image(fixture.pool()).await, admission);
}

#[path = "mutation_journal_legacy_tests.rs"]
mod legacy;

#[path = "mutation_transaction_tests.rs"]
mod transaction_tests;
