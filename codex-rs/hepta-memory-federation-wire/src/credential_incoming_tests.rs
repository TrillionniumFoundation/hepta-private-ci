use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::CredentialError;
use super::FEDERATION_MAC_KEY_BYTES;
use super::MAX_FEDERATION_CREDENTIAL_ENTRIES;
// The donor requires strict revoke and compact capacity semantics. Keep those
// tests on the explicit V2 owner instead of changing the existing V1 contract.
use super::CompactPeerCredentialRegistryV2 as PeerCredentialRegistryV1;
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
fn rotation_and_revocation_drop_retired_secrets_but_retain_generation_guards() {
    let mut registry = PeerCredentialRegistryV1::with_capacity(3).expect("capacity");
    registry.enroll(credential("key", 2, 7)).expect("enroll");
    registry.rotate(credential("key", 4, 8)).expect("rotate");
    assert_eq!(
        registry
            .require_current(&id("sender"), &id("receiver"), &id("key"), 2, NOW)
            .err(),
        Some(CredentialError::Revoked),
    );
    assert_eq!((registry.len(), registry.active_len()), (1, 1));
    let entry = registry
        .entries
        .values()
        .next()
        .expect("one directional key");
    assert_eq!(entry.revoked_through_generation, 2);
    assert_eq!(
        entry
            .current
            .as_ref()
            .expect("only current secret")
            .generation(),
        4
    );
    assert_eq!(
        registry
            .require_current(&id("sender"), &id("receiver"), &id("key"), 4, NOW)
            .expect("current")
            .secret,
        [8; FEDERATION_MAC_KEY_BYTES],
    );
    registry
        .revoke(&id("sender"), &id("receiver"), &id("key"), 4)
        .expect("revoke");
    registry
        .revoke_idempotent(&id("sender"), &id("receiver"), &id("key"), 4)
        .expect("idempotent revoke");
    assert_eq!((registry.len(), registry.active_len()), (1, 0));
    assert!(
        registry
            .entries
            .values()
            .all(|entry| entry.current.is_none())
    );
    assert_eq!(
        registry
            .entries
            .values()
            .next()
            .expect("retained floor")
            .revoked_through_generation,
        4
    );
    assert_eq!(
        registry.rotate(credential("key", 3, 9)),
        Err(CredentialError::NonIncreasingGeneration)
    );
    assert_eq!(
        registry.enroll(credential("key", 1, 9)),
        Err(CredentialError::Revoked)
    );
}

#[test]
fn capacity_failure_preserves_current_trust_and_never_evicts_revocations() {
    let mut registry = PeerCredentialRegistryV1::with_capacity(2).expect("capacity");
    registry.enroll(credential("first", 1, 7)).expect("first");
    registry.enroll(credential("second", 1, 8)).expect("second");
    // A compact generation floor lets an existing key rotate at full capacity.
    registry
        .rotate(credential("first", 2, 9))
        .expect("rotation reuses key record");
    assert_eq!(
        registry.enroll(credential("third", 1, 10)),
        Err(CredentialError::CapacityExhausted)
    );
    assert_eq!(
        registry
            .require_current(&id("sender"), &id("receiver"), &id("first"), 2, NOW)
            .expect("failed enrollment kept current trust")
            .secret,
        [9; FEDERATION_MAC_KEY_BYTES],
    );
    assert_eq!(
        registry
            .require_current(&id("sender"), &id("receiver"), &id("first"), 1, NOW)
            .err(),
        Some(CredentialError::Revoked),
    );
    registry
        .revoke(&id("sender"), &id("receiver"), &id("second"), 1)
        .expect("revoke");
    assert_eq!(
        registry.enroll(credential("third", 1, 10)),
        Err(CredentialError::CapacityExhausted)
    );
    assert_eq!(
        registry
            .require_current(&id("sender"), &id("receiver"), &id("second"), 1, NOW)
            .err(),
        Some(CredentialError::Revoked),
    );
    assert_eq!((registry.len(), registry.active_len()), (2, 1));
}

#[test]
fn compatibility_helpers_keep_existing_limits_and_strict_revocation_contract() {
    assert!(matches!(
        PeerCredentialRegistryV1::with_capacity(0),
        Err(CredentialError::InvalidCapacity(0))
    ));
    assert!(matches!(
        PeerCredentialRegistryV1::with_capacity(MAX_FEDERATION_CREDENTIAL_ENTRIES + 1),
        Err(CredentialError::InvalidCapacity(value))
            if value == MAX_FEDERATION_CREDENTIAL_ENTRIES + 1
    ));
    let mut registry = PeerCredentialRegistryV1::with_capacity(1).expect("capacity");
    assert_eq!(
        registry.revoke_idempotent(&id("sender"), &id("receiver"), &id("unknown"), 1),
        Err(CredentialError::MissingCredential)
    );
    registry.enroll(credential("key", 1, 7)).expect("enroll");
    assert_eq!(
        registry.revoke_idempotent(&id("sender"), &id("receiver"), &id("key"), 0),
        Err(CredentialError::ZeroGeneration)
    );
    registry
        .require_current(&id("sender"), &id("receiver"), &id("key"), 1, NOW)
        .expect("invalid revocation leaves current key intact");
    registry
        .revoke(&id("sender"), &id("receiver"), &id("key"), 1)
        .expect("strict revoke");
    assert_eq!(
        registry.revoke(&id("sender"), &id("receiver"), &id("key"), 1),
        Err(CredentialError::Revoked)
    );
    registry
        .revoke_idempotent(&id("sender"), &id("receiver"), &id("key"), 1)
        .expect("explicit idempotent acknowledgement");
}
