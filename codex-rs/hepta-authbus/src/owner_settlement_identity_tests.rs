use super::*;
use crate::SettlementEvidenceClaims;
use crate::SettlementStatus;
use ed25519_dalek::Signer;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn explicit_settlement_identity_uses_the_original_owner_and_current_durable_issuer()
-> TestResult {
    let (_database_root, _checkpoint_root, database, checkpoint, owner, reservation) =
        owner_with_reservation().await?;
    let dispatched = owner
        .effects()
        .claim_dispatch_attempt(
            &reservation.reservation_id,
            reservation.revision,
            reservation.effect_digest,
            owner_time(/*revision*/ 5, /*wall_time_ms*/ 1_500)?,
        )
        .await?;
    let key = SigningKey::from_bytes(&[97; 32]);
    let registered = owner
        .admin()
        .enroll_issuer(
            IssuerPurpose::Settlement,
            IssuerSpec {
                issuer_id: StableId::new("issuer:owner-settlement")?,
                key_epoch: Generation::new(/*value*/ 1)?,
                verifying_key: key.verifying_key().into(),
            },
        )
        .await?;
    let claims = SettlementEvidenceClaims {
        issuer_id: registered.issuer_id.clone(),
        key_epoch: registered.key_epoch,
        reservation_id: dispatched.reservation_id.clone(),
        operation_id: dispatched.operation_id.clone(),
        status: SettlementStatus::Completed,
        observed_cost: 5,
        terminal_evidence_digest: Digest32::of_bytes(b"owner-terminal-evidence"),
        observed_at_ms: 1_600,
        expires_at_ms: 5_000,
    };
    let signed = SignedSettlementEvidence {
        signature: key.sign(&claims.signing_bytes()).to_bytes().into(),
        claims,
    };
    let quota = owner.read().quota_snapshot(&reservation.quota_key).await?;
    assert!(matches!(
        owner
            .effects()
            .settle_for_issuer(
                &registered.issuer_id,
                Generation::new(/*value*/ 2)?,
                &signed,
                owner_time(/*revision*/ 6, /*wall_time_ms*/ 1_600)?,
            )
            .await,
        Err(AuthBusAuthorityError::SettlementIssuerMismatch)
    ));
    assert_eq!(
        owner.read().quota_snapshot(&reservation.quota_key).await?,
        quota
    );
    assert_eq!(
        owner
            .read()
            .reservation(&reservation.reservation_id)
            .await?,
        dispatched
    );
    let settled = owner
        .effects()
        .settle_for_issuer(
            &registered.issuer_id,
            registered.key_epoch,
            &signed,
            owner_time(/*revision*/ 7, /*wall_time_ms*/ 1_700)?,
        )
        .await?;
    assert_eq!(settled.state, crate::ReservationState::Settled);
    assert_eq!(settled.observed_cost, 5);
    assert_eq!(
        owner
            .effects()
            .settle(&signed, owner_time(/*revision*/ 8, /*wall_time_ms*/ 1_800)?)
            .await?,
        settled
    );
    owner
        .admin()
        .revoke_issuer(
            IssuerPurpose::Settlement,
            &registered.issuer_id,
            registered.key_epoch,
            registered.revision,
        )
        .await?;
    assert!(matches!(
        owner
            .effects()
            .settle_for_issuer(
                &registered.issuer_id,
                registered.key_epoch,
                &signed,
                owner_time(/*revision*/ 9, /*wall_time_ms*/ 1_900)?,
            )
            .await,
        Err(AuthBusAuthorityError::SettlementIssuerRevoked)
    ));
    let final_quota = owner.read().quota_snapshot(&reservation.quota_key).await?;
    assert_eq!(
        (
            final_quota.available,
            final_quota.reserved,
            final_quota.consumed
        ),
        (5, 0, 5)
    );
    drop(owner);
    let reopened = AuthBusAuthorityOwner::open(&database, checkpoint, "authbus-owner-test").await?;
    assert_eq!(
        reopened
            .read()
            .quota_snapshot(&reservation.quota_key)
            .await?,
        final_quota
    );
    assert_eq!(
        reopened
            .read()
            .reservation(&reservation.reservation_id)
            .await?
            .settlement_digest,
        Some(settled.settlement_digest)
    );
    Ok(())
}
