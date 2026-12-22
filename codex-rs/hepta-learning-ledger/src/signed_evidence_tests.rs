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
fn original_owner_enrollment_is_read_only_exact_and_current() {
    let mut host = trust();
    host.signers[1].roles.push(LearningEvidenceRoleV1::Observer);
    host.signers[1].revoked_at = Some(80);
    let mut owner = host.signers[1].clone();
    let verifier = LearningEvidenceVerifierV1::new(host).expect("host trust");
    owner.roles.reverse();
    assert_eq!(
        verifier.require_signer_binding(LearningEvidenceRoleV1::Evaluator, &owner, /*now*/ 50),
        Ok(())
    );
    assert_eq!(
        verifier.require_signer_binding(LearningEvidenceRoleV1::Generator, &owner, /*now*/ 50),
        Err(SignedEvidenceError::RoleMismatch)
    );
    assert_eq!(
        verifier.require_signer_binding(LearningEvidenceRoleV1::Evaluator, &owner, /*now*/ 80),
        Err(SignedEvidenceError::Revoked)
    );
    assert!(matches!(
        verifier.require_signer_binding(
            LearningEvidenceRoleV1::Evaluator,
            &owner,
            /*now*/ 101
        ),
        Err(SignedEvidenceError::Principal(_))
    ));
    let mut changed = owner.clone();
    changed.controller_id = id("substituted-controller");
    assert_eq!(
        verifier.require_signer_binding(
            LearningEvidenceRoleV1::Evaluator,
            &changed,
            /*now*/ 50
        ),
        Err(SignedEvidenceError::InvalidTrust)
    );
    changed = owner.clone();
    changed.revoked_at = None;
    assert_eq!(
        verifier.require_signer_binding(
            LearningEvidenceRoleV1::Evaluator,
            &changed,
            /*now*/ 50
        ),
        Err(SignedEvidenceError::InvalidTrust)
    );
    changed = owner.clone();
    changed.roles.push(LearningEvidenceRoleV1::Evaluator);
    assert_eq!(
        verifier.require_signer_binding(
            LearningEvidenceRoleV1::Evaluator,
            &changed,
            /*now*/ 50
        ),
        Err(SignedEvidenceError::InvalidTrust)
    );
    changed = owner;
    changed.principal.principal_id = id("unregistered");
    assert_eq!(
        verifier.require_signer_binding(
            LearningEvidenceRoleV1::Evaluator,
            &changed,
            /*now*/ 50
        ),
        Err(SignedEvidenceError::UnknownSigner)
    );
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
        /*seed*/ 2,
        b"metrics",
    );
    let verified = must(
        verifier.verify(
            LearningEvidenceRoleV1::Evaluator,
            &signed,
            b"metrics",
            /*now*/ 50,
        ),
        "actual signature before revocation",
    );
    let original = verified.clone();
    assert_eq!(verified.revalidate_current(&verifier, /*now*/ 79), Ok(()));
    assert_eq!(
        verified.revalidate_current(&verifier, /*now*/ 80),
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
        /*seed*/ 2,
        b"metrics",
    );
    let verified = must(
        verifier.verify(
            LearningEvidenceRoleV1::Evaluator,
            &signed,
            b"metrics",
            /*now*/ 50,
        ),
        "actual signature",
    );
    assert_eq!(verified.revalidate_current(&verifier, /*now*/ 20), Ok(()));
    assert_eq!(verified.revalidate_current(&verifier, /*now*/ 90), Ok(()));
    assert_eq!(
        verified.revalidate_current(&verifier, /*now*/ 19),
        Err(SignedEvidenceError::ValidityWindow)
    );
    assert_eq!(
        verified.revalidate_current(&verifier, /*now*/ 91),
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
        /*seed*/ 2,
        b"metrics",
    );
    let original = must(
        original_verifier.verify(
            LearningEvidenceRoleV1::Evaluator,
            &signed,
            b"metrics",
            /*now*/ 50,
        ),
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
            original.revalidate_current(&current, /*now*/ 50),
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
            current.verify(role, &replacement, b"metrics", /*now*/ 50),
            "replacement signature",
        );
        assert_eq!(verified.revalidate_current(&current, /*now*/ 50), Ok(()));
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
        original.revalidate_current(&removed, /*now*/ 50),
        Err(SignedEvidenceError::UnknownSigner)
    );
}

