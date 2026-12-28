//! Qualification uses the same explicit profile and current-issuer admission fence.

use codex_hepta_authbus::AuthBusAlgorithm;
use codex_hepta_authbus::AuthBusVerifyingKey;
use codex_hepta_contracts::pq_auth::PqNativeSigningKey;
use codex_hepta_contracts::pq_auth::ml_dsa_65_key_id_from_spki;
use pretty_assertions::assert_eq;

use super::*;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

fn pq_issuer() -> TestResult<(IssuerRegistration, PqNativeSigningKey)> {
    let spki = PqNativeSigningKey::public_spki_from_seed(&[118; 32].into());
    let key =
        PqNativeSigningKey::from_owned_seed([118; 32].into(), ml_dsa_65_key_id_from_spki(&spki)?)?;
    let issuer = IssuerRegistration {
        issuer_id: StableId::new("principal:qualification-pq")?,
        key_epoch: Generation::new(/*value*/ 1)?,
        verifying_key: AuthBusVerifyingKey::from_pq_spki(key.public_spki())?,
        revoked: false,
    };
    Ok((issuer, key))
}

fn pq_message(
    envelope: &QualificationEvidenceEnvelopeV1,
    issuer: &IssuerRegistration,
    key: &PqNativeSigningKey,
    expires_at_ms: u64,
) -> TestResult<SignedMessage> {
    let bytes = crate::qualification_envelope_bytes(envelope)?;
    let claims = SignedMessageClaims {
        issuer_id: issuer.issuer_id.clone(),
        key_epoch: issuer.key_epoch,
        message_id: StableId::new(format!("pq-message:{}", envelope.evidence_id))?,
        subject_id: qualification_subject(&envelope.candidate, envelope.issuer_role)?,
        scope_digest: qualification_append_scope_digest(),
        payload_digest: Digest32::of_bytes(&bytes),
        sequence: 1,
        expires_at_ms,
    };
    let signature = key
        .sign_exact_message(&claims.signing_bytes_for(AuthBusAlgorithm::MlDsa65V2))?
        .into();
    Ok(SignedMessage { claims, signature })
}

async fn unchanged(
    store: &HeptaEvidenceStore,
    frontier: Digest32,
    candidate: &EvidenceCandidateV1,
    expected_rows: usize,
) -> TestResult {
    assert_eq!(store.authbus_replay_frontier_digest().await?, frontier);
    assert_eq!(
        store
            .qualification()
            .query_claim(candidate, EvidenceClaimClassV1::MandatoryTests)
            .await?
            .len(),
        expected_rows
    );
    Ok(())
}

