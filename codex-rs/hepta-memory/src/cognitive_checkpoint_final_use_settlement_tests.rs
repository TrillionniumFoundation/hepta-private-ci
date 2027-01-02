//! FinalUse is consumed once, at the real same-store settlement boundary.
//! Pauses distinguish private staging from admitted, still-unsettled work.

use super::*;
use crate::production_writer::cognitive_entry::DURING_COGNITIVE_SETTLEMENT;
use codex_hepta_contracts::FinalUseError;
use pretty_assertions::assert_eq;

fn wall_millis() -> u64 {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_millis() as u64
}

fn sign(signed: &mut SignedFinalUseGrant) {
    signed.signature = SigningKey::from_bytes(&[93; 32])
        .sign(&signed.grant.signing_bytes().unwrap())
        .to_bytes()
        .to_vec();
}

fn revoke(signed: &SignedFinalUseGrant) -> FinalUseRevocations {
    FinalUseRevocations {
        authority_epoch: signed.grant.authority_epoch,
        revision: 2,
        revoked_grant_ids: BTreeSet::from([signed.grant.grant_id.clone()]),
    }
}

fn assert_nonce_stays_burned(
    authority: &FinalUseAuthority,
    signed: &SignedFinalUseGrant,
    binding: &FinalUseBinding,
) {
    // This live, separately signed grant keeps the SAME original nonce. Changing
    // its ID avoids a revoked-ID/expiry error masking the actual replay check.
    let mut replay = signed.clone();
    replay.grant.grant_id.push_str("-replay-check");
    replay.grant.not_before_unix_ms = wall_millis().saturating_sub(1_000);
    replay.grant.expires_at_unix_ms = wall_millis() + 30_000;
    sign(&mut replay);
    assert_eq!(
        authority.claim(&replay, binding).unwrap_err(),
        FinalUseError::AlreadyClaimed
    );
}

async fn assert_original_owner_and_operation_live(fixture: &ManagedFixture, operation: &str) {
    fixture.writer.retirement_live_check().unwrap();
    assert!(!fixture.peer.verifier.revoked.load(Ordering::SeqCst));
    let lease_expiry: i64 = sqlx::query_scalar(
        "SELECT lease_expires_at_unix_ms FROM cognitive_operation_dispatch_claims
         WHERE operation_id = ? ORDER BY claim_sequence DESC LIMIT 1",
    )
    .bind(operation)
    .fetch_one(fixture.store.observation_pool())
    .await
    .unwrap();
    assert!(u64::try_from(lease_expiry).unwrap() > wall_millis());
}

#[tokio::test]
async fn staged_grant_revocation_refuses_commit_and_keeps_nonce_consumed() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let entry = prepared(&fixture, "grant-revoked-staged").await;
    let authority = entry.final_use.clone();
    let signed = entry.signed.clone();
    let binding = entry.binding.clone();
    let remaining = authority.capacity().unwrap().remaining_claims();
    let pause = pause();
    let writer = fixture.writer.clone();
    let job = tokio::spawn(
        BEFORE_COGNITIVE_SETTLEMENT
            .scope(pause.clone(), async move { dispatch(&writer, entry).await }),
    );
    tokio::time::timeout(Duration::from_secs(5), pause.reached.notified())
        .await
        .unwrap();
    assert_eq!(counts(&fixture.store).await, (0, 0));
    assert_eq!(
        authority.capacity().unwrap().remaining_claims(),
        remaining - 1
    );
    authority.update_revocations(revoke(&signed)).unwrap();
    assert_original_owner_and_operation_live(&fixture, "grant-revoked-staged").await;
    pause.resume.notify_one();
    assert!(matches!(
        job.await.unwrap(),
        Err(ProductionWriterError::FinalUse(FinalUseError::Revoked))
    ));
    assert_eq!(counts(&fixture.store).await, (0, 0));
    assert!(
        !fixture.store.commit_gate.is_fenced(),
        "real rollback completed"
    );
    assert_eq!(
        fixture.writer.status("grant-revoked-staged").await.unwrap(),
        crate::LocalOutcomeState::Rejected
    );
    assert_eq!(
        authority.capacity().unwrap().remaining_claims(),
        remaining - 1
    );
    assert_nonce_stays_burned(&authority, &signed, &binding);
}

