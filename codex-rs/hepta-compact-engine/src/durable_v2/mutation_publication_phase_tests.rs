//! Real transaction-phase observations for the explicit mutation clock route.
//! The private one-connection fixture pool retains the production FULL opener.

use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_types::StableId;
use codex_state::SqliteConfig;
use sqlx::sqlite::SqlitePoolOptions;
use tempfile::TempDir;

use super::*;
use crate::durable_v2::MemoryCheckpointCoordinatorV2 as PublicCoordinator;
use crate::durable_v2::product_e2e_tests::ProductTrustFixture;
use crate::durable_v2::product_e2e_tests::sealed_publication;

const NOW: u64 = 1_800_000_000;
const LEASE_EXPIRES: u64 = NOW + 60;
const KEY: &str = "operation:mutation-phase:first";

#[derive(Clone, Copy, Debug)]
enum Phase {
    Reserve,
    Artifact,
    Finalize,
}

impl Phase {
    fn probe_table(self) -> &'static str {
        match self {
            Self::Reserve => "mutation_reserved_probe",
            Self::Artifact => "mutation_artifact_probe",
            Self::Finalize => "mutation_finalized_probe",
        }
    }
}

struct WriteObservedClock {
    write_seen: AtomicBool,
    writes: AtomicUsize,
    samples_after_write: AtomicUsize,
    fail_after_samples: usize,
}

impl AuthorityClock for WriteObservedClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        if self.write_seen.load(Ordering::SeqCst) {
            let observed = self.samples_after_write.fetch_add(1, Ordering::SeqCst) + 1;
            if observed >= self.fail_after_samples {
                return Ok(LEASE_EXPIRES * 1_000);
            }
        }
        Ok(NOW * 1_000 + 500)
    }
}

type AdmissionPhaseImage = (String, String, Option<String>, Option<i64>, i64);

#[derive(Debug, Eq, PartialEq)]
struct PhaseFacts {
    admissions: Vec<AdmissionPhaseImage>,
    checkpoints: Vec<(String, String)>,
    outbox: Vec<(String, String, String, i64)>,
    nonce_count: i64,
}

async fn facts(pool: &SqlitePool) -> PhaseFacts {
    PhaseFacts {
        admissions: sqlx::query_as(
            "SELECT idempotency_key, state, publication_digest, committed_at_unix_seconds, reserved_at_unix_seconds
             FROM compaction_publication_admissions_v2 ORDER BY owner_id, idempotency_key",
        ).fetch_all(pool).await.expect("admission phase facts"),
        checkpoints: sqlx::query_as(
            "SELECT checkpoint_digest, publication_digest FROM compaction_checkpoints ORDER BY owner_id, checkpoint_digest",
        ).fetch_all(pool).await.expect("committed artifact facts"),
        outbox: sqlx::query_as(
            "SELECT event_id, publication_digest, state, attempt_count FROM compaction_outbox ORDER BY owner_id, event_id",
        ).fetch_all(pool).await.expect("outbox phase facts"),
        nonce_count: sqlx::query_scalar("SELECT COUNT(*) FROM compaction_nonce_reservations_v2")
            .fetch_one(pool).await.expect("nonce facts"),
    }
}

