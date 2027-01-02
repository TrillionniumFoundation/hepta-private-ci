use super::*;
use crate::durable_v2::MemoryCheckpointCoordinatorV2 as PublicCoordinator;
use crate::durable_v2::product_e2e_tests::ProductTrustFixture;
use crate::durable_v2::product_e2e_tests::sealed_publication;
use ed25519_dalek::Signer;
use tempfile::TempDir;

const NOW: u64 = 1_800_000_000;
const OWNER: &str = "owner:current-read";

struct Fixture {
    _temp: TempDir,
    url: String,
    trust: ProductTrustFixture,
    private_owner: MemoryCheckpointCoordinatorV2,
    reader: PublicCoordinator,
    observer: SqlitePool,
}

impl Fixture {
    async fn new(lease_expires: u64) -> Self {
        let temp = TempDir::new().expect("temporary owner directory");
        let url = format!("sqlite://{}", temp.path().join("current.db").display());
        let owner = codex_hepta_types::StableId::new(OWNER).expect("owner id");
        let trust = ProductTrustFixture::new(&owner);
        let private_owner = MemoryCheckpointCoordinatorV2::open_with_manifest_chain(
            &url,
            OWNER,
            trust.root.verifying_key().to_bytes(),
            std::slice::from_ref(&trust.manifest_bytes),
            "lease:current-read",
            1,
            lease_expires,
            NOW,
        )
        .await
        .expect("open the existing fenced owner");
        // The public facade uses the same owner, lease token and epoch. It does
        // not introduce another writer or bypass the guarded/final layers.
        let reader = PublicCoordinator::open_with_manifest_chain(
            &url,
            OWNER,
            trust.root.verifying_key().to_bytes(),
            std::slice::from_ref(&trust.manifest_bytes),
            "lease:current-read",
            1,
            lease_expires,
            NOW,
        )
        .await
        .expect("open the public owner facade");
        let observer = open_pool(&url).await.expect("open state observer");
        Self {
            _temp: temp,
            url,
            trust,
            private_owner,
            reader,
            observer,
        }
    }

    fn publication(&self) -> VerifiedCompactionPublicationV1 {
        sealed_publication(&self.trust, &["memory:current"], 1, 1, None, "current")
    }

    async fn publish(&self) -> CompactionPublicationReceiptV2 {
        self.reader
            .publish_verified_checkpoint("current", &self.publication(), NOW + 500, NOW)
            .await
            .expect("publish a committed checkpoint")
    }

    async fn publish_without_finalizing_admission(&self) -> CompactionPublicationReceiptV2 {
        let publication = self.publication();
        let fence = self.private_owner.publication_fence(NOW);
        self.private_owner
            .inner
            .validate_publication(&publication, NOW + 500, NOW)
            .expect("original publication preflight");
        let context = MutationFenceContextV1::new(
            OWNER,
            fence.root_key_digest,
            fence.manifest_digest,
            fence.lease_token_digest,
            fence.lease_epoch,
            fence.now_unix_seconds,
        )
        .expect("original publication fence context");
        let mutation = reserve_publication(
            &self.private_owner.metadata,
            &context,
            "current",
            &publication,
            NOW + 500,
            &self.private_owner,
        )
        .await
        .expect("original admission reservation");
        // Stop at the real crash boundary: the inner atomic checkpoint/outbox
        // commit succeeded, but finalize_publication has not been called.
        self.private_owner
            .inner
            .publish_verified_checkpoint("current", &publication, NOW + 500, fence, &mutation)
            .await
            .expect("original checkpoint commit before admission finalization")
    }

