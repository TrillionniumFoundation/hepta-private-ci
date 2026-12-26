//! Production activation remains bounded after the activation call returns.

use super::*;
use pretty_assertions::assert_eq;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
use crate::SignedLearningEvidenceV1;
use crate::verify_signed_actor_separation;
use crate::verify_verified_role_separation;

fn evidence(verifier: &LearningEvidenceVerifierV1, issued_at: u64) -> SignedLearningEvidenceV1 {
    let mut value = SignedLearningEvidenceV1 {
        evidence_id: id("later-evidence"),
        principal_id: id("generator"),
        role: LearningEvidenceRoleV1::Generator,
        trust_digest: verifier.trust_digest(),
        scope_digest: digest("scope"),
        objective_digest: digest("objective"),
        authority_epoch: 7,
        issued_at,
        expires_at: 100,
        payload_digest: Digest32::of_bytes(b"current-work"),
        signature: [0; 64],
    };
    value.signature = SigningKey::from_bytes(&[1; 32])
        .sign(&value.signing_bytes())
        .to_bytes();
    value
}

fn activated(root_revoked_at: Option<u64>) -> TestResult<ActivatedLearningTrustV1> {
    let key = SigningKey::from_bytes(&[99; 32]);
    let mut root = root(&key);
    root.revoked_at = root_revoked_at;
    let mut signed = signed_distribution(
        &key,
        LearningTrustDistributionV1 {
            distribution_id: id("bounded-trust"),
            generation: 1,
            effective_at: 20,
            trust: trust(/*epoch*/ 7, /*seed*/ 1),
        },
    );
    if let Some(revoked_at) = root_revoked_at {
        // Current activation requires distribution expiry strictly before revocation.
        signed.expires_at = revoked_at
            .checked_sub(/*rhs*/ 1)
            .ok_or("positive revocation")?;
        signed.signature = key.sign(&signed.signing_bytes()?).to_bytes();
    }
    Ok(activate_learning_trust(
        &root, signed, /*previous*/ None, /*now*/ 50,
    )?)
}

#[test]
fn activated_distribution_expiry_rejects_fresh_later_signature_with_live_leaf() -> TestResult<()> {
    let active = activated(/*root_revoked_at*/ None)?;
    let verifier = active.verifier();
    let fresh = evidence(verifier, /*issued_at*/ 95);
    let bare = must(LearningEvidenceVerifierV1::new(trust(
        /*epoch*/ 7, /*seed*/ 1,
    )));
    // The leaf, payload and Ed25519 signature are all valid at95. The expired
    // root-authenticated distribution must be the reason admission stops.
    must(bare.verify(
        LearningEvidenceRoleV1::Generator,
        &fresh,
        b"current-work",
        /*now*/ 95,
    ));
    assert_eq!(
        verifier.verify(
            LearningEvidenceRoleV1::Generator,
            &fresh,
            b"current-work",
            /*now*/ 95
        ),
        Err(SignedEvidenceError::ValidityWindow)
    );
    assert_eq!(
        verifier.require_current(/*now*/ 19),
        Err(SignedEvidenceError::ValidityWindow)
    );
    assert_eq!(
        verifier.require_current(/*now*/ 20),
        Err(SignedEvidenceError::ValidityWindow)
    );
    assert_eq!(
        verifier.require_current(/*now*/ 49),
        Err(SignedEvidenceError::ValidityWindow)
    );
    assert_eq!(verifier.require_current(/*now*/ 50), Ok(()));
    assert_eq!(verifier.require_current(/*now*/ 89), Ok(()));
    assert_eq!(
        verifier.require_current(/*now*/ 90),
        Err(SignedEvidenceError::ValidityWindow)
    );
    assert_eq!(
        verifier.require_current(/*now*/ 91),
        Err(SignedEvidenceError::ValidityWindow)
    );

    let early = evidence(verifier, /*issued_at*/ 20);
    let admitted = must(verifier.verify(
        LearningEvidenceRoleV1::Generator,
        &early,
        b"current-work",
        /*now*/ 50,
    ));
    must(admitted.revalidate_current(verifier, /*now*/ 89));
    assert_eq!(
        admitted.revalidate_current(verifier, /*now*/ 95),
        Err(SignedEvidenceError::ValidityWindow)
    );
    // Reusing the same signer-list digest without the origin distribution
    // cannot extend the lifetime of an already authenticated opaque token.
    assert_eq!(
        admitted.revalidate_current(&bare, /*now*/ 95),
        Err(SignedEvidenceError::ValidityWindow)
    );
    assert_eq!(
        verify_signed_actor_separation(&admitted, &admitted, /*now*/ 95),
        Err(SignedEvidenceError::ValidityWindow)
    );
    assert_eq!(
        verify_verified_role_separation(&admitted, &admitted, /*now*/ 95),
        Err(SignedEvidenceError::ValidityWindow)
    );
    Ok(())
}

#[test]
fn scheduled_root_revocation_survives_activation_and_verifier_clone() -> TestResult<()> {
    let active = activated(Some(70))?;
    let verifier = active.verifier().clone();
    let signed = evidence(&verifier, /*issued_at*/ 20);
    let admitted = must(verifier.verify(
        LearningEvidenceRoleV1::Generator,
        &signed,
        b"current-work",
        /*now*/ 50,
    ));
    must(admitted.revalidate_current(&verifier, /*now*/ 68));
    assert_eq!(
        verifier.require_current(/*now*/ 69),
        Err(SignedEvidenceError::ValidityWindow)
    );
    assert_eq!(
        verifier.require_current(/*now*/ 70),
        Err(SignedEvidenceError::Revoked)
    );
    assert_eq!(
        verifier.verify(
            LearningEvidenceRoleV1::Generator,
            &signed,
            b"current-work",
            /*now*/ 70
        ),
        Err(SignedEvidenceError::Revoked)
    );
    let bare = must(LearningEvidenceVerifierV1::new(trust(
        /*epoch*/ 7, /*seed*/ 1,
    )));
    assert_eq!(
        admitted.revalidate_current(&bare, /*now*/ 70),
        Err(SignedEvidenceError::Revoked)
    );
    Ok(())
}
