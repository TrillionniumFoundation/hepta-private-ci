use super::*;
use pretty_assertions::assert_eq;

async fn issuer(store: &AuthBusAuthorityStore, key: &SigningKey) -> IssuerRecord {
    let issuer_id = id("issuer:settlement");
    let key_epoch = Generation::new(/*value*/ 1).expect("generation");
    store
        .enroll_issuer(
            IssuerPurpose::Settlement,
            crate::IssuerSpec {
                issuer_id: issuer_id.clone(),
                key_epoch,
                verifying_key: key.verifying_key().into(),
            },
        )
        .await
        .expect("enroll the durable settlement issuer");
    store
        .issuer_record(IssuerPurpose::Settlement, &issuer_id, key_epoch)
        .await
        .expect("read the registered settlement issuer")
}

async fn dispatched(
    store: &AuthBusAuthorityStore,
    reservation: &QuotaReservation,
) -> QuotaReservation {
    store
        .mark_dispatch_attempted(
            &reservation.reservation_id,
            reservation.revision,
            reservation.effect_digest,
            sample(/*revision*/ 5, /*wall_time_ms*/ 1_500),
        )
        .await
        .expect("mark dispatch")
}

async fn assert_accounting_unchanged(
    store: &AuthBusAuthorityStore,
    reservation: &QuotaReservation,
    quota: &QuotaSnapshot,
) {
    assert_eq!(
        store
            .reservation(&reservation.reservation_id)
            .await
            .expect("read unchanged reservation"),
        *reservation
    );
    assert_eq!(
        store
            .quota_snapshot(&reservation.quota_key)
            .await
            .expect("read unchanged quota"),
        *quota
    );
}

#[tokio::test]
async fn settlement_reloads_revocation_before_first_terminal_write() {
    let (root, store, _decision, reservation) = configured().await;
    let reservation = dispatched(&store, &reservation).await;
    let key = SigningKey::from_bytes(&[91; 32]);
    let cached = issuer(&store, &key).await;
    let signed = evidence(
        &key,
        &reservation,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 1_600,
    );
    let quota = store
        .quota_snapshot(&reservation.quota_key)
        .await
        .expect("quota before rejected settlement");
    // A second handle changes persistent authority after the caller cached it.
    let other = AuthBusAuthorityStore::open(&root.path().join("authbus.sqlite"))
        .await
        .expect("open independent authority handle");
    other
        .revoke_issuer(
            IssuerPurpose::Settlement,
            &cached.issuer_id,
            cached.key_epoch,
            /*expected_revision*/ 1,
        )
        .await
        .expect("revoke after the cached registration was read");
    assert_eq!(cached.state, crate::IssuerLifecycleState::Active);
    assert!(matches!(
        store
            .settle_for_issuer(
                &cached.issuer_id,
                cached.key_epoch,
                &signed,
                sample(/*revision*/ 6, /*wall_time_ms*/ 1_600),
            )
            .await,
        Err(AuthBusAuthorityError::SettlementIssuerRevoked)
    ));
    assert_accounting_unchanged(&store, &reservation, &quota).await;
    // Trusted-time observations are an existing independent durable effect.
    assert_eq!(
        store.last_trusted_time().await.expect("trusted-time floor"),
        Some(sample(/*revision*/ 6, /*wall_time_ms*/ 1_600))
    );
}

