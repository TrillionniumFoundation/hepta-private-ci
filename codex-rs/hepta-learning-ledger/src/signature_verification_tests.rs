use std::panic::catch_unwind;
use std::thread;

use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::ACTIVE;
use super::FIXED_INPUT_BYTES;
use super::MAX_MEMO_BYTES;
use super::MAX_MEMO_ENTRIES;
use super::SignedEvidenceError;
use super::VerifyingKey;
use super::strict_verifications;
use super::verify_exact;
use super::with_learning_evidence_signature_verification_scope;

fn retained_size() -> Option<(usize, usize)> {
    ACTIVE.with(|active| {
        active
            .borrow()
            .as_ref()
            .map(|scope| (scope.equations.len(), scope.bytes))
    })
}

#[test]
fn learning_evidence_signature_scope_reuses_only_exact_successful_equations() {
    let key = SigningKey::from_bytes(&[19; 32]);
    let other_key = SigningKey::from_bytes(&[20; 32]);
    let public = key.verifying_key().to_bytes();
    let message = b"actual signed learning evidence equation";
    let signature = key.sign(message).to_bytes();
    let start = strict_verifications();
    with_learning_evidence_signature_verification_scope(|| {
        assert_eq!(verify_exact(&public, message, &signature), Ok(()));
        assert_eq!(verify_exact(&public, message, &signature), Ok(()));
        assert_eq!(strict_verifications() - start, 1);
        for _ in 0..2 {
            assert_eq!(
                verify_exact(&other_key.verifying_key().to_bytes(), message, &signature),
                Err(SignedEvidenceError::InvalidSignature),
            );
            assert_eq!(
                verify_exact(&public, b"different message", &signature),
                Err(SignedEvidenceError::InvalidSignature),
            );
            let mut changed_signature = signature;
            changed_signature[0] ^= 1;
            assert_eq!(
                verify_exact(&public, message, &changed_signature),
                Err(SignedEvidenceError::InvalidSignature),
            );
        }
        assert_eq!(strict_verifications() - start, 7);
        assert_eq!(
            retained_size(),
            Some((1, FIXED_INPUT_BYTES + message.len())),
        );
        assert_eq!(verify_exact(&public, message, &signature), Ok(()));
        assert_eq!(strict_verifications() - start, 7);
    });
    assert_eq!(retained_size(), None);
}

#[test]
fn learning_evidence_signature_scope_does_not_retain_key_parse_failures() {
    let invalid_key = (u8::MIN..=u8::MAX)
        .map(|byte| [byte; 32])
        .find(|bytes| VerifyingKey::from_bytes(bytes).is_err())
        .expect("the real Ed25519 parser rejects a compressed point");
    let start = strict_verifications();
    with_learning_evidence_signature_verification_scope(|| {
        for _ in 0..2 {
            assert_eq!(
                verify_exact(&invalid_key, b"invalid key", &[0; 64]),
                Err(SignedEvidenceError::InvalidKey),
            );
        }
        assert_eq!(strict_verifications() - start, 2);
        assert_eq!(retained_size(), Some((0, 0)));
    });
}

#[test]
fn learning_evidence_signature_scope_capacity_only_limits_retention() {
    let key = SigningKey::from_bytes(&[21; 32]);
    let public = key.verifying_key().to_bytes();
    let messages: Vec<_> = (0..=MAX_MEMO_ENTRIES)
        .map(|index| format!("signed equation {index}").into_bytes())
        .collect();
    let signatures: Vec<_> = messages
        .iter()
        .map(|message| key.sign(message).to_bytes())
        .collect();
    let start = strict_verifications();
    with_learning_evidence_signature_verification_scope(|| {
        for (message, signature) in messages.iter().zip(&signatures).take(MAX_MEMO_ENTRIES) {
            assert_eq!(verify_exact(&public, message, signature), Ok(()));
        }
        assert_eq!(strict_verifications() - start, MAX_MEMO_ENTRIES);
        let full_size = retained_size().expect("active scope");
        assert_eq!(full_size.0, MAX_MEMO_ENTRIES);
        assert!(full_size.1 <= MAX_MEMO_BYTES);
        for _ in 0..2 {
            assert_eq!(
                verify_exact(
                    &public,
                    &messages[MAX_MEMO_ENTRIES],
                    &signatures[MAX_MEMO_ENTRIES],
                ),
                Ok(()),
            );
        }
        assert_eq!(strict_verifications() - start, MAX_MEMO_ENTRIES + 2);
        assert_eq!(verify_exact(&public, &messages[0], &signatures[0]), Ok(()),);
        assert_eq!(strict_verifications() - start, MAX_MEMO_ENTRIES + 2);
        assert_eq!(retained_size(), Some(full_size));
    });
    let oversized = vec![42; MAX_MEMO_BYTES];
    let signature = key.sign(&oversized).to_bytes();
    let start = strict_verifications();
    with_learning_evidence_signature_verification_scope(|| {
        for _ in 0..2 {
            assert_eq!(verify_exact(&public, &oversized, &signature), Ok(()));
        }
        assert_eq!(strict_verifications() - start, 2);
        assert_eq!(retained_size(), Some((0, 0)));
    });
}

#[test]
fn learning_evidence_signature_scope_restores_nested_unwind_and_thread_boundaries() {
    let key = SigningKey::from_bytes(&[22; 32]);
    let public = key.verifying_key().to_bytes();
    let message = b"scope lifetime";
    let signature = key.sign(message).to_bytes();
    let start = strict_verifications();
    with_learning_evidence_signature_verification_scope(|| {
        assert_eq!(verify_exact(&public, message, &signature), Ok(()));
        with_learning_evidence_signature_verification_scope(|| {
            assert_eq!(retained_size(), Some((0, 0)));
            assert_eq!(verify_exact(&public, message, &signature), Ok(()));
            assert_eq!(verify_exact(&public, message, &signature), Ok(()));
        });
        assert_eq!(strict_verifications() - start, 2);
        assert_eq!(verify_exact(&public, message, &signature), Ok(()));
        assert_eq!(strict_verifications() - start, 2);
        let unwind = catch_unwind(|| {
            with_learning_evidence_signature_verification_scope(|| {
                assert_eq!(verify_exact(&public, message, &signature), Ok(()));
                panic!("exercise restoration of the parent signature scope");
            });
        });
        assert!(unwind.is_err());
        assert_eq!(verify_exact(&public, message, &signature), Ok(()));
        assert_eq!(strict_verifications() - start, 3);
        let thread_verifications = thread::spawn(move || {
            assert_eq!(retained_size(), None);
            let start = strict_verifications();
            assert_eq!(verify_exact(&public, message, &signature), Ok(()));
            assert_eq!(verify_exact(&public, message, &signature), Ok(()));
            with_learning_evidence_signature_verification_scope(|| {
                assert_eq!(verify_exact(&public, message, &signature), Ok(()));
                assert_eq!(verify_exact(&public, message, &signature), Ok(()));
            });
            assert_eq!(retained_size(), None);
            strict_verifications() - start
        })
        .join()
        .expect("independent verification thread");
        assert_eq!(thread_verifications, 3);
        assert_eq!(strict_verifications() - start, 3);
        assert_eq!(verify_exact(&public, message, &signature), Ok(()));
        assert_eq!(strict_verifications() - start, 3);
    });
    assert_eq!(retained_size(), None);
    assert_eq!(verify_exact(&public, message, &signature), Ok(()));
    assert_eq!(strict_verifications() - start, 4);
}
