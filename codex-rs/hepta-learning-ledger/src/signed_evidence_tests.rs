use super::*;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

#[track_caller]
fn must<T, E: std::fmt::Debug>(result: Result<T, E>, context: &str) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("{context}: {error:?}"),
    }
}

fn id(value: &str) -> StableId {
    must(StableId::new(value.to_owned()), "valid test id")
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn signer(
    name: &str,
    controller: &str,
    seed: u8,
    role: LearningEvidenceRoleV1,
) -> TrustedLearningSignerV1 {
    let key = SigningKey::from_bytes(&[seed; 32])
        .verifying_key()
        .to_bytes();
    TrustedLearningSignerV1 {
        principal: AuthenticatedPrincipalV1 {
            principal_id: id(name),
            credential_chain_digest: digest(name),
            signing_key_digest: Digest32::of_bytes(&key),
            scope_digest: digest("scope"),
            authority_epoch: 7,
            authenticated_at: 10,
            expires_at: 100,
        },
        controller_id: id(controller),
        verifying_key: key,
        roles: vec![role],
        revoked_at: None,
    }
}
fn trust() -> LearningEvidenceTrustV1 {
    LearningEvidenceTrustV1 {
        scope_digest: digest("scope"),
        objective_digest: digest("objective"),
        authority_epoch: 7,
        signers: vec![
            signer(
                "generator",
                "controller-a",
                /*seed*/ 1,
                LearningEvidenceRoleV1::Generator,
            ),
            signer(
                "evaluator",
                "controller-b",
                /*seed*/ 2,
                LearningEvidenceRoleV1::Evaluator,
            ),
        ],
    }
}
fn sign(
    verifier: &LearningEvidenceVerifierV1,
    name: &str,
    role: LearningEvidenceRoleV1,
    seed: u8,
    payload: &[u8],
) -> SignedLearningEvidenceV1 {
    let mut evidence = SignedLearningEvidenceV1 {
        evidence_id: id("evidence"),
        principal_id: id(name),
        role,
        trust_digest: verifier.trust_digest(),
        scope_digest: digest("scope"),
        objective_digest: digest("objective"),
        authority_epoch: 7,
        issued_at: 20,
        expires_at: 90,
        payload_digest: Digest32::of_bytes(payload),
        signature: [0; 64],
    };
    evidence.signature = SigningKey::from_bytes(&[seed; 32])
        .sign(&evidence.signing_bytes())
        .to_bytes();
    evidence
}

#[test]
fn signed_evidence_binds_actual_bytes_and_credential_not_digest_claims() {
    let verifier = must(LearningEvidenceVerifierV1::new(trust()), "host trust");
    let signed = sign(
        &verifier,
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        /*seed*/ 2,
        b"observed metrics",
    );
    let admitted = must(
        verifier.verify(
            LearningEvidenceRoleV1::Evaluator,
            &signed,
            b"observed metrics",
            /*now*/ 50,
        ),
        "authentic evidence",
    );
    assert_eq!(admitted.principal(), &trust().signers[1].principal);
    assert_eq!(
        verifier.verify(
            LearningEvidenceRoleV1::Evaluator,
            &signed,
            b"edited metrics",
            /*now*/ 50
        ),
        Err(SignedEvidenceError::PayloadMismatch)
    );
    let forged = sign(
        &verifier,
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        /*seed*/ 1,
        b"observed metrics",
    );
    assert_eq!(
        verifier.verify(
            LearningEvidenceRoleV1::Evaluator,
            &forged,
            b"observed metrics",
            /*now*/ 50
        ),
        Err(SignedEvidenceError::InvalidSignature)
    );
    let mut edited = signed;
    edited.evidence_id = id("relabelled");
    assert_eq!(
        verifier.verify(
            LearningEvidenceRoleV1::Evaluator,
            &edited,
            b"observed metrics",
            /*now*/ 50
        ),
        Err(SignedEvidenceError::InvalidSignature)
    );
}

#[test]
fn trust_epoch_revocation_scope_and_expiry_fail_closed() {
    let verifier = must(LearningEvidenceVerifierV1::new(trust()), "host trust");
    let signed = sign(
        &verifier,
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        /*seed*/ 2,
        b"metrics",
    );
    let mut new_trust = trust();
    new_trust.authority_epoch = 8;
    for signer in &mut new_trust.signers {
        signer.principal.authority_epoch = 8;
    }
    let rotated = must(LearningEvidenceVerifierV1::new(new_trust), "rotated trust");
    assert_eq!(
        rotated.verify(
            LearningEvidenceRoleV1::Evaluator,
            &signed,
            b"metrics",
            /*now*/ 50
        ),
        Err(SignedEvidenceError::ContextMismatch)
    );
    let mut revoked_trust = trust();
    revoked_trust.signers[1].revoked_at = Some(40);
    let revoked = must(
        LearningEvidenceVerifierV1::new(revoked_trust),
        "revoked trust",
    );
    let resigned = sign(
        &revoked,
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        /*seed*/ 2,
        b"metrics",
    );
    assert_eq!(
        revoked.verify(
            LearningEvidenceRoleV1::Evaluator,
            &resigned,
            b"metrics",
            /*now*/ 50
        ),
        Err(SignedEvidenceError::Revoked)
    );
    let observer_before_revocation = must(
        revoked.verify(
            LearningEvidenceRoleV1::Evaluator,
            &resigned,
            b"metrics",
            /*now*/ 30,
        ),
        "not yet revoked",
    );
    let generator_before_revocation = must(
        revoked.verify(
            LearningEvidenceRoleV1::Generator,
            &sign(
                &revoked,
                "generator",
                LearningEvidenceRoleV1::Generator,
                /*seed*/ 1,
                b"plan",
            ),
            b"plan",
            /*now*/ 30,
        ),
        "generator",
    );
    assert_eq!(
        verify_signed_role_separation(
            &generator_before_revocation,
            &observer_before_revocation,
            /*now*/ 50
        ),
        Err(SignedEvidenceError::Revoked)
    );
    assert_eq!(
        verify_signed_role_separation(
            &generator_before_revocation,
            &observer_before_revocation,
            /*now*/ 15
        ),
        Err(SignedEvidenceError::ValidityWindow)
    );
    assert_eq!(
        verifier.verify(
            LearningEvidenceRoleV1::Evaluator,
            &signed,
            b"metrics",
            /*now*/ 91
        ),
        Err(SignedEvidenceError::ValidityWindow)
    );
    let mut wrong_scope = signed.clone();
    wrong_scope.scope_digest = digest("other-scope");
    assert_eq!(
        verifier.verify(
            LearningEvidenceRoleV1::Evaluator,
            &wrong_scope,
            b"metrics",
            /*now*/ 50
        ),
        Err(SignedEvidenceError::ContextMismatch)
    );
    assert_eq!(
        verifier.verify(
            LearningEvidenceRoleV1::Observer,
            &signed,
            b"metrics",
            /*now*/ 50
        ),
        Err(SignedEvidenceError::RoleMismatch)
    );
}

#[test]
fn distinct_keys_do_not_make_one_controller_independent() {
    let mut shared = trust();
    shared.signers[1].controller_id = shared.signers[0].controller_id.clone();
    let verifier = must(LearningEvidenceVerifierV1::new(shared), "host trust");
    let generator = must(
        verifier.verify(
            LearningEvidenceRoleV1::Generator,
            &sign(
                &verifier,
                "generator",
                LearningEvidenceRoleV1::Generator,
                /*seed*/ 1,
                b"plan",
            ),
            b"plan",
            /*now*/ 50,
        ),
        "generator",
    );
    let evaluator = must(
        verifier.verify(
            LearningEvidenceRoleV1::Evaluator,
            &sign(
                &verifier,
                "evaluator",
                LearningEvidenceRoleV1::Evaluator,
                /*seed*/ 2,
                b"metrics",
            ),
            b"metrics",
            /*now*/ 50,
        ),
        "evaluator",
    );
    assert_eq!(
        verify_signed_role_separation(&generator, &evaluator, /*now*/ 50),
        Err(SignedEvidenceError::ControllerCollision)
    );
    let verifier = must(
        LearningEvidenceVerifierV1::new(trust()),
        "independent trust",
    );
    let generator = must(
        verifier.verify(
            LearningEvidenceRoleV1::Generator,
            &sign(
                &verifier,
                "generator",
                LearningEvidenceRoleV1::Generator,
                /*seed*/ 1,
                b"plan",
            ),
            b"plan",
            /*now*/ 50,
        ),
        "generator",
    );
    let evaluator = must(
        verifier.verify(
            LearningEvidenceRoleV1::Evaluator,
            &sign(
                &verifier,
                "evaluator",
                LearningEvidenceRoleV1::Evaluator,
                /*seed*/ 2,
                b"metrics",
            ),
            b"metrics",
            /*now*/ 50,
        ),
        "evaluator",
    );
    assert_eq!(
        verify_signed_role_separation(&generator, &evaluator, /*now*/ 50),
        Ok(())
    );
}

#[test]
fn observer_and_evaluator_require_pairwise_independence() {
    let mut independent = trust();
    independent.signers.push(signer(
        "observer",
        "controller-c",
        /*seed*/ 3,
        LearningEvidenceRoleV1::Observer,
    ));
    let verifier = must(LearningEvidenceVerifierV1::new(independent), "host trust");
    let observer = must(
        verifier.verify(
            LearningEvidenceRoleV1::Observer,
            &sign(
                &verifier,
                "observer",
                LearningEvidenceRoleV1::Observer,
                /*seed*/ 3,
                b"frontier",
            ),
            b"frontier",
            /*now*/ 50,
        ),
        "observer",
    );
    let evaluator = must(
        verifier.verify(
            LearningEvidenceRoleV1::Evaluator,
            &sign(
                &verifier,
                "evaluator",
                LearningEvidenceRoleV1::Evaluator,
                /*seed*/ 2,
                b"metrics",
            ),
            b"metrics",
            /*now*/ 50,
        ),
        "evaluator",
    );
    assert_eq!(
        verify_signed_independent_roles_v1(&observer, &evaluator, /*now*/ 50),
        Ok(())
    );

    let mut shared = trust();
    shared.signers.push(signer(
        "observer",
        "controller-b",
        /*seed*/ 3,
        LearningEvidenceRoleV1::Observer,
    ));
    let verifier = must(
        LearningEvidenceVerifierV1::new(shared),
        "shared controller trust",
    );
    let observer = must(
        verifier.verify(
            LearningEvidenceRoleV1::Observer,
            &sign(
                &verifier,
                "observer",
                LearningEvidenceRoleV1::Observer,
                /*seed*/ 3,
                b"frontier",
            ),
            b"frontier",
            /*now*/ 50,
        ),
        "observer",
    );
    let evaluator = must(
        verifier.verify(
            LearningEvidenceRoleV1::Evaluator,
            &sign(
                &verifier,
                "evaluator",
                LearningEvidenceRoleV1::Evaluator,
                /*seed*/ 2,
                b"metrics",
            ),
            b"metrics",
            /*now*/ 50,
        ),
        "evaluator",
    );
    assert_eq!(
        verify_signed_independent_roles_v1(&observer, &evaluator, /*now*/ 50),
        Err(SignedEvidenceError::ControllerCollision)
    );
}

#[test]
fn verified_evidence_current_check_preserves_original_window_and_scheduled_revocation() {
    let mut configured = trust();
    configured.signers[1].revoked_at = Some(80);
    let verifier = must(
        LearningEvidenceVerifierV1::new(configured),
        "scheduled registry",
    );
    let signed = sign(
        &verifier,
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        2,
        b"metrics",
    );
    let verified = must(
        verifier.verify(LearningEvidenceRoleV1::Evaluator, &signed, b"metrics", 50),
        "actual signature before revocation",
    );
    let original = verified.clone();
    assert_eq!(verified.revalidate_current(&verifier, 79), Ok(()));
    assert_eq!(
        verified.revalidate_current(&verifier, 80),
        Err(SignedEvidenceError::Revoked)
    );
    assert_eq!(
        verified, original,
        "a current check cannot rewrite historical evidence"
    );

    let verifier = must(LearningEvidenceVerifierV1::new(trust()), "current registry");
    let signed = sign(
        &verifier,
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        2,
        b"metrics",
    );
    let verified = must(
        verifier.verify(LearningEvidenceRoleV1::Evaluator, &signed, b"metrics", 50),
        "actual signature",
    );
    assert_eq!(verified.revalidate_current(&verifier, 20), Ok(()));
    assert_eq!(verified.revalidate_current(&verifier, 90), Ok(()));
    assert_eq!(
        verified.revalidate_current(&verifier, 19),
        Err(SignedEvidenceError::ValidityWindow)
    );
    assert_eq!(
        verified.revalidate_current(&verifier, 91),
        Err(SignedEvidenceError::ValidityWindow)
    );
}

#[test]
fn verified_evidence_current_check_reads_current_key_role_credential_controller_and_epoch() {
    let original_verifier = must(
        LearningEvidenceVerifierV1::new(trust()),
        "original registry",
    );
    let signed = sign(
        &original_verifier,
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        2,
        b"metrics",
    );
    let original = must(
        original_verifier.verify(LearningEvidenceRoleV1::Evaluator, &signed, b"metrics", 50),
        "actual original signature",
    );
    for change in 0..5 {
        let mut configured = trust();
        let mut role = LearningEvidenceRoleV1::Evaluator;
        let mut seed = 2;
        match change {
            0 => {
                role = LearningEvidenceRoleV1::Observer;
                configured.signers[1].roles = vec![role];
            }
            1 => {
                seed = 5;
                let key = SigningKey::from_bytes(&[seed; 32])
                    .verifying_key()
                    .to_bytes();
                configured.signers[1].verifying_key = key;
                configured.signers[1].principal.signing_key_digest = Digest32::of_bytes(&key);
            }
            2 => {
                configured.signers[1].principal.credential_chain_digest =
                    digest("replacement-credential")
            }
            3 => configured.signers[1].controller_id = id("replacement-controller"),
            _ => {
                configured.authority_epoch = 8;
                for signer in &mut configured.signers {
                    signer.principal.authority_epoch = 8;
                }
            }
        }
        let current = must(
            LearningEvidenceVerifierV1::new(configured),
            "actual current registry",
        );
        assert_eq!(
            original.revalidate_current(&current, 50),
            Err(SignedEvidenceError::ContextMismatch)
        );
        // The replacement configuration is valid: a fresh, actually signed proof
        // for its current key/role/epoch succeeds, while the old opaque proof does not.
        let mut replacement = sign(&current, "evaluator", role, seed, b"metrics");
        replacement.authority_epoch = current.authority_epoch();
        replacement.signature = SigningKey::from_bytes(&[seed; 32])
            .sign(&replacement.signing_bytes())
            .to_bytes();
        let verified = must(
            current.verify(role, &replacement, b"metrics", 50),
            "replacement signature",
        );
        assert_eq!(verified.revalidate_current(&current, 50), Ok(()));
    }
    let mut configured = trust();
    configured
        .signers
        .retain(|signer| signer.principal.principal_id != id("evaluator"));
    let removed = must(
        LearningEvidenceVerifierV1::new(configured),
        "principal removed",
    );
    assert_eq!(
        original.revalidate_current(&removed, 50),
        Err(SignedEvidenceError::UnknownSigner)
    );
}

#[test]
fn original_owner_enrollment_is_read_only_exact_and_current() {
    let mut host = trust();
    host.signers[1].roles.push(LearningEvidenceRoleV1::Observer);
    host.signers[1].revoked_at = Some(80);
    let mut owner = host.signers[1].clone();
    let verifier = must(LearningEvidenceVerifierV1::new(host), "host trust");
    owner.roles.reverse();
    assert_eq!(
        verifier.require_signer_binding(LearningEvidenceRoleV1::Evaluator, &owner, 50),
        Ok(())
    );
    assert_eq!(
        verifier.require_signer_binding(LearningEvidenceRoleV1::Generator, &owner, 50),
        Err(SignedEvidenceError::RoleMismatch)
    );
    assert_eq!(
        verifier.require_signer_binding(LearningEvidenceRoleV1::Evaluator, &owner, 80),
        Err(SignedEvidenceError::Revoked)
    );
    assert!(matches!(
        verifier.require_signer_binding(LearningEvidenceRoleV1::Evaluator, &owner, 101),
        Err(SignedEvidenceError::Principal(_))
    ));
    let mut changed = owner.clone();
    changed.controller_id = id("substituted-controller");
    assert_eq!(
        verifier.require_signer_binding(LearningEvidenceRoleV1::Evaluator, &changed, 50),
        Err(SignedEvidenceError::InvalidTrust)
    );
    changed = owner.clone();
    changed.revoked_at = None;
    assert_eq!(
        verifier.require_signer_binding(LearningEvidenceRoleV1::Evaluator, &changed, 50),
        Err(SignedEvidenceError::InvalidTrust)
    );
    changed = owner.clone();
    changed.roles.push(LearningEvidenceRoleV1::Evaluator);
    assert_eq!(
        verifier.require_signer_binding(LearningEvidenceRoleV1::Evaluator, &changed, 50),
        Err(SignedEvidenceError::InvalidTrust)
    );
    changed = owner;
    changed.principal.principal_id = id("unregistered");
    assert_eq!(
        verifier.require_signer_binding(LearningEvidenceRoleV1::Evaluator, &changed, 50),
        Err(SignedEvidenceError::UnknownSigner)
    );
}

#[test]
fn authenticated_time_recheck_rejects_expiry_and_scheduled_revocation() {
    let mut host_trust = trust();
    host_trust.signers[0].revoked_at = Some(51);
    let verifier = LearningEvidenceVerifierV1::new(host_trust).expect("host trust");
    let signed = sign(
        &verifier,
        "generator",
        LearningEvidenceRoleV1::Generator,
        /*seed*/ 1,
        b"generator payload",
    );
    verifier
        .verify(
            LearningEvidenceRoleV1::Generator,
            &signed,
            b"generator payload",
            /*now*/ 50,
        )
        .expect("initial authentication");
    assert_eq!(
        verifier.revalidate_authenticated_evidence_time(&signed, /*now*/ 50),
        Ok(())
    );
    assert_eq!(
        verifier.revalidate_authenticated_evidence_time(&signed, /*now*/ 51),
        Err(SignedEvidenceError::Revoked)
    );

    let verifier = LearningEvidenceVerifierV1::new(trust()).expect("host trust");
    let signed = sign(
        &verifier,
        "generator",
        LearningEvidenceRoleV1::Generator,
        /*seed*/ 1,
        b"generator payload",
    );
    verifier
        .verify(
            LearningEvidenceRoleV1::Generator,
            &signed,
            b"generator payload",
            /*now*/ 50,
        )
        .expect("initial authentication");
    assert_eq!(
        verifier.revalidate_authenticated_evidence_time(&signed, /*now*/ 91),
        Err(SignedEvidenceError::ValidityWindow)
    );
    assert!(
        verifier
            .revalidate_authenticated_evidence_time(&signed, /*now*/ 101)
            .is_err()
    );
}

#[test]
fn authenticated_time_recheck_preserves_original_activation_window() {
    for (expires_at, root_revoked_at, rejected) in [
        (60, None, SignedEvidenceError::ValidityWindow),
        (80, Some(60), SignedEvidenceError::Revoked),
    ] {
        let verifier = must(LearningEvidenceVerifierV1::new(trust()), "host trust")
            .with_activated_trust_window(50, expires_at, root_revoked_at);
        let signed = sign(
            &verifier,
            "generator",
            LearningEvidenceRoleV1::Generator,
            1,
            b"generator payload",
        );
        must(
            verifier.verify(
                LearningEvidenceRoleV1::Generator,
                &signed,
                b"generator payload",
                50,
            ),
            "initial authentication under original activation",
        );
        assert_eq!(
            verifier.revalidate_authenticated_evidence_time(&signed, 49),
            Err(SignedEvidenceError::ValidityWindow)
        );
        assert_eq!(
            verifier.revalidate_authenticated_evidence_time(&signed, 50),
            Ok(())
        );
        assert_eq!(
            verifier.revalidate_authenticated_evidence_time(&signed, 59),
            Ok(())
        );
        assert_eq!(
            verifier.revalidate_authenticated_evidence_time(&signed, 60),
            Err(rejected)
        );
    }
}