#[tokio::test]
async fn terminal_replay_rechecks_signature_route_identity_and_expiry() {
    let (_root, store, _decision, reservation) = configured().await;
    let reservation = dispatched(&store, &reservation).await;
    let key = SigningKey::from_bytes(&[92; 32]);
    let mut cached = issuer(&store, &key).await;
    let signed = evidence(
        &key,
        &reservation,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 1_600,
    );
    let settled = store
        .settle_for_issuer(
            &cached.issuer_id,
            cached.key_epoch,
            &signed,
            sample(/*revision*/ 6, /*wall_time_ms*/ 1_600),
        )
        .await
        .expect("first terminal commit");
    let terminal = store
        .reservation(&reservation.reservation_id)
        .await
        .expect("terminal reservation");
    let quota = store
        .quota_snapshot(&reservation.quota_key)
        .await
        .expect("terminal quota");

    let mut bad_signature = SignedSettlementEvidence {
        claims: signed.claims.clone(),
        signature: signed.signature.clone(),
    };
    bad_signature.signature[0] ^= 1;
    assert!(matches!(
        store
            .settle_for_issuer(
                &cached.issuer_id,
                cached.key_epoch,
                &bad_signature,
                sample(/*revision*/ 7, /*wall_time_ms*/ 1_700),
            )
            .await,
        Err(AuthBusAuthorityError::InvalidSettlementSignature)
    ));
    assert_accounting_unchanged(&store, &terminal, &quota).await;

    let mut wrong_route = signed.claims.clone();
    wrong_route.operation_id = id("operation:other");
    let wrong_route = SignedSettlementEvidence {
        signature: key.sign(&wrong_route.signing_bytes()).to_bytes().into(),
        claims: wrong_route,
    };
    assert!(matches!(
        store
            .settle_for_issuer(
                &cached.issuer_id,
                cached.key_epoch,
                &wrong_route,
                sample(/*revision*/ 8, /*wall_time_ms*/ 1_800),
            )
            .await,
        Err(AuthBusAuthorityError::SettlementEvidenceMismatch)
    ));
    assert_accounting_unchanged(&store, &terminal, &quota).await;

    cached.key_epoch = Generation::new(/*value*/ 2).expect("generation");
    assert!(matches!(
        store
            .settle_for_issuer(
                &cached.issuer_id,
                cached.key_epoch,
                &signed,
                sample(/*revision*/ 9, /*wall_time_ms*/ 1_900),
            )
            .await,
        Err(AuthBusAuthorityError::SettlementIssuerMismatch)
    ));
    cached.key_epoch = signed.claims.key_epoch;
    cached.issuer_id = id("issuer:other");
    assert!(matches!(
        store
            .settle_for_issuer(
                &cached.issuer_id,
                cached.key_epoch,
                &signed,
                sample(/*revision*/ 10, /*wall_time_ms*/ 2_000),
            )
            .await,
        Err(AuthBusAuthorityError::SettlementIssuerMismatch)
    ));
    cached.issuer_id = signed.claims.issuer_id.clone();
    assert_accounting_unchanged(&store, &terminal, &quota).await;
    assert_eq!(
        store
            .settle_for_issuer(
                &cached.issuer_id,
                cached.key_epoch,
                &signed,
                sample(/*revision*/ 11, /*wall_time_ms*/ 2_100),
            )
            .await
            .expect("unchanged authenticated terminal replay"),
        settled
    );
    assert!(matches!(
        store
            .settle_for_issuer(
                &cached.issuer_id,
                cached.key_epoch,
                &signed,
                sample(/*revision*/ 12, /*wall_time_ms*/ 3_600),
            )
            .await,
        Err(AuthBusAuthorityError::InvalidSettlementEvidence)
    ));
    assert_accounting_unchanged(&store, &terminal, &quota).await;
}

#[tokio::test]
async fn terminal_replay_rejects_a_revoked_cached_issuer() {
    let (root, store, _decision, reservation) = configured().await;
    let reservation = dispatched(&store, &reservation).await;
    let key = SigningKey::from_bytes(&[93; 32]);
    let cached = issuer(&store, &key).await;
    let signed = evidence(
        &key,
        &reservation,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 1_600,
    );
    store
        .settle_for_issuer(
            &cached.issuer_id,
            cached.key_epoch,
            &signed,
            sample(/*revision*/ 6, /*wall_time_ms*/ 1_600),
        )
        .await
        .expect("first terminal commit");
    let terminal = store
        .reservation(&reservation.reservation_id)
        .await
        .expect("terminal reservation");
    let quota = store
        .quota_snapshot(&reservation.quota_key)
        .await
        .expect("terminal quota");
    let other = AuthBusAuthorityStore::open(&root.path().join("authbus.sqlite"))
        .await
        .expect("open independent authority handle");
    other
        .revoke_issuer(
            IssuerPurpose::Settlement,
            &cached.issuer_id,
            cached.key_epoch,
            /*expected_revision*/ 1,
        )
        .await
        .expect("revoke terminal signer");
    assert_eq!(cached.state, crate::IssuerLifecycleState::Active);
    assert!(matches!(
        store
            .settle_for_issuer(
                &cached.issuer_id,
                cached.key_epoch,
                &signed,
                sample(/*revision*/ 7, /*wall_time_ms*/ 1_700),
            )
            .await,
        Err(AuthBusAuthorityError::SettlementIssuerRevoked)
    ));
    assert_accounting_unchanged(&store, &terminal, &quota).await;
}

