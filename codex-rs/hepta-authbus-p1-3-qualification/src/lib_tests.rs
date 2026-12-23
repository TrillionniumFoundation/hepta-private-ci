use super::*;
use std::collections::BTreeSet;

#[test]
fn executable_negative_matrix_qualifies_without_authority() {
    let receipt = qualify().expect("real AuthBus negative matrix must qualify");
    assert_eq!(receipt.cases.len(), 4);
    assert_eq!(
        receipt
            .cases
            .iter()
            .map(|case| case.case)
            .collect::<Vec<_>>(),
        vec![
            NegativeCase::Expired,
            NegativeCase::Revoked,
            NegativeCase::Replay,
            NegativeCase::PayloadDrift,
        ]
    );
    assert!(!receipt.authority.grants_any());
    assert!(!receipt.positive_envelope_digest.is_zero());
    assert!(!receipt.qualification_digest.is_zero());
}

#[test]
fn executable_receipt_is_deterministic() {
    let first = qualify().expect("first qualification");
    let second = qualify().expect("second qualification");
    assert_eq!(first, second);
}

#[test]
fn case_evidence_binds_the_observed_typed_error() {
    let receipt = qualify().expect("qualification");
    assert_eq!(
        receipt
            .cases
            .iter()
            .map(|case| case.observed_error)
            .collect::<Vec<_>>(),
        vec!["expired", "revoked", "replay", "payload_mismatch"]
    );
    let unique = receipt
        .cases
        .iter()
        .map(|case| case.evidence_digest)
        .collect::<BTreeSet<_>>();
    assert_eq!(unique.len(), 4);
}

#[test]
fn missing_case_is_rejected() -> Result<(), Error> {
    let mut cases = qualify()?.cases;
    assert_eq!(
        cases.pop().map(|case| case.case),
        Some(NegativeCase::PayloadDrift)
    );
    assert_eq!(validate_matrix(&cases), Err(Error::MissingRequiredCase));
    Ok(())
}

#[test]
fn unexpected_success_fails_qualification() -> Result<(), Error> {
    let signing_key = SigningKey::from_bytes(&[92; 32]);
    let issuer_id = id("issuer:normal-acceptance-fixture")?;
    let key_epoch = Generation::new(/*value*/ 7).map_err(|error| {
        Error::PositivePathFailed(format!("invalid test generation: {error:?}"))
    })?;
    let scope = Digest32::of_bytes(b"normal-acceptance-scope");
    let payload = Digest32::of_bytes(b"normal-acceptance-payload");
    let claims = SignedMessageClaims {
        issuer_id: issuer_id.clone(),
        key_epoch,
        message_id: id("message:normal-acceptance-fixture")?,
        subject_id: id("subject:normal-acceptance-fixture")?,
        scope_digest: scope,
        payload_digest: payload,
        sequence: 1,
        expires_at_ms: 10_000,
    };
    let message = SignedMessage {
        signature: AuthBusSignature::Ed25519(signing_key.sign(&claims.signing_bytes()).to_bytes()),
        claims,
    };
    let issuer = IssuerRegistration {
        issuer_id,
        key_epoch,
        verifying_key: AuthBusVerifyingKey::Ed25519(signing_key.verifying_key()),
        revoked: false,
    };
    assert_eq!(
        execute_authenticate_case(
            NegativeCase::Expired,
            &message,
            &issuer,
            scope,
            payload,
            /*now_ms*/ 9_000,
            AuthBusError::Expired,
        ),
        Err(Error::UnexpectedAcceptance(NegativeCase::Expired))
    );
    Ok(())
}