#[test]
fn learning_evidence_signature_scope_rechecks_original_live_admission() {
    use crate::signature_verification::strict_verifications;
    use crate::with_learning_evidence_signature_verification_scope;

    let verifier = must(
        LearningEvidenceVerifierV1::new(trust()),
        "actual host trust",
    );
    let payload = b"same original learning evidence payload";
    let evidence = sign(
        &verifier,
        "generator",
        LearningEvidenceRoleV1::Generator,
        /*seed*/ 1,
        payload,
    );
    let start = strict_verifications();
    with_learning_evidence_signature_verification_scope(|| {
        let first = must(
            verifier.verify(
                LearningEvidenceRoleV1::Generator,
                &evidence,
                payload,
                /*now*/ 50,
            ),
            "original actual signature",
        );
        assert_eq!(
            verifier.verify(
                LearningEvidenceRoleV1::Generator,
                &evidence,
                payload,
                /*now*/ 51
            ),
            Ok(first),
        );
        assert_eq!(strict_verifications() - start, 1);
        assert_eq!(
            verifier.verify(
                LearningEvidenceRoleV1::Generator,
                &evidence,
                payload,
                /*now*/ 91
            ),
            Err(SignedEvidenceError::ValidityWindow),
        );
        assert_eq!(
            verifier.verify(
                LearningEvidenceRoleV1::Generator,
                &evidence,
                payload,
                /*now*/ 19
            ),
            Err(SignedEvidenceError::ValidityWindow),
        );
        assert_eq!(
            verifier.verify(
                LearningEvidenceRoleV1::Evaluator,
                &evidence,
                payload,
                /*now*/ 50
            ),
            Err(SignedEvidenceError::RoleMismatch),
        );
        assert_eq!(
            verifier.verify(
                LearningEvidenceRoleV1::Generator,
                &evidence,
                b"changed physical payload",
                /*now*/ 50,
            ),
            Err(SignedEvidenceError::PayloadMismatch),
        );
        assert_eq!(
            verifier.verify(
                LearningEvidenceRoleV1::Generator,
                &evidence,
                &vec![0; MAX_PAYLOAD_BYTES + 1],
                /*now*/ 50,
            ),
            Err(SignedEvidenceError::PayloadLimit),
        );
        let mut changed_epoch = evidence.clone();
        changed_epoch.authority_epoch += 1;
        assert_eq!(
            verifier.verify(
                LearningEvidenceRoleV1::Generator,
                &changed_epoch,
                payload,
                /*now*/ 50,
            ),
            Err(SignedEvidenceError::ContextMismatch),
        );
        let mut unknown = evidence.clone();
        unknown.principal_id = id("unknown-real-signer");
        assert_eq!(
            verifier.verify(
                LearningEvidenceRoleV1::Generator,
                &unknown,
                payload,
                /*now*/ 50
            ),
            Err(SignedEvidenceError::UnknownSigner),
        );
        assert_eq!(strict_verifications() - start, 1);

        let mut revoked_host = trust();
        revoked_host.signers[0].revoked_at = Some(60);
        let revoked = must(
            LearningEvidenceVerifierV1::new(revoked_host),
            "scheduled revocation",
        );
        let scheduled = sign(
            &revoked,
            "generator",
            LearningEvidenceRoleV1::Generator,
            /*seed*/ 1,
            payload,
        );
        must(
            revoked.verify(
                LearningEvidenceRoleV1::Generator,
                &scheduled,
                payload,
                /*now*/ 50,
            ),
            "real signature before scheduled revocation",
        );
        let after_scheduled_signature = strict_verifications();
        assert_eq!(
            revoked.verify(
                LearningEvidenceRoleV1::Generator,
                &scheduled,
                payload,
                /*now*/ 60
            ),
            Err(SignedEvidenceError::Revoked),
        );
        assert_eq!(strict_verifications(), after_scheduled_signature);

        let mut current_host = trust();
        current_host.authority_epoch += 1;
        for signer in &mut current_host.signers {
            signer.principal.authority_epoch = current_host.authority_epoch;
        }
        let current = must(
            LearningEvidenceVerifierV1::new(current_host),
            "actual new host epoch",
        );
        assert_eq!(
            current.verify(
                LearningEvidenceRoleV1::Generator,
                &evidence,
                payload,
                /*now*/ 50
            ),
            Err(SignedEvidenceError::ContextMismatch),
        );
        assert_eq!(strict_verifications(), after_scheduled_signature);

        let mut corrupt = evidence.clone();
        corrupt.signature[0] ^= 1;
        for _ in 0..2 {
            assert_eq!(
                verifier.verify(
                    LearningEvidenceRoleV1::Generator,
                    &corrupt,
                    payload,
                    /*now*/ 50
                ),
                Err(SignedEvidenceError::InvalidSignature),
            );
        }
        assert_eq!(strict_verifications() - after_scheduled_signature, 2);
    });
    let after_scope = strict_verifications();
    must(
        verifier.verify(
            LearningEvidenceRoleV1::Generator,
            &evidence,
            payload,
            /*now*/ 50,
        ),
        "a later phase executes strict verification again",
    );
    assert_eq!(strict_verifications() - after_scope, 1);
}

