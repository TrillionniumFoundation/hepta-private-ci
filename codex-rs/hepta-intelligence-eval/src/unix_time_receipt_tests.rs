//! Virtual-clock cryptographic boundary tests; no calendar efficacy claim.
use super::*;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

fn id(s: &str) -> StableId {
    StableId::new(s).expect("test id")
}
fn fixture(
    issued: u64,
    expires: u64,
    revoked_at: Option<u64>,
) -> (LearningEvidenceVerifierV1, SignedLearningEvidenceV1) {
    let key = SigningKey::from_bytes(&[23; 32]);
    let scope = Digest32::of_bytes(b"test-scope");
    let objective = Digest32::of_bytes(b"test-objective");
    let verifier = LearningEvidenceVerifierV1::new(LearningEvidenceTrustV1 {
        scope_digest: scope,
        objective_digest: objective,
        authority_epoch: 1,
        signers: vec![TrustedLearningSignerV1 {
            principal: AuthenticatedPrincipalV1 {
                principal_id: id("observer"),
                credential_chain_digest: Digest32::of_bytes(b"test-chain"),
                signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
                scope_digest: scope,
                authority_epoch: 1,
                authenticated_at: 10,
                expires_at: expires,
            },
            controller_id: id("observer-controller"),
            verifying_key: key.verifying_key().to_bytes(),
            roles: vec![LearningEvidenceRoleV1::Observer],
            revoked_at,
        }],
    })
    .expect("host trust");
    let mut evidence = SignedLearningEvidenceV1 {
        evidence_id: id("original"),
        principal_id: id("observer"),
        role: LearningEvidenceRoleV1::Observer,
        trust_digest: verifier.trust_digest(),
        scope_digest: scope,
        objective_digest: objective,
        authority_epoch: 1,
        issued_at: issued,
        expires_at: expires,
        payload_digest: Digest32::of_bytes(b"original payload\n"),
        signature: [0; 64],
    };
    evidence.signature = key.sign(&evidence.signing_bytes()).to_bytes();
    (verifier, evidence)
}

fn receipt(
    v: &LearningEvidenceVerifierV1,
    e: &SignedLearningEvidenceV1,
    now: u64,
) -> Result<VerifiedUnixMillisecondTimeReceiptV1, UnixTimeReceiptErrorV1> {
    VerifiedUnixMillisecondTimeReceiptV1::verify_original(
        LearningEvidenceRoleV1::Observer,
        e,
        b"original payload\n",
        v,
        UnixMillisecondsV1(now),
    )
}

#[test]
fn original_signed_bytes_survive_exact_checked_derivation() {
    let (verifier, original) = fixture(20, 90, None);
    let signing_bytes = original.signing_bytes();
    let derived = receipt(&verifier, &original, 50).expect("valid original milliseconds");
    assert_eq!(
        (
            derived.issued_at(),
            derived.expires_at(),
            derived.verified_at()
        ),
        (
            UnixMicrosecondsV1(20_000),
            UnixMicrosecondsV1(90_000),
            UnixMicrosecondsV1(50_000)
        )
    );
    assert_eq!(derived.original(), &original);
    assert_eq!(derived.original().signing_bytes(), signing_bytes);
    assert_eq!(derived.original_payload(), b"original payload\n");
    assert_eq!(derived.authority(), AuthorityPosture::DENY_ALL);
    assert_ne!(derived.digest(), original.payload_digest);
}

#[test]
fn scaling_signed_issued_at_and_reusing_the_signature_is_rejected() {
    let (verifier, mut original) = fixture(20, 90_000, None);
    original.issued_at *= 1_000;
    assert_eq!(
        receipt(&verifier, &original, 50_000),
        Err(UnixTimeReceiptErrorV1::Evidence(
            SignedEvidenceError::InvalidSignature
        ))
    );
}

#[test]
fn verifier_runs_before_conversion_and_overflow_never_wraps() {
    let issued = u64::MAX / 1_000 + 1;
    let (verifier, mut original) = fixture(issued, u64::MAX, None);
    assert_eq!(
        receipt(&verifier, &original, issued),
        Err(UnixTimeReceiptErrorV1::Overflow)
    );
    original.signature[0] ^= 1;
    assert_eq!(
        receipt(&verifier, &original, issued),
        Err(UnixTimeReceiptErrorV1::Evidence(
            SignedEvidenceError::InvalidSignature
        ))
    );
    assert_eq!(
        UnixMillisecondsV1(u64::MAX / 1_000).checked_microseconds(),
        Ok(UnixMicrosecondsV1((u64::MAX / 1_000) * 1_000))
    );
}

#[test]
fn current_revocation_expiry_role_and_payload_checks_remain_original() {
    let (verifier, original) = fixture(20, 90, Some(80));
    let derived = receipt(&verifier, &original, 50).expect("before revocation");
    assert!(
        derived
            .revalidate_current(&verifier, UnixMillisecondsV1(79))
            .is_ok()
    );
    assert_eq!(
        derived.revalidate_current(&verifier, UnixMillisecondsV1(80)),
        Err(UnixTimeReceiptErrorV1::Evidence(
            SignedEvidenceError::Revoked
        ))
    );
    let (unrevoked, fresh) = fixture(20, 90, None);
    assert!(
        derived
            .revalidate_current(&unrevoked, UnixMillisecondsV1(50))
            .is_err()
    );
    assert!(receipt(&unrevoked, &fresh, 91).is_err());
    assert!(
        VerifiedUnixMillisecondTimeReceiptV1::verify_original(
            LearningEvidenceRoleV1::Generator,
            &fresh,
            b"original payload\n",
            &unrevoked,
            UnixMillisecondsV1(50)
        )
        .is_err()
    );
    assert!(
        VerifiedUnixMillisecondTimeReceiptV1::verify_original(
            LearningEvidenceRoleV1::Observer,
            &fresh,
            b"rewritten payload",
            &unrevoked,
            UnixMillisecondsV1(50)
        )
        .is_err()
    );
}
