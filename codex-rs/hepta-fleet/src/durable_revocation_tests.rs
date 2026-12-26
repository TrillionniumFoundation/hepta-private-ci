//! Ordinary persisted receipt retries, epoch changes, and legacy data upgrades.
use std::collections::BTreeSet;
use std::sync::Arc;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::FinalUseRevocationAck;
use codex_hepta_contracts::FinalUseRevocationUpdate;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseRevocationAck;
use codex_hepta_contracts::SignedFinalUseRevocationUpdate;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use sha2::Digest;
use sha2::Sha256;

use super::*;

struct Clock(AtomicU64);

impl Clock {
    fn set(&self, now_ms: u64) {
        self.0.store(now_ms, Ordering::SeqCst);
    }
}

impl AuthorityClock for Clock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(self.0.load(Ordering::SeqCst))
    }
}

fn signed_state(
    epoch: u64,
    revision: u64,
) -> Result<DurableRevocationStateV1, Box<dyn std::error::Error>> {
    let distributor = SigningKey::from_bytes(&[41; 32]);
    let update = FinalUseRevocationUpdate::new(
        "revocation-distributor".into(),
        FinalUseRevocations {
            authority_epoch: epoch,
            revision,
            revoked_grant_ids: BTreeSet::from(["grant-a".to_string()]),
        },
        /*issued_at_unix_ms*/ 1_000,
        /*expires_at_unix_ms*/ 20_000,
    );
    let signature = distributor
        .sign(&update.signing_bytes()?)
        .to_bytes()
        .to_vec();
    Ok(DurableRevocationStateV1 {
        update: SignedFinalUseRevocationUpdate { update, signature },
        acknowledgements: Vec::new(),
    })
}

// Uses the existing revocation_control test fixture's standard library operations.
fn signed_ack(
    update: &SignedFinalUseRevocationUpdate,
    applied_at_unix_ms: u64,
) -> Result<SignedFinalUseRevocationAck, Box<dyn std::error::Error>> {
    let node = SigningKey::from_bytes(&[42; 32]);
    let mut hash = Sha256::new();
    hash.update(b"hepta.kernel.authority.revocation-update-digest.v1\0");
    hash.update(update.update.signing_bytes()?);
    let ack = FinalUseRevocationAck {
        schema_version: 1,
        node_id: "node-a".into(),
        distributor_id: update.update.distributor_id.clone(),
        authority_epoch: update.update.head.authority_epoch,
        revision: update.update.head.revision,
        update_sha256: hash.finalize().into(),
        applied_at_unix_ms,
    };
    let signature = node.sign(&ack.signing_bytes()?).to_bytes().to_vec();
    Ok(SignedFinalUseRevocationAck { ack, signature })
}

async fn assert_receipt_saved(
    store: &DurableFleetStore,
    receipt: &FleetOperationReceiptV1,
) -> Result<(), Box<dyn std::error::Error>> {
    assert_eq!(
        store
            .operation_receipt(&receipt.operation_id)
            .await?
            .as_ref(),
        Some(receipt),
    );
    let row: (String, String, String, String, Option<String>, i64) = sqlx::query_as(
        "SELECT operation_kind, subject_id, outcome, semantic_digest,
                authority_witness_json, committed_at_ms
         FROM fleet_operation_receipts WHERE operation_id = ?",
    )
    .bind(&receipt.operation_id)
    .fetch_one(&store.pool)
    .await?;
    assert_eq!(row.0, receipt.kind.as_str());
    assert_eq!(row.1, receipt.subject_id);
    assert_eq!(row.2, receipt.outcome.as_str());
    assert_eq!(row.3, receipt.semantic_digest);
    assert_eq!(row.4, None);
    assert_eq!(u64::try_from(row.5)?, receipt.committed_at_ms);
    Ok(())
}