    fn successor_manifest(&self, revoke_evaluator: bool) -> Vec<u8> {
        let mut manifest = self.trust.registry.manifest().clone();
        manifest.sequence = 2;
        manifest.predecessor_manifest_digest = Some(self.trust.registry.manifest_digest());
        if revoke_evaluator {
            manifest
                .entries
                .iter_mut()
                .find(|entry| entry.enrollment.role == CompactionTrustRoleV1::Evaluator)
                .expect("the actual evaluator enrollment")
                .enrollment
                .revoked_at_unix_seconds = Some(NOW + 1);
        }
        manifest.signature = self
            .trust
            .root
            .sign(&manifest.signing_bytes().expect("successor signing bytes"))
            .to_bytes();
        manifest.encode().expect("successor manifest")
    }
}

#[derive(Debug, Eq, PartialEq)]
struct OwnerSnapshot {
    schema: Vec<(String, String, String, Option<String>)>,
    tables: Vec<(String, Vec<String>, Vec<Vec<String>>)>,
}

fn sql_identifier(name: &str) -> String {
    format!("\"{}\"", name.replace('"', "\"\""))
}

// Capture every application table and each exact SQLite value, including the
// complete outbox, admissions, lease, manifest, nonce and source-retention rows.
// No DDL, DML or schema/trigger disablement is used by this observer.
async fn snapshot(pool: &SqlitePool) -> OwnerSnapshot {
    let schema = sqlx::query_as(
        "SELECT type, name, tbl_name, sql FROM sqlite_schema
         WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name",
    )
    .fetch_all(pool)
    .await
    .expect("complete application schema");
    let names: Vec<String> = sqlx::query_scalar(
        "SELECT name FROM sqlite_schema
         WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name",
    )
    .fetch_all(pool)
    .await
    .expect("application tables");
    let mut tables = Vec::with_capacity(names.len());
    for name in names {
        let mut column_query = sqlx::QueryBuilder::<sqlx::Sqlite>::new("PRAGMA table_info(");
        column_query.push(sql_identifier(&name)).push(")");
        let columns: Vec<String> = column_query
            .build()
            .fetch_all(pool)
            .await
            .expect("application columns")
            .into_iter()
            .map(|row| row.try_get("name").expect("column name"))
            .collect();
        assert!(!columns.is_empty());
        let mut row_query = sqlx::QueryBuilder::<sqlx::Sqlite>::new("SELECT ");
        for (index, column) in columns.iter().enumerate() {
            if index != 0 {
                row_query.push(", ");
            }
            row_query
                .push("quote(")
                .push(sql_identifier(column))
                .push(")");
        }
        row_query.push(" FROM ").push(sql_identifier(&name));
        let mut rows: Vec<Vec<String>> = row_query
            .build()
            .fetch_all(pool)
            .await
            .expect("complete application rows")
            .into_iter()
            .map(|row| {
                (0..columns.len())
                    .map(|index| row.try_get(index).expect("exact SQLite value"))
                    .collect()
            })
            .collect();
        rows.sort();
        tables.push((name, columns, rows));
    }
    OwnerSnapshot { schema, tables }
}

#[tokio::test]
async fn current_read_preserves_claimed_outbox_and_all_owner_state() {
    let fixture = Fixture::new(NOW + 600).await;
    let receipt = fixture.publish().await;
    let event = fixture
        .reader
        .claim_next_outbox(NOW + 1, "live-worker-claim")
        .await
        .expect("claim publication event")
        .expect("publication event exists");
    let before = snapshot(&fixture.observer).await;
    let current = fixture
        .reader
        .read_current_checkpoint("scope:e2e", "purpose:e2e", NOW + 2)
        .await
        .expect("read verified CURRENT")
        .expect("CURRENT exists");
    assert_eq!(current.checkpoint_digest(), receipt.checkpoint_digest);
    assert_eq!(current.publication_digest(), receipt.publication_digest);
    current
        .publication()
        .proof()
        .witness
        .verify_proof(&current.publication().proof().proof)
        .expect("the original full proof was reconstructed");
    assert_eq!(snapshot(&fixture.observer).await, before);
    // The original worker still owns the exact claim after the read.
    fixture
        .reader
        .complete_outbox(&event, NOW + 3)
        .await
        .expect("read did not revoke the worker claim");
}