#[test]
fn learning_evidence_signature_context_pending_rechecks_live_admission() {
    use std::cell::Cell;
    use std::future::Future;
    use std::future::poll_fn;
    use std::task::Context;
    use std::task::Poll;
    use std::task::Waker;

    use crate::LearningEvidenceSignatureContextV1;
    use crate::signature_verification::strict_verifications;

    for scheduled_revocation in [true, false] {
        let mut configured = trust();
        if scheduled_revocation {
            configured.signers[0].revoked_at = Some(60);
        }
        let verifier = must(
            LearningEvidenceVerifierV1::new(configured),
            "actual original signer registry",
        );
        let payload = b"original evidence survives suspension but not expired authority";
        let signed = sign(
            &verifier,
            "generator",
            LearningEvidenceRoleV1::Generator,
            /*seed*/ 1,
            payload,
        );
        let now = Cell::new(/*value*/ 50);
        let mut first_poll = true;
        let mut signature_context = LearningEvidenceSignatureContextV1::new();
        let start = strict_verifications();
        let mut future = Box::pin(signature_context.run_future(poll_fn(|_| {
            let result = verifier.verify(
                LearningEvidenceRoleV1::Generator,
                &signed,
                payload,
                now.get(),
            );
            if first_poll {
                first_poll = false;
                must(result, "actual strict signature before suspension");
                Poll::Pending
            } else {
                Poll::Ready(result)
            }
        })));
        let mut task = Context::from_waker(Waker::noop());
        assert!(matches!(future.as_mut().poll(&mut task), Poll::Pending));
        assert_eq!(strict_verifications() - start, 1);
        now.set(if scheduled_revocation { 60 } else { 91 });
        let rejected = match future.as_mut().poll(&mut task) {
            Poll::Ready(result) => result,
            Poll::Pending => panic!("the second original verification completes synchronously"),
        };
        let expected = if scheduled_revocation {
            SignedEvidenceError::Revoked
        } else {
            SignedEvidenceError::ValidityWindow
        };
        assert_eq!(rejected, Err(expected));
        assert_eq!(strict_verifications() - start, 1);
        drop(future);
        assert_eq!(
            signature_context.run(|| verifier.verify(
                LearningEvidenceRoleV1::Generator,
                &signed,
                payload,
                now.get(),
            )),
            Err(if scheduled_revocation {
                SignedEvidenceError::Revoked
            } else {
                SignedEvidenceError::ValidityWindow
            }),
        );
        assert_eq!(strict_verifications() - start, 1);
    }
}