#[tokio::test]
async fn staged_grant_real_expiry_refuses_commit_while_operation_remains_live() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let mut entry = prepared(&fixture, "grant-expired-staged").await;
    // Use the authority's real SystemAuthorityClock, not an injected clock.
    // The existing dispatch's five-second budget is unchanged.
    entry.signed.grant.expires_at_unix_ms = wall_millis() + 3_000;
    sign(&mut entry.signed);
    let authority = entry.final_use.clone();
    let signed = entry.signed.clone();
    let binding = entry.binding.clone();
    let remaining = authority.capacity().unwrap().remaining_claims();
    let pause = pause();
    let writer = fixture.writer.clone();
    let job = tokio::spawn(
        BEFORE_COGNITIVE_SETTLEMENT
            .scope(pause.clone(), async move { dispatch(&writer, entry).await }),
    );
    tokio::time::timeout(Duration::from_secs(5), pause.reached.notified())
        .await
        .unwrap();
    assert_eq!(counts(&fixture.store).await, (0, 0));
    assert_eq!(
        authority.capacity().unwrap().remaining_claims(),
        remaining - 1
    );
    tokio::time::timeout(Duration::from_secs(4), async {
        loop {
            let remaining = signed
                .grant
                .expires_at_unix_ms
                .saturating_sub(wall_millis());
            if remaining == 0 {
                break;
            }
            tokio::time::sleep(Duration::from_millis(remaining)).await;
        }
    })
    .await
    .unwrap();
    assert!(wall_millis() >= signed.grant.expires_at_unix_ms);
    assert_original_owner_and_operation_live(&fixture, "grant-expired-staged").await;
    pause.resume.notify_one();
    assert!(matches!(
        job.await.unwrap(),
        Err(ProductionWriterError::FinalUse(FinalUseError::Expired))
    ));
    assert_eq!(counts(&fixture.store).await, (0, 0));
    assert!(
        !fixture.store.commit_gate.is_fenced(),
        "real rollback completed"
    );
    assert_eq!(
        fixture.writer.status("grant-expired-staged").await.unwrap(),
        crate::LocalOutcomeState::Rejected
    );
    assert_nonce_stays_burned(&authority, &signed, &binding);
}

#[tokio::test]
async fn admitted_settlement_holds_final_use_fence_through_real_commit() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let entry = prepared(&fixture, "admitted-commit").await;
    let authority = entry.final_use.clone();
    let signed = entry.signed.clone();
    let pause = pause();
    let writer = fixture.writer.clone();
    let job = tokio::spawn(
        DURING_COGNITIVE_SETTLEMENT
            .scope(pause.clone(), async move { dispatch(&writer, entry).await }),
    );
    tokio::time::timeout(Duration::from_secs(5), pause.reached.notified())
        .await
        .unwrap();
    assert_eq!(counts(&fixture.store).await, (0, 0));
    assert_eq!(
        authority.update_revocations(revoke(&signed)),
        Err(FinalUseError::DispatchInProgress)
    );
    pause.resume.notify_one();
    assert_eq!(
        job.await.unwrap().unwrap().state,
        crate::LocalOutcomeState::Committed
    );
    assert_eq!(counts(&fixture.store).await, (1, 1));
    assert!(!fixture.store.commit_gate.is_fenced());
    authority.update_revocations(revoke(&signed)).unwrap();
}

#[tokio::test]
async fn cancelled_admitted_settlement_releases_final_use_and_fences_unknown_sql() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let entry = prepared(&fixture, "admitted-cancel").await;
    let authority = entry.final_use.clone();
    let signed = entry.signed.clone();
    let pause = pause();
    let writer = fixture.writer.clone();
    let job = tokio::spawn(
        DURING_COGNITIVE_SETTLEMENT
            .scope(pause.clone(), async move { dispatch(&writer, entry).await }),
    );
    tokio::time::timeout(Duration::from_secs(5), pause.reached.notified())
        .await
        .unwrap();
    assert_eq!(
        authority.update_revocations(revoke(&signed)),
        Err(FinalUseError::DispatchInProgress)
    );
    job.abort();
    assert!(job.await.unwrap_err().is_cancelled());
    authority.update_revocations(revoke(&signed)).unwrap();
    assert!(fixture.store.commit_gate.is_fenced());
    assert_eq!(counts(&fixture.store).await, (0, 0));
    assert_eq!(
        fixture.writer.status("admitted-cancel").await.unwrap(),
        crate::LocalOutcomeState::Indeterminate
    );
    assert!(fixture.store.begin_write_transaction().await.is_err());
}