#[tokio::test]
async fn current_read_rejects_pending_admission_until_explicit_recovery() {
    let fixture = Fixture::new(NOW + 600).await;
    let receipt = fixture.publish_without_finalizing_admission().await;
    let claim = fixture
        .reader
        .claim_next_outbox(NOW + 1, "interrupted-worker")
        .await
        .expect("claim publication event")
        .expect("publication event exists");
    let claim_deadline: i64 = sqlx::query_scalar(
        "SELECT claim_deadline_unix_seconds
         FROM compaction_outbox_claim_leases_v3
         WHERE owner_id = ? AND event_id = ?",
    )
    .bind(OWNER)
    .bind(claim.event_id.to_string())
    .fetch_one(&fixture.observer)
    .await
    .expect("the compatibility claim has a real worker lease");
    let claim_deadline = u64::try_from(claim_deadline).expect("positive claim deadline");
    assert!(claim_deadline > NOW + 4);
    assert!(claim_deadline < NOW + 500);
    let before = snapshot(&fixture.observer).await;
    let error = fixture
        .reader
        .read_current_checkpoint("scope:e2e", "purpose:e2e", NOW + 2)
        .await
        .expect_err("CURRENT must not finalize a reserved admission");
    assert!(matches!(
        error,
        CompactionCoordinatorErrorV2::Durable(DurableCompactionError::Conflict(ref message))
            if message == "current checkpoint requires explicit admission recovery"
    ));
    assert_eq!(snapshot(&fixture.observer).await, before);
    let pending: (String, Option<String>, Option<i64>) = sqlx::query_as(
        "SELECT state, publication_digest, committed_at_unix_seconds
         FROM compaction_publication_admissions_v2 WHERE owner_id = ?",
    )
    .bind(OWNER)
    .fetch_one(&fixture.observer)
    .await
    .expect("unchanged admission");
    assert_eq!(pending, ("reserved".to_string(), None, None));

    let recovered = fixture
        .reader
        .recover_current_checkpoint("scope:e2e", "purpose:e2e", NOW + 3)
        .await
        .expect("the original explicit recovery remains available")
        .expect("recovered checkpoint");
    assert_eq!(recovered.checkpoint_digest(), receipt.checkpoint_digest);
    let committed: (String, Option<String>, Option<i64>) = sqlx::query_as(
        "SELECT state, publication_digest, committed_at_unix_seconds
         FROM compaction_publication_admissions_v2 WHERE owner_id = ?",
    )
    .bind(OWNER)
    .fetch_one(&fixture.observer)
    .await
    .expect("explicit recovery finalized admission");
    assert_eq!(
        committed,
        (
            "committed".to_string(),
            Some(receipt.publication_digest.to_string()),
            Some((NOW + 3) as i64)
        )
    );
    // Admission recovery does not revoke a worker's unexpired V3 claim.
    let live_outbox: (String, Option<String>) =
        sqlx::query_as("SELECT state, claim_token FROM compaction_outbox WHERE owner_id = ?")
            .bind(OWNER)
            .fetch_one(&fixture.observer)
            .await
            .expect("explicit recovery preserved the active claim");
    assert_eq!(
        live_outbox,
        ("claimed".to_string(), Some(claim.claim_token.clone()))
    );
    let after_recovery = snapshot(&fixture.observer).await;
    let current = fixture
        .reader
        .read_current_checkpoint("scope:e2e", "purpose:e2e", NOW + 4)
        .await
        .expect("read after explicit recovery")
        .expect("CURRENT is now admitted");
    assert_eq!(current.checkpoint_digest(), receipt.checkpoint_digest);
    assert_eq!(snapshot(&fixture.observer).await, after_recovery);

    // Advance only the original supplied-time API to the stored exclusive
    // claim deadline. Owner and publication leases are still valid here.
    let recovered_after_expiry = fixture
        .reader
        .recover_current_checkpoint("scope:e2e", "purpose:e2e", claim_deadline)
        .await
        .expect("explicit recovery requeues the expired worker claim")
        .expect("the same checkpoint remains current");
    assert_eq!(
        recovered_after_expiry.checkpoint_digest(),
        receipt.checkpoint_digest
    );
    let outbox: (String, Option<String>) =
        sqlx::query_as("SELECT state, claim_token FROM compaction_outbox WHERE owner_id = ?")
            .bind(OWNER)
            .fetch_one(&fixture.observer)
            .await
            .expect("explicit recovery reconciled the original claim");
    assert_eq!(outbox, ("pending".to_string(), None));
    let after_expired_recovery = snapshot(&fixture.observer).await;
    let current = fixture
        .reader
        .read_current_checkpoint("scope:e2e", "purpose:e2e", claim_deadline + 1)
        .await
        .expect("read after expired-claim recovery")
        .expect("CURRENT remains admitted");
    assert_eq!(current.checkpoint_digest(), receipt.checkpoint_digest);
    assert_eq!(snapshot(&fixture.observer).await, after_expired_recovery);
}