async fn phase_boundary(phase: Phase, after_commit: bool) {
    let directory = TempDir::new().expect("private phase fixture");
    let owner_id = StableId::new("agent:mutation-phase:owner").expect("owner");
    let trust = ProductTrustFixture::new(&owner_id);
    let path = directory.path().join("phases.db");
    let url = format!("sqlite://{}", path.display());
    let mut owner = MemoryCheckpointCoordinatorV2::open_with_manifest_chain(
        &url,
        owner_id.as_str(),
        trust.root.verifying_key().to_bytes(),
        std::slice::from_ref(&trust.manifest_bytes),
        "lease:mutation-phase",
        /*lease_epoch*/ 1,
        LEASE_EXPIRES,
        NOW,
    )
    .await
    .expect("real original coordinator");
    let publication = sealed_publication(
        &trust,
        &["memory:mutation-phase:a"],
        /*compact_generation*/ 1,
        /*checkpoint_generation*/ 1,
        None,
        "mutation-phase",
    );
    let checkpoint = publication.candidate().checkpoint().checkpoint_digest;
    let pool = SqliteConfig::open_existing_lazy_durable_evidence_url(
        &url,
        SqlitePoolOptions::new().max_connections(1),
    )
    .expect("private FULL single-connection pool");
    sqlx::raw_sql(
        "CREATE TABLE mutation_reserved_probe (id INTEGER PRIMARY KEY, operation TEXT NOT NULL);
         CREATE TABLE mutation_artifact_probe (id INTEGER PRIMARY KEY, checkpoint TEXT NOT NULL);
         CREATE TABLE mutation_finalized_probe (id INTEGER PRIMARY KEY, operation TEXT NOT NULL);
         CREATE TRIGGER observe_mutation_reservation AFTER INSERT ON compaction_publication_admissions_v2
         BEGIN INSERT INTO mutation_reserved_probe(operation) VALUES (NEW.idempotency_key); END;
         CREATE TRIGGER observe_mutation_artifact AFTER INSERT ON compaction_checkpoints
         BEGIN INSERT INTO mutation_artifact_probe(checkpoint) VALUES (NEW.checkpoint_digest); END;
         CREATE TRIGGER observe_mutation_finalization AFTER UPDATE OF state ON compaction_publication_admissions_v2
         WHEN OLD.state = 'reserved' AND NEW.state = 'committed'
         BEGIN INSERT INTO mutation_finalized_probe(operation) VALUES (NEW.idempotency_key); END;",
    ).execute(&pool).await.expect("ordinary transactional phase observers");
    let clock = Arc::new(WriteObservedClock {
        write_seen: AtomicBool::new(false),
        writes: AtomicUsize::new(0),
        samples_after_write: AtomicUsize::new(0),
        fail_after_samples: if after_commit { 2 } else { 1 },
    });
    let observed_clock = Arc::clone(&clock);
    let mut connection = pool.acquire().await.expect("actual single connection");
    connection
        .lock_handle()
        .await
        .expect("SQLite update hook")
        .set_update_hook(move |change| {
            if change.table == phase.probe_table() {
                observed_clock.writes.fetch_add(1, Ordering::SeqCst);
                observed_clock.write_seen.store(true, Ordering::SeqCst);
            }
        });
    drop(connection);
    // These two private cfg(test) setters only select the ordinary fixture
    // pool. The actual reservation/artifact/finalization bodies are unchanged.
    owner.metadata = pool.clone();
    owner.inner.replace_mutation_test_pool(pool.clone());
    let mut operation_clock = ClaimOperationClockV3::authority(clock.as_ref());
    operation_clock
        .sample_seconds()
        .expect("begin explicit operation clock");
    let result = owner
        .publish_verified_checkpoint_with_clock(KEY, &publication, NOW + 500, &mut operation_clock)
        .await;
    assert!(matches!(
        result,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Conflict(_)
        ))
    ));
    assert_eq!(
        clock.writes.load(Ordering::SeqCst),
        1,
        "target phase must really write before the injected boundary"
    );
    assert_eq!(
        clock.samples_after_write.load(Ordering::SeqCst),
        clock.fail_after_samples
    );

    let before_query = facts(&pool).await;
    let admission_exists = !matches!((phase, after_commit), (Phase::Reserve, false));
    let artifact_exists = matches!(
        (phase, after_commit),
        (Phase::Artifact, true) | (Phase::Finalize, _)
    );
    let finalized = matches!((phase, after_commit), (Phase::Finalize, true));
    assert_eq!(before_query.admissions.len(), usize::from(admission_exists));
    assert_eq!(before_query.checkpoints.len(), usize::from(artifact_exists));
    if admission_exists {
        let admission = &before_query.admissions[0];
        assert_eq!(admission.0, KEY);
        assert_eq!(
            admission.1,
            if finalized { "committed" } else { "reserved" }
        );
        assert_eq!(admission.3, finalized.then_some(NOW as i64));
        assert_eq!(admission.4, NOW as i64);
        assert_eq!(admission.2.is_some(), finalized);
        assert!(before_query.nonce_count > 0);
    } else {
        assert_eq!(before_query.nonce_count, 0);
    }
    assert_eq!(before_query.outbox.is_empty(), !artifact_exists);

    // The operation returned an error, so no publication is replayed. Acquire
    // a legitimate successor owner after the actual original lease endpoint,
    // then ask the public read-only API about the same original operation key.
    let reopened = PublicCoordinator::open_with_manifest_chain(
        &url,
        owner_id.as_str(),
        trust.root.verifying_key().to_bytes(),
        std::slice::from_ref(&trust.manifest_bytes),
        "lease:mutation-phase:successor",
        /*lease_epoch*/ 2,
        LEASE_EXPIRES + 60,
        LEASE_EXPIRES,
    )
    .await
    .expect("legitimate successor owner after original expiry");
    let status = reopened
        .query_operation(KEY, clock.as_ref())
        .await
        .expect("resolve exact original key");
    match (admission_exists, artifact_exists, finalized) {
        (false, false, false) => assert_eq!(status, CompactionOperationStatusV1::Absent),
        (true, false, false) => assert_eq!(
            status,
            CompactionOperationStatusV1::Reserved {
                checkpoint_digest: checkpoint
            }
        ),
        (true, true, false) => {
            let publication_digest = before_query.checkpoints[0]
                .1
                .parse()
                .expect("durable publication digest");
            assert_eq!(
                status,
                CompactionOperationStatusV1::CommittedUnfinalized {
                    checkpoint_digest: checkpoint,
                    publication_digest
                }
            );
        }
        (true, true, true) => {
            let publication_digest = before_query.checkpoints[0]
                .1
                .parse()
                .expect("durable publication digest");
            assert_eq!(
                status,
                CompactionOperationStatusV1::Committed {
                    checkpoint_digest: checkpoint,
                    publication_digest
                }
            );
        }
        _ => panic!("invalid ordinary phase expectation"),
    }
    assert_eq!(
        facts(&pool).await,
        before_query,
        "status lookup must not replay or finalize the original mutation"
    );
}

#[tokio::test]
async fn reservation_precommit_expiry_does_not_publish_a_final_success() {
    phase_boundary(Phase::Reserve, /*after_commit*/ false).await;
}

#[tokio::test]
async fn reservation_postcommit_expiry_resolves_the_original_key_without_replay() {
    phase_boundary(Phase::Reserve, /*after_commit*/ true).await;
}

#[tokio::test]
async fn artifact_precommit_expiry_does_not_publish_a_final_success() {
    phase_boundary(Phase::Artifact, /*after_commit*/ false).await;
}

#[tokio::test]
async fn artifact_postcommit_expiry_resolves_the_original_key_without_replay() {
    phase_boundary(Phase::Artifact, /*after_commit*/ true).await;
}

#[tokio::test]
async fn finalization_precommit_expiry_does_not_publish_a_final_success() {
    phase_boundary(Phase::Finalize, /*after_commit*/ false).await;
}

#[tokio::test]
async fn finalization_postcommit_expiry_resolves_the_original_key_without_replay() {
    phase_boundary(Phase::Finalize, /*after_commit*/ true).await;
}