#[tokio::test]
async fn qualification_pq_profile_and_owner_floor_apply_before_exact_retries() -> TestResult {
    let temp = TempDir::new()?;
    let configuration = config(&temp);
    let store = HeptaEvidenceStore::open(&configuration).await?;
    let (registration, key) = pq_issuer()?;
    let envelope = evidence(
        "evidence:pq-owner",
        candidate('b'),
        EvidenceClaimClassV1::MandatoryTests,
        EvidenceIssuerRoleV1::Generator,
        now_ms(),
        /*expires*/ None,
        json!({"passed": true}),
    );
    let message = pq_message(&envelope, &registration, &key, now_ms() + 60_000)?;
    let initial = store.authbus_replay_frontier_digest().await?;
    assert!(matches!(
        store
            .qualification()
            .append_receipt(&registration, &message, &envelope)
            .await,
        Err(EvidenceError::InvalidRecord(message)) if message.contains("cryptographic profile")
    ));
    unchanged(
        &store,
        initial,
        &envelope.candidate,
        /*expected_rows*/ 0,
    )
    .await?;

    store
        .bind_authbus_profile(AuthBusAlgorithm::MlDsa65V2)
        .await?;
    let bound_profile = store.authbus_replay_frontier_digest().await?;
    assert!(matches!(
        store
            .qualification()
            .append_receipt(&registration, &message, &envelope)
            .await,
        Err(EvidenceError::InvalidRecord(message)) if message.contains("owner floor")
    ));
    unchanged(
        &store,
        bound_profile,
        &envelope.candidate,
        /*expected_rows*/ 0,
    )
    .await?;

    store.pin_authbus_issuer(&registration).await?;
    let inserted = store
        .qualification()
        .append_receipt(&registration, &message, &envelope)
        .await?;
    assert_eq!(inserted, envelope.evidence_id);
    let accepted = store.authbus_replay_frontier_digest().await?;
    assert_eq!(
        store
            .qualification()
            .append_receipt(&registration, &message, &envelope)
            .await?,
        inserted
    );
    unchanged(
        &store,
        accepted,
        &envelope.candidate,
        /*expected_rows*/ 1,
    )
    .await?;

    let revoked = IssuerRegistration {
        issuer_id: registration.issuer_id.clone(),
        key_epoch: registration.key_epoch,
        verifying_key: registration.verifying_key.clone(),
        revoked: true,
    };
    store.pin_authbus_issuer(&revoked).await?;
    let retired = store.authbus_replay_frontier_digest().await?;
    assert!(matches!(
        store
            .qualification()
            .append_receipt(&registration, &message, &envelope)
            .await,
        Err(EvidenceError::InvalidRecord(message)) if message.contains("owner floor")
    ));
    assert!(matches!(
        store
            .qualification()
            .append_receipt(&revoked, &message, &envelope)
            .await,
        Err(EvidenceError::InvalidRecord(message)) if message.contains("authentication failed")
    ));
    unchanged(
        &store,
        retired,
        &envelope.candidate,
        /*expected_rows*/ 1,
    )
    .await?;
    store.close().await;

    let reopened = HeptaEvidenceStore::open(&configuration).await?;
    assert!(matches!(
        reopened
            .qualification()
            .append_receipt(&registration, &message, &envelope)
            .await,
        Err(EvidenceError::InvalidRecord(message)) if message.contains("owner floor")
    ));
    unchanged(
        &reopened,
        retired,
        &envelope.candidate,
        /*expected_rows*/ 1,
    )
    .await?;
    reopened.close().await;
    Ok(())
}

#[tokio::test]
async fn qualification_pq_deadline_rejection_does_not_consume_replay() -> TestResult {
    let temp = TempDir::new()?;
    let store = HeptaEvidenceStore::open(&config(&temp)).await?;
    let (registration, key) = pq_issuer()?;
    store
        .bind_authbus_profile(AuthBusAlgorithm::MlDsa65V2)
        .await?;
    store.pin_authbus_issuer(&registration).await?;
    let envelope = evidence(
        "evidence:pq-deadline",
        candidate('c'),
        EvidenceClaimClassV1::MandatoryTests,
        EvidenceIssuerRoleV1::Generator,
        now_ms(),
        /*expires*/ None,
        json!({"passed": true}),
    );
    let original = store.authbus_replay_frontier_digest().await?;
    // Twice the original 300,000 ms policy maximum; no sleep or widened gate.
    let too_long = pq_message(&envelope, &registration, &key, now_ms() + 600_000)?;
    assert!(matches!(
        store
            .qualification()
            .append_receipt(&registration, &too_long, &envelope)
            .await,
        Err(EvidenceError::InvalidRecord(message)) if message.contains("Expired")
    ));
    unchanged(
        &store,
        original,
        &envelope.candidate,
        /*expected_rows*/ 0,
    )
    .await?;

    let bounded = pq_message(&envelope, &registration, &key, now_ms() + 60_000)?;
    assert_eq!(
        store
            .qualification()
            .append_receipt(&registration, &bounded, &envelope)
            .await?,
        envelope.evidence_id
    );
    assert_eq!(
        store
            .qualification()
            .query_claim(&envelope.candidate, EvidenceClaimClassV1::MandatoryTests)
            .await?
            .len(),
        1
    );
    store.close().await;
    Ok(())
}