#[tokio::test]
async fn current_read_rejects_expired_owner_lease_without_mutation() {
    let fixture = Fixture::new(NOW + 600).await;
    fixture.publish().await;
    let before = snapshot(&fixture.observer).await;
    let error = fixture
        .reader
        .read_current_checkpoint("scope:e2e", "purpose:e2e", NOW + 600)
        .await
        .expect_err("an expired owner lease cannot read CURRENT");
    assert!(matches!(
        error,
        CompactionCoordinatorErrorV2::Durable(DurableCompactionError::Conflict(_))
    ));
    assert_eq!(snapshot(&fixture.observer).await, before);
}

#[tokio::test]
async fn current_read_rejects_replaced_owner_lease_without_mutation() {
    let fixture = Fixture::new(NOW + 600).await;
    fixture.publish().await;
    let _replacement = PublicCoordinator::open_with_manifest_chain(
        &fixture.url,
        OWNER,
        fixture.trust.root.verifying_key().to_bytes(),
        std::slice::from_ref(&fixture.trust.manifest_bytes),
        "lease:replacement",
        2,
        NOW + 1_200,
        NOW + 601,
    )
    .await
    .expect("replace the expired owner through the original acquisition path");
    let before = snapshot(&fixture.observer).await;
    let error = fixture
        .reader
        .read_current_checkpoint("scope:e2e", "purpose:e2e", NOW + 602)
        .await
        .expect_err("the old owner cannot read under a replaced lease");
    assert!(matches!(
        error,
        CompactionCoordinatorErrorV2::Durable(DurableCompactionError::Conflict(_))
    ));
    assert_eq!(snapshot(&fixture.observer).await, before);
}

#[tokio::test]
async fn current_read_rejects_expired_manifest_even_when_current_is_absent() {
    let fixture = Fixture::new(NOW + 20_000).await;
    let before = snapshot(&fixture.observer).await;
    let error = fixture
        .reader
        .read_current_checkpoint("scope:e2e", "purpose:e2e", NOW + 10_000)
        .await
        .expect_err("an expired manifest cannot authorize even an empty CURRENT read");
    assert!(matches!(
        error,
        CompactionCoordinatorErrorV2::Admission(
            crate::durable_v2::CompactionAdmissionErrorV1::Invalid(
                "manifest is not currently valid"
            )
        )
    ));
    assert_eq!(snapshot(&fixture.observer).await, before);
}