#[tokio::test]
async fn settlement_reloads_rotation_and_rejects_caller_key_substitution() {
    let (_root, store, _decision, reservation) = configured().await;
    let reservation = dispatched(&store, &reservation).await;
    let old_key = SigningKey::from_bytes(&[94; 32]);
    let old = issuer(&store, &old_key).await;
    let old_evidence = evidence(
        &old_key,
        &reservation,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 1_600,
    );
    let quota = store
        .quota_snapshot(&reservation.quota_key)
        .await
        .expect("quota before rotation");
    let new_key = SigningKey::from_bytes(&[95; 32]);
    let epoch = Generation::new(/*value*/ 2).expect("generation");
    store
        .rotate_issuer(
            IssuerPurpose::Settlement,
            crate::IssuerSpec {
                issuer_id: old.issuer_id.clone(),
                key_epoch: epoch,
                verifying_key: new_key.verifying_key().into(),
            },
            old.key_epoch,
            /*expected_revision*/ 1,
        )
        .await
        .expect("rotate durable issuer");
    assert!(matches!(
        store
            .settle_for_issuer(
                &old.issuer_id,
                old.key_epoch,
                &old_evidence,
                sample(/*revision*/ 6, /*wall_time_ms*/ 1_600),
            )
            .await,
        Err(AuthBusAuthorityError::SettlementIssuerRevoked)
    ));
    assert_accounting_unchanged(&store, &reservation, &quota).await;
    let mut current = store
        .issuer_record(IssuerPurpose::Settlement, &old.issuer_id, epoch)
        .await
        .expect("current issuer");
    let mut new_claims = old_evidence.claims.clone();
    new_claims.key_epoch = epoch;
    // The public fields remain an explicitly open API gap in this finite repair.
    // Even a matching caller-selected key must not replace the durable key.
    current.verifying_key = old_key.verifying_key().into();
    let forged = SignedSettlementEvidence {
        signature: old_key.sign(&new_claims.signing_bytes()).to_bytes().into(),
        claims: new_claims.clone(),
    };
    assert!(matches!(
        store
            .settle_for_issuer(
                &current.issuer_id,
                current.key_epoch,
                &forged,
                sample(/*revision*/ 7, /*wall_time_ms*/ 1_700),
            )
            .await,
        Err(AuthBusAuthorityError::InvalidSettlementSignature)
    ));
    assert_accounting_unchanged(&store, &reservation, &quota).await;

    current.verifying_key = new_key.verifying_key().into();
    let authentic = SignedSettlementEvidence {
        signature: new_key.sign(&new_claims.signing_bytes()).to_bytes().into(),
        claims: new_claims,
    };
    let result = store
        .settle_for_issuer(
            &current.issuer_id,
            current.key_epoch,
            &authentic,
            sample(/*revision*/ 8, /*wall_time_ms*/ 1_800),
        )
        .await
        .expect("current durable key settles once");
    assert_eq!(result.state, ReservationState::Settled);
    assert_eq!(result.observed_cost, 5);
    let final_quota = store
        .quota_snapshot(&reservation.quota_key)
        .await
        .expect("settled quota");
    assert_eq!(
        (
            final_quota.available,
            final_quota.reserved,
            final_quota.consumed
        ),
        (5, 0, 5)
    );
}

#[tokio::test]
async fn settlement_requires_the_persisted_settlement_purpose() {
    let (_root, store, _decision, reservation) = configured().await;
    let reservation = dispatched(&store, &reservation).await;
    let key = SigningKey::from_bytes(&[96; 32]);
    let other_root = TempDir::new().expect("independent issuer registry");
    let other = AuthBusAuthorityStore::open(&other_root.path().join("authority.sqlite"))
        .await
        .expect("open unrelated authority registry");
    let cached = issuer(&other, &key).await;
    let signed = evidence(
        &key,
        &reservation,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 1_600,
    );
    let quota = store
        .quota_snapshot(&reservation.quota_key)
        .await
        .expect("unsettled quota");
    assert!(matches!(
        store
            .settle_for_issuer(
                &cached.issuer_id,
                cached.key_epoch,
                &signed,
                sample(/*revision*/ 6, /*wall_time_ms*/ 1_600),
            )
            .await,
        Err(AuthBusAuthorityError::IssuerMissing)
    ));
    store
        .enroll_issuer(
            IssuerPurpose::Message,
            crate::IssuerSpec {
                issuer_id: cached.issuer_id.clone(),
                key_epoch: cached.key_epoch,
                verifying_key: key.verifying_key().into(),
            },
        )
        .await
        .expect("register the same key for a different purpose");
    assert!(matches!(
        store
            .settle_for_issuer(
                &cached.issuer_id,
                cached.key_epoch,
                &signed,
                sample(/*revision*/ 7, /*wall_time_ms*/ 1_700),
            )
            .await,
        Err(AuthBusAuthorityError::IssuerMissing)
    ));
    assert_accounting_unchanged(&store, &reservation, &quota).await;
}
