use super::*;

use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

use crate::AuthenticatedPrincipalV1;
use crate::LearningEvidenceRoleV1;
use crate::TrustedLearningSignerV1;

#[path = "trust_lifetime_tests.rs"]
mod trust_lifetime_tests;

#[track_caller]
fn must<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

#[track_caller]
fn must_err<T: std::fmt::Debug, E>(result: Result<T, E>) -> E {
    match result {
        Ok(value) => panic!("unexpected success: {value:?}"),
        Err(error) => error,
    }
}

fn id(value: &str) -> StableId {
    must(StableId::new(value.to_owned()))
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn trust(epoch: u64, seed: u8) -> LearningEvidenceTrustV1 {
    let key = SigningKey::from_bytes(&[seed; 32]);
    LearningEvidenceTrustV1 {
        scope_digest: digest("scope"),
        objective_digest: digest("objective"),
        authority_epoch: epoch,
        signers: vec![TrustedLearningSignerV1 {
            principal: AuthenticatedPrincipalV1 {
                principal_id: id("generator"),
                credential_chain_digest: digest(&format!("credential-{epoch}")),
                signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
                scope_digest: digest("scope"),
                authority_epoch: epoch,
                authenticated_at: 10,
                expires_at: 100,
            },
            controller_id: id("controller"),
            verifying_key: key.verifying_key().to_bytes(),
            roles: vec![LearningEvidenceRoleV1::Generator],
            revoked_at: None,
        }],
    }
}

fn root(key: &SigningKey) -> LearningTrustRootV1 {
    LearningTrustRootV1 {
        root_id: id("root"),
        scope_digest: digest("scope"),
        verifying_key: key.verifying_key().to_bytes(),
        valid_from: 1,
        expires_at: 200,
        revoked_at: None,
    }
}

fn signed_distribution(
    root_key: &SigningKey,
    distribution: LearningTrustDistributionV1,
) -> SignedLearningTrustDistributionV1 {
    let mut signed = SignedLearningTrustDistributionV1 {
        distribution,
        root_id: id("root"),
        issued_at: 15,
        expires_at: 90,
        signature: [0; 64],
    };
    signed.signature = root_key.sign(&must(signed.signing_bytes())).to_bytes();
    signed
}

#[test]
fn trust_distribution_rotation_is_monotonic_and_content_addressed() {
    let root_key = SigningKey::from_bytes(&[99; 32]);
    let root = root(&root_key);
    let first = match activate_learning_trust(
        &root,
        signed_distribution(
            &root_key,
            LearningTrustDistributionV1 {
                distribution_id: id("trust-v1"),
                generation: 1,
                effective_at: 20,
                trust: trust(/*epoch*/ 7, /*seed*/ 1),
            },
        ),
        /*previous*/ None,
        /*now*/ 50,
    ) {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    };
    let second = match activate_learning_trust(
        &root,
        signed_distribution(
            &root_key,
            LearningTrustDistributionV1 {
                distribution_id: id("trust-v2"),
                generation: 2,
                effective_at: 30,
                trust: trust(/*epoch*/ 8, /*seed*/ 2),
            },
        ),
        Some(&first),
        /*now*/ 50,
    ) {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    };

    assert_eq!(first.generation(), 1);
    assert_eq!(second.generation(), 2);
    assert_eq!(first.root_id(), &id("root"));
    assert_eq!(first.expires_at(), 90);
    assert!(first.is_current_at(/*now*/ 89));
    assert!(!first.is_current_at(/*now*/ 90));
    assert!(!first.is_current_at(/*now*/ 91));
    assert_ne!(first.root_digest(), Digest32::ZERO);
    assert_ne!(first.distribution_digest(), second.distribution_digest());
    assert_eq!(second.verifier().authority_epoch(), 8);
}

#[test]
fn trust_distribution_rejects_bad_signature_generation_skips_and_epoch_rollback() {
    let root_key = SigningKey::from_bytes(&[99; 32]);
    let root = root(&root_key);
    let first = match activate_learning_trust(
        &root,
        signed_distribution(
            &root_key,
            LearningTrustDistributionV1 {
                distribution_id: id("trust-v1"),
                generation: 1,
                effective_at: 20,
                trust: trust(/*epoch*/ 7, /*seed*/ 1),
            },
        ),
        /*previous*/ None,
        /*now*/ 50,
    ) {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    };

    let mut bad_signature = signed_distribution(
        &root_key,
        LearningTrustDistributionV1 {
            distribution_id: id("trust-bad"),
            generation: 2,
            effective_at: 30,
            trust: trust(/*epoch*/ 8, /*seed*/ 2),
        },
    );
    bad_signature.signature[0] ^= 1;
    assert_eq!(
        must_err(activate_learning_trust(
            &root,
            bad_signature,
            Some(&first),
            /*now*/ 50
        )),
        LearningTrustDistributionError::InvalidSignature
    );

    assert_eq!(
        match activate_learning_trust(
            &root,
            signed_distribution(
                &root_key,
                LearningTrustDistributionV1 {
                    distribution_id: id("trust-v3"),
                    generation: 3,
                    effective_at: 30,
                    trust: trust(/*epoch*/ 8, /*seed*/ 2),
                },
            ),
            Some(&first),
            /*now*/ 50,
        ) {
            Ok(value) => panic!("unexpected success: {value:?}"),
            Err(error) => error,
        },
        LearningTrustDistributionError::NonMonotonicRotation
    );
    assert_eq!(
        match activate_learning_trust(
            &root,
            signed_distribution(
                &root_key,
                LearningTrustDistributionV1 {
                    distribution_id: id("trust-v2"),
                    generation: 2,
                    effective_at: 30,
                    trust: trust(/*epoch*/ 6, /*seed*/ 3),
                },
            ),
            Some(&first),
            /*now*/ 50,
        ) {
            Ok(value) => panic!("unexpected success: {value:?}"),
            Err(error) => error,
        },
        LearningTrustDistributionError::NonMonotonicRotation
    );
}

#[test]
fn trust_distribution_rejects_retroactive_effective_time() {
    let root_key = SigningKey::from_bytes(&[99; 32]);
    let root = root(&root_key);
    let mut signed = signed_distribution(
        &root_key,
        LearningTrustDistributionV1 {
            distribution_id: id("trust-retroactive"),
            generation: 1,
            effective_at: 10,
            trust: trust(/*epoch*/ 7, /*seed*/ 1),
        },
    );
    signed.issued_at = 15;
    signed.signature = root_key.sign(&must(signed.signing_bytes())).to_bytes();

    assert_eq!(
        must_err(activate_learning_trust(
            &root, signed, /*previous*/ None, /*now*/ 50
        )),
        LearningTrustDistributionError::DistributionWindow
    );
}

#[test]
fn trust_distribution_rejects_root_substitution_and_revocation() {
    let root_key = SigningKey::from_bytes(&[99; 32]);
    let root = root(&root_key);
    let signed = signed_distribution(
        &root_key,
        LearningTrustDistributionV1 {
            distribution_id: id("trust-v1"),
            generation: 1,
            effective_at: 20,
            trust: trust(/*epoch*/ 7, /*seed*/ 1),
        },
    );

    let other_key = SigningKey::from_bytes(&[100; 32]);
    let other_root = LearningTrustRootV1 {
        root_id: id("other-root"),
        scope_digest: digest("scope"),
        verifying_key: other_key.verifying_key().to_bytes(),
        valid_from: 1,
        expires_at: 200,
        revoked_at: None,
    };
    assert_eq!(
        must_err(activate_learning_trust(
            &other_root,
            signed.clone(),
            /*previous*/ None,
            /*now*/ 50
        )),
        LearningTrustDistributionError::RootMismatch
    );

    let mut revoked = root;
    revoked.revoked_at = Some(40);
    assert_eq!(
        must_err(activate_learning_trust(
            &revoked, signed, /*previous*/ None, /*now*/ 50
        )),
        LearningTrustDistributionError::InvalidRoot
    );
}

#[test]
fn admitted_distribution_retains_activation_clock_and_strict_expiry_at_owner_use()
-> Result<(), Box<dyn std::error::Error>> {
    let key = SigningKey::from_bytes(&[99; 32]);
    let signed = signed_distribution(
        &key,
        LearningTrustDistributionV1 {
            distribution_id: id("current-original-distribution"),
            generation: 1,
            effective_at: 20,
            trust: trust(7, 1),
        },
    );
    assert!(
        activate_learning_trust(
            &root(&key),
            signed.clone(),
            /*previous*/ None,
            /*now*/ 90
        )
        .is_err()
    );
    let admitted =
        activate_learning_trust(&root(&key), signed, /*previous*/ None, /*now*/ 50)?;
    assert_eq!(admitted.expires_at(), 90);
    assert!(!admitted.is_current_at(91));
    assert_eq!(admitted.revalidate_at(50), Ok(()));
    assert_eq!(admitted.revalidate_at(89), Ok(()));
    assert_eq!(
        admitted.revalidate_at(49),
        Err(LearningTrustDistributionError::ClockRegression)
    );
    assert_eq!(
        admitted.revalidate_at(90),
        Err(LearningTrustDistributionError::DistributionWindow)
    );
    assert!(!admitted.is_current_at(49));
    assert!(!admitted.is_current_at(90));
    Ok(())
}

#[test]
fn trust_distribution_cannot_outlive_scheduled_root_revocation()
-> Result<(), Box<dyn std::error::Error>> {
    let root_key = SigningKey::from_bytes(&[99; 32]);
    let mut root = root(&root_key);
    root.revoked_at = Some(60);

    let mut crossing = signed_distribution(
        &root_key,
        LearningTrustDistributionV1 {
            distribution_id: id("trust-crossing-root-revocation"),
            generation: 1,
            effective_at: 20,
            trust: trust(7, 1),
        },
    );
    crossing.expires_at = 60;
    crossing.signature = root_key.sign(&crossing.signing_bytes()?).to_bytes();
    assert_eq!(
        must_err(activate_learning_trust(&root, crossing, None, 50)),
        LearningTrustDistributionError::DistributionWindow
    );

    let mut bounded = signed_distribution(
        &root_key,
        LearningTrustDistributionV1 {
            distribution_id: id("trust-bounded-by-root-revocation"),
            generation: 1,
            effective_at: 20,
            trust: trust(7, 1),
        },
    );
    bounded.expires_at = 59;
    bounded.signature = root_key.sign(&bounded.signing_bytes()?).to_bytes();
    let activated = activate_learning_trust(&root, bounded, None, 50)?;
    assert_eq!(activated.expires_at(), 59);
    assert!(activated.is_current_at(58));
    assert!(!activated.is_current_at(59));
    assert!(!activated.is_current_at(60));
    Ok(())
}