// Recreate the previous version's normal receipt identifier without changing history.
async fn install_legacy_receipt_fixture(
    store: &DurableFleetStore,
    receipt: &FleetOperationReceiptV1,
    revision: u64,
) -> Result<FleetOperationReceiptV1, Box<dyn std::error::Error>> {
    let mut legacy = receipt.clone();
    legacy.operation_id = operation_id("revocation", "frontier", revision);
    let mut tx = store.pool.begin_with("BEGIN IMMEDIATE").await?;
    let result = sqlx::query(
        "UPDATE fleet_operation_receipts SET operation_id = ?, payload_json = ?
         WHERE operation_id = ?",
    )
    .bind(&legacy.operation_id)
    .bind(serde_json::to_string(&legacy)?)
    .bind(&receipt.operation_id)
    .execute(&mut *tx)
    .await?;
    assert_eq!(result.rows_affected(), 1);
    tx.commit().await?;
    assert_receipt_saved(store, &legacy).await?;
    Ok(legacy)
}

#[tokio::test]
async fn retries_keep_receipt_while_updating_acknowledgements_and_epochs()
-> Result<(), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    let database = directory.path().join("fleet.sqlite3");
    let clock = Arc::new(Clock(AtomicU64::new(2_000)));
    let store = DurableFleetStore::open_with_clock(&database, clock.clone()).await?;
    let mut state = signed_state(/*epoch*/ 7, /*revision*/ 2)?;
    let first = store
        .persist_revocation_state(&state, /*convergence_deadline_ms*/ 5_000)
        .await?;
    assert_eq!(first.operation_id, "fleet:revocation:frontier:7:2");
    assert_eq!(first.committed_at_ms, 2_000);
    assert_receipt_saved(&store, &first).await?;

    clock.set(/*now_ms*/ 2_500);
    state.acknowledgements.push(signed_ack(
        &state.update,
        /*applied_at_unix_ms*/ 2_500,
    )?);
    let retry = store
        .persist_revocation_state(&state, /*convergence_deadline_ms*/ 6_000)
        .await?;
    assert_eq!(retry, first);
    assert_receipt_saved(&store, &retry).await?;
    let loaded = store
        .load_revocation_state()
        .await?
        .ok_or("missing frontier")?;
    assert_eq!(
        serde_json::to_value(&loaded)?,
        serde_json::to_value(&state)?
    );
    let times: (i64, i64) = sqlx::query_as(
        "SELECT convergence_deadline_ms, updated_at_ms FROM fleet_revocation_frontier WHERE singleton = 1",
    ).fetch_one(&store.pool).await?;
    assert_eq!(times, (6_000, 2_500));
    let floor: i64 = sqlx::query_scalar("SELECT last_now_ms FROM fleet_clock WHERE singleton = 1")
        .fetch_one(&store.pool)
        .await?;
    assert_eq!(floor, 2_500);

    clock.set(/*now_ms*/ 3_000);
    let next = signed_state(/*epoch*/ 8, /*revision*/ 2)?;
    let advanced = store
        .persist_revocation_state(&next, /*convergence_deadline_ms*/ 7_000)
        .await?;
    assert_eq!(advanced.operation_id, "fleet:revocation:frontier:8:2");
    assert_ne!(advanced.operation_id, first.operation_id);
    assert_eq!(advanced.committed_at_ms, 3_000);
    assert_receipt_saved(&store, &first).await?;
    assert_receipt_saved(&store, &advanced).await?;
    let loaded = store
        .load_revocation_state()
        .await?
        .ok_or("missing next frontier")?;
    assert_eq!(serde_json::to_value(&loaded)?, serde_json::to_value(&next)?);
    store.close().await;

    clock.set(/*now_ms*/ 3_500);
    let reopened = DurableFleetStore::open_with_clock(&database, clock).await?;
    assert_eq!(
        reopened
            .persist_revocation_state(&next, /*convergence_deadline_ms*/ 7_000)
            .await?,
        advanced
    );
    assert_receipt_saved(&reopened, &first).await?;
    assert_receipt_saved(&reopened, &advanced).await?;
    let rows: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM fleet_operation_receipts")
        .fetch_one(&reopened.pool)
        .await?;
    assert_eq!(rows, 2);
    reopened.close().await;
    Ok(())
}

