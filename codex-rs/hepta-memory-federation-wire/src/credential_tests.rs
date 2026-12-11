use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::CredentialError;
use super::FEDERATION_MAC_KEY_BYTES;
use super::PeerCredentialRegistryV1;
use super::PeerCredentialV1;

const NOW: u64 = 1_000;

fn id(value: &str) -> StableId {
    StableId::new(value.to_string()).expect("stable identity")
}

fn credential(key: &str, generation: u64, secret_byte: u8) -> PeerCredentialV1 {
    PeerCredentialV1::new(
        id("sender"),
        id("receiver"),
        id(key),
        generation,
        NOW - 100,
        NOW + 1_000,
        [secret_byte; FEDERATION_MAC_KEY_BYTES],
    )
    .expect("valid credential")
}

#[test]
fn rotation_and_revocation_zero_secrets_but_retain_generation_guards() {
    let mut registry = PeerCredentialRegistryV1::with_capacity(/*capacity*/ 3).expect("capacity");
    registry
        .enroll(credential(
            "key", /*generation*/ 2, /*secret_byte*/ 7,
        ))
        .expect("enroll");
    registry
        .rotate(credential(
            "key", /*generation*/ 4, /*secret_byte*/ 8,
        ))
        .expect("rotate");
    assert_eq!(
        registry
            .require_current(
                &id("sender"),
                &id("receiver"),
                &id("key"),
                /*generation*/ 2,
                NOW
            )
            .err(),
        Some(CredentialError::Revoked),
    );
    assert_eq!(
        registry
            .credentials
            .values()
            .find(|entry| entry.generation() == 2)
            .expect("retained metadata")
            .secret,
        [0; FEDERATION_MAC_KEY_BYTES],
    );
    assert_eq!(
        registry
            .require_current(
                &id("sender"),
                &id("receiver"),
                &id("key"),
                /*generation*/ 4,
                NOW
            )
            .expect("current")
            .secret,
        [8; FEDERATION_MAC_KEY_BYTES],
    );
    registry
        .revoke(
            &id("sender"),
            &id("receiver"),
            &id("key"),
            /*generation*/ 4,
        )
        .expect("revoke");
    registry
        .revoke(
            &id("sender"),
            &id("receiver"),
            &id("key"),
            /*generation*/ 4,
        )
        .expect("idempotent revoke");
    assert!(
        registry
            .credentials
            .values()
            .all(|entry| entry.secret == [0; FEDERATION_MAC_KEY_BYTES])
    );
    assert_eq!(
        registry.rotate(credential(
            "key", /*generation*/ 3, /*secret_byte*/ 9
        )),
        Err(CredentialError::NonIncreasingGeneration)
    );
    assert_eq!(
        registry.enroll(credential(
            "key", /*generation*/ 1, /*secret_byte*/ 9
        )),
        Err(CredentialError::DuplicateCredential)
    );
    assert_eq!((registry.credentials.len(), registry.revoked.len()), (2, 2));
}

#[test]
fn capacity_failure_preserves_current_trust_and_never_evicts_revocations() {
    let mut registry = PeerCredentialRegistryV1::with_capacity(/*capacity*/ 2).expect("capacity");
    registry
        .enroll(credential(
            "first", /*generation*/ 1, /*secret_byte*/ 7,
        ))
        .expect("first");
    registry
        .enroll(credential(
            "second", /*generation*/ 1, /*secret_byte*/ 8,
        ))
        .expect("second");
    assert_eq!(
        registry.rotate(credential(
            "first", /*generation*/ 2, /*secret_byte*/ 9
        )),
        Err(CredentialError::CapacityExhausted)
    );
    assert_eq!(
        registry
            .require_current(
                &id("sender"),
                &id("receiver"),
                &id("first"),
                /*generation*/ 1,
                NOW
            )
            .expect("failed rotation kept original")
            .secret,
        [7; FEDERATION_MAC_KEY_BYTES],
    );
    registry
        .revoke(
            &id("sender"),
            &id("receiver"),
            &id("second"),
            /*generation*/ 1,
        )
        .expect("revoke");
    assert_eq!(
        registry.enroll(credential(
            "third", /*generation*/ 1, /*secret_byte*/ 10
        )),
        Err(CredentialError::CapacityExhausted)
    );
    assert_eq!(
        registry
            .require_current(
                &id("sender"),
                &id("receiver"),
                &id("second"),
                /*generation*/ 1,
                NOW
            )
            .err(),
        Some(CredentialError::Revoked),
    );
    assert_eq!((registry.credentials.len(), registry.revoked.len()), (2, 1));
}