#[tokio::test]
async fn current_read_rejects_revoked_signer_without_mutation() {
    let mut fixture = Fixture::new(NOW + 600).await;
    fixture.publish().await;
    let manifest = fixture.successor_manifest(true);
    fixture
        .reader
        .install_successor_manifest(&manifest, NOW + 1)
        .await
        .expect("install the root-authenticated evaluator revocation");
    let before = snapshot(&fixture.observer).await;
    let error = fixture
        .reader
        .read_current_checkpoint("scope:e2e", "purpose:e2e", NOW + 2)
        .await
        .expect_err("historical acceptance cannot override current signer revocation");
    assert!(matches!(error, CompactionCoordinatorErrorV2::Admission(_)));
    assert_eq!(snapshot(&fixture.observer).await, before);
}

#[tokio::test]
async fn current_read_rejects_stale_manifest_without_mutation() {
    let mut fixture = Fixture::new(NOW + 600).await;
    fixture.publish().await;
    let stale = fixture.reader.clone();
    let manifest = fixture.successor_manifest(false);
    fixture
        .reader
        .install_successor_manifest(&manifest, NOW + 1)
        .await
        .expect("install the actual successor manifest");
    let before = snapshot(&fixture.observer).await;
    let error = stale
        .read_current_checkpoint("scope:e2e", "purpose:e2e", NOW + 2)
        .await
        .expect_err("a stale manifest snapshot cannot read CURRENT");
    assert!(matches!(
        error,
        CompactionCoordinatorErrorV2::Durable(DurableCompactionError::Conflict(_))
    ));
    assert_eq!(snapshot(&fixture.observer).await, before);
}

#[tokio::test]
async fn current_read_preserves_revoked_head_fallback_without_mutation() {
    let fixture = Fixture::new(NOW + 600).await;
    let first = fixture.publish().await;
    let second_publication = sealed_publication(
        &fixture.trust,
        &["memory:current", "memory:next"],
        1,
        2,
        Some(first.checkpoint_digest),
        "next",
    );
    let second = fixture
        .reader
        .publish_verified_checkpoint("next", &second_publication, NOW + 500, NOW + 1)
        .await
        .expect("publish the second checkpoint");
    fixture
        .reader
        .revoke_checkpoint(
            second.checkpoint_digest,
            Digest32::of_bytes(b"revoked"),
            NOW + 2,
        )
        .await
        .expect("revoke the current head through the original owner");
    let before = snapshot(&fixture.observer).await;
    let current = fixture
        .reader
        .read_current_checkpoint("scope:e2e", "purpose:e2e", NOW + 3)
        .await
        .expect("apply the original non-revoked selection rule")
        .expect("the predecessor remains eligible");
    assert_eq!(current.checkpoint_digest(), first.checkpoint_digest);
    assert!(current.fell_back_from_revoked_head());
    assert_eq!(snapshot(&fixture.observer).await, before);
}

#[tokio::test]
async fn current_read_rejects_incomplete_committed_metadata_without_mutation() {
    let fixture = Fixture::new(NOW + 600).await;
    fixture.publish().await;
    // Model corrupt admission metadata without removing any trigger or changing
    // checkpoint/proof bytes. A CURRENT read must reject, never repair it.
    let changed = sqlx::query(
        "UPDATE compaction_publication_admissions_v2 SET publication_digest = NULL
         WHERE owner_id = ? AND state = 'committed'",
    )
    .bind(OWNER)
    .execute(&fixture.observer)
    .await
    .expect("prepare the incomplete admission metadata");
    assert_eq!(changed.rows_affected(), 1);
    let before = snapshot(&fixture.observer).await;
    let error = fixture
        .reader
        .read_current_checkpoint("scope:e2e", "purpose:e2e", NOW + 1)
        .await
        .expect_err("committed admission requires the exact publication binding");
    assert!(matches!(
        error,
        CompactionCoordinatorErrorV2::Durable(DurableCompactionError::Corrupt(ref message))
            if message == "committed publication admission differs from the verified checkpoint"
    ));
    assert_eq!(snapshot(&fixture.observer).await, before);
}