#[tokio::test]
async fn legacy_receipt_upgrade_retains_original_time_and_allows_a_new_epoch()
-> Result<(), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    let database = directory.path().join("fleet.sqlite3");
    let clock = Arc::new(Clock(AtomicU64::new(2_000)));
    let store = DurableFleetStore::open_with_clock(&database, clock.clone()).await?;
    let state = signed_state(/*epoch*/ 7, /*revision*/ 2)?;
    let first = store
        .persist_revocation_state(&state, /*convergence_deadline_ms*/ 5_000)
        .await?;
    let legacy = install_legacy_receipt_fixture(&store, &first, /*revision*/ 2).await?;
    store.close().await;

    clock.set(/*now_ms*/ 2_500);
    let reopened = DurableFleetStore::open_with_clock(&database, clock.clone()).await?;
    assert_eq!(
        reopened
            .persist_revocation_state(&state, /*convergence_deadline_ms*/ 6_000)
            .await?,
        legacy
    );
    assert_receipt_saved(&reopened, &legacy).await?;
    assert_eq!(reopened.operation_receipt(&first.operation_id).await?, None);

    clock.set(/*now_ms*/ 3_000);
    let next = signed_state(/*epoch*/ 8, /*revision*/ 2)?;
    let advanced = reopened
        .persist_revocation_state(&next, /*convergence_deadline_ms*/ 7_000)
        .await?;
    assert_eq!(advanced.operation_id, "fleet:revocation:frontier:8:2");
    assert_eq!(advanced.committed_at_ms, 3_000);
    assert_receipt_saved(&reopened, &legacy).await?;
    assert_receipt_saved(&reopened, &advanced).await?;
    let rows: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM fleet_operation_receipts")
        .fetch_one(&reopened.pool)
        .await?;
    assert_eq!(rows, 2);
    reopened.close().await;
    Ok(())
}

#[tokio::test]
async fn unrecoverable_legacy_binding_does_not_rewrite_persisted_history()
-> Result<(), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    let clock = Arc::new(Clock(AtomicU64::new(2_000)));
    let store =
        DurableFleetStore::open_with_clock(&directory.path().join("fleet.sqlite3"), clock.clone())
            .await?;
    let state = signed_state(/*epoch*/ 7, /*revision*/ 2)?;
    let first = store
        .persist_revocation_state(&state, /*convergence_deadline_ms*/ 5_000)
        .await?;
    let legacy = install_legacy_receipt_fixture(&store, &first, /*revision*/ 2).await?;
    clock.set(/*now_ms*/ 3_000);
    let next = signed_state(/*epoch*/ 8, /*revision*/ 2)?;
    let advanced = store
        .persist_revocation_state(&next, /*convergence_deadline_ms*/ 7_000)
        .await?;
    // Previous versions retained only the earlier legacy row when an epoch reused a revision.
    let removed = sqlx::query("DELETE FROM fleet_operation_receipts WHERE operation_id = ?")
        .bind(&advanced.operation_id)
        .execute(&store.pool)
        .await?;
    assert_eq!(removed.rows_affected(), 1);
    clock.set(/*now_ms*/ 3_500);
    assert!(matches!(
        store
            .persist_revocation_state(&next, /*convergence_deadline_ms*/ 8_000)
            .await,
        Err(DurableFleetError::Corrupt(_)),
    ));
    assert_receipt_saved(&store, &legacy).await?;
    assert_eq!(store.operation_receipt(&advanced.operation_id).await?, None);
    let loaded = store
        .load_revocation_state()
        .await?
        .ok_or("missing next frontier")?;
    assert_eq!(serde_json::to_value(&loaded)?, serde_json::to_value(&next)?);
    let times: (i64, i64) = sqlx::query_as(
        "SELECT convergence_deadline_ms, updated_at_ms FROM fleet_revocation_frontier WHERE singleton = 1",
    ).fetch_one(&store.pool).await?;
    assert_eq!(times, (7_000, 3_000));
    let floor: i64 = sqlx::query_scalar("SELECT last_now_ms FROM fleet_clock WHERE singleton = 1")
        .fetch_one(&store.pool)
        .await?;
    assert_eq!(floor, 3_000);
    let rows: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM fleet_operation_receipts")
        .fetch_one(&store.pool)
        .await?;
    assert_eq!(rows, 1);
    store.close().await;
    Ok(())
}
