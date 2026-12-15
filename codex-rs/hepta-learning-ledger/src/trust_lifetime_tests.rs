//! Production activation remains bounded after the activation call returns.

use super::*;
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

fn activated(root_revoked_at: Option<u64>) -> ActivatedLearningTrustV1 {
    let key = SigningKey::from_bytes(&[99; 32]);
    let mut root = root(&key);
    root.revoked_at = root_revoked_at;
    must(activate_learning_trust(
        &root,
        signed_distribution(
            &key,
            LearningTrustDistributionV1 {
                distribution_id: id("bounded-trust"),
                generation: 1,
                effective_at: 20,
                trust: trust(7, 1),
            },
        ),
        None,
        /*now*/ 50,
    ))
}

#[test]
fn activated_distribution_expiry_rejects_fresh_later_signature_with_live_leaf() {
    let active = activated(None);
    let verifier = active.verifier();
    let fresh = evidence(verifier, /*issued_at*/ 95);
    let bare = must(LearningEvidenceVerifierV1::new(trust(7, 1)));
    // The leaf, payload and Ed25519 signature are all valid at95. The expired
    // root-authenticated distribution must be the reason admission stops.
    must(bare.verify(
        LearningEvidenceRoleV1::Generator,
        &fresh,
        b"current-work",
        95,
    ));
    assert_eq!(
        verifier.verify(
            LearningEvidenceRoleV1::Generator,
            &fresh,
            b"current-work",
            95
        ),
        Err(SignedEvidenceError::ValidityWindow)
    );
    assert_eq!(
        verifier.require_current(19),
        Err(SignedEvidenceError::ValidityWindow)
    );
    assert_eq!(verifier.require_current(20), Ok(()));
    assert_eq!(verifier.require_current(90), Ok(()));
    assert_eq!(
        verifier.require_current(91),
        Err(SignedEvidenceError::ValidityWindow)
    );

    let early = evidence(verifier, /*issued_at*/ 20);
    let admitted = must(verifier.verify(
        LearningEvidenceRoleV1::Generator,
        &early,
        b"current-work",
        50,
    ));
    must(admitted.revalidate_current(verifier, 90));
    assert_eq!(
        admitted.revalidate_current(verifier, 95),
        Err(SignedEvidenceError::ValidityWindow)
    );
    // Reusing the same signer-list digest without the origin distribution
    // cannot extend the lifetime of an already authenticated opaque token.
    assert_eq!(
        admitted.revalidate_current(&bare, 95),
        Err(SignedEvidenceError::ValidityWindow)
    );
    assert_eq!(
        verify_signed_actor_separation(&admitted, &admitted, 95),
        Err(SignedEvidenceError::ValidityWindow)
    );
    assert_eq!(
        verify_verified_role_separation(&admitted, &admitted, 95),
        Err(SignedEvidenceError::ValidityWindow)
    );
}

#[test]
fn scheduled_root_revocation_survives_activation_and_verifier_clone() {
    let active = activated(Some(70));
    let verifier = active.verifier().clone();
    let signed = evidence(&verifier, /*issued_at*/ 20);
    let admitted = must(verifier.verify(
        LearningEvidenceRoleV1::Generator,
        &signed,
        b"current-work",
        50,
    ));
    must(admitted.revalidate_current(&verifier, 69));
    assert_eq!(
        verifier.require_current(70),
        Err(SignedEvidenceError::Revoked)
    );
    assert_eq!(
        verifier.verify(
            LearningEvidenceRoleV1::Generator,
            &signed,
            b"current-work",
            70
        ),
        Err(SignedEvidenceError::Revoked)
    );
    let bare = must(LearningEvidenceVerifierV1::new(trust(7, 1)));
    assert_eq!(
        admitted.revalidate_current(&bare, 70),
        Err(SignedEvidenceError::Revoked)
    );
}
