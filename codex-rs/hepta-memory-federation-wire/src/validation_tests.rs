use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use crate::AuthenticatedFederationFrameV1;
use crate::AuthenticatedFrontierV1;
use crate::CredentialError;
use crate::FEDERATION_MAC_KEY_BYTES;
use crate::FEDERATION_NONCE_BYTES;
use crate::FederationNonceV1;
use crate::FederationProtocolError;
use crate::FederationQueryMessageV1;
use crate::FederationResponseMessageV1;
use crate::FederationWireMessageV1;
use crate::PeerCredentialRegistryV1;
use crate::PeerCredentialV1;
use crate::ReplayCacheV1;

const NOW: u64 = 1_000;

fn id(value: &str) -> StableId {
    StableId::new(value.to_string()).expect("stable identity")
}

fn credential(effective_unix_ms: u64, expires_unix_ms: u64) -> PeerCredentialV1 {
    PeerCredentialV1::new(
        id("owner"),
        id("consumer"),
        id("directional-key"),
        /*generation*/ 1,
        effective_unix_ms,
        expires_unix_ms,
        [7; FEDERATION_MAC_KEY_BYTES],
    )
    .expect("credential")
}

fn query() -> FederationWireMessageV1 {
    FederationWireMessageV1::Query(FederationQueryMessageV1 {
        query_id: id("query"),
        query_binding_digest: Digest32::of_bytes(b"query"),
        scope_digest: Digest32::of_bytes(b"scope"),
        purpose_digest: Digest32::of_bytes(b"purpose"),
        generation_vector_digest: Digest32::of_bytes(b"generation"),
        maximum_results: 1,
    })
}

fn frontier() -> AuthenticatedFrontierV1 {
    AuthenticatedFrontierV1 {
        owner_peer_id: id("owner"),
        generation: 1,
        frontier: 10,
        state_digest: Digest32::of_bytes(b"state"),
        parent_witness_digest: Digest32::ZERO,
        observed_unix_ms: NOW,
    }
}

#[test]
fn receiver_requires_the_whole_frame_interval_inside_its_credential() {
    let issuer = credential(NOW - 100, NOW + 2_000);
    for (effective, expiry, frame_expiry) in [
        (NOW - 100, NOW + 500, NOW + 600),
        (NOW + 1, NOW + 1_000, NOW + 500),
    ] {
        let frame = AuthenticatedFederationFrameV1::seal(
            &issuer,
            NOW,
            frame_expiry,
            FederationNonceV1::from_bytes([1; FEDERATION_NONCE_BYTES]),
            query(),
        )
        .expect("issuer-valid frame");
        let mut registry = PeerCredentialRegistryV1::new();
        registry
            .enroll(credential(effective, expiry))
            .expect("receiver enrollment");
        let mut replay = ReplayCacheV1::new(/*capacity*/ 4).expect("replay");
        assert!(matches!(
            frame.verify(&id("consumer"), NOW + 2, &registry, &mut replay),
            Err(FederationProtocolError::Credential(
                CredentialError::Expired
            ))
        ));
        assert!(
            replay.is_empty(),
            "rejected metadata must not consume replay capacity"
        );
    }
}

#[test]
fn exact_credential_interval_preserves_the_verified_frame_and_digest() {
    let credential = credential(NOW, NOW + 500);
    let frame = AuthenticatedFederationFrameV1::seal(
        &credential,
        NOW,
        NOW + 500,
        FederationNonceV1::from_bytes([2; FEDERATION_NONCE_BYTES]),
        query(),
    )
    .expect("exact interval");
    let mut registry = PeerCredentialRegistryV1::new();
    registry.enroll(credential).expect("enroll");
    let mut replay = ReplayCacheV1::new(/*capacity*/ 4).expect("replay");
    let verified = frame
        .verify(&id("consumer"), NOW + 1, &registry, &mut replay)
        .expect("verify");
    assert_eq!(verified.frame(), &frame);
    assert!(!verified.frame_digest().is_zero());
    assert_eq!(replay.len(), 1);
}

#[test]
fn response_frontier_owner_is_bound_to_authenticated_sender() {
    let credential = credential(NOW - 100, NOW + 1_000);
    let response = FederationResponseMessageV1 {
        query_id: id("query"),
        query_binding_digest: Digest32::of_bytes(b"query"),
        response_digest: Digest32::of_bytes(b"response"),
        result_digest: Digest32::of_bytes(b"result"),
        frontier: frontier(),
        terminal_observed: true,
    };
    let mut frame = AuthenticatedFederationFrameV1::seal(
        &credential,
        NOW,
        NOW + 500,
        FederationNonceV1::from_bytes([3; FEDERATION_NONCE_BYTES]),
        FederationWireMessageV1::Response(response.clone()),
    )
    .expect("owner-bound response");
    let mut wrong_owner = response;
    wrong_owner.frontier.owner_peer_id = id("other-owner");
    assert!(matches!(
        AuthenticatedFederationFrameV1::seal(
            &credential,
            NOW,
            NOW + 500,
            FederationNonceV1::from_bytes([4; FEDERATION_NONCE_BYTES]),
            FederationWireMessageV1::Response(wrong_owner.clone()),
        ),
        Err(FederationProtocolError::FrontierOwnerMismatch)
    ));
    frame.message = FederationWireMessageV1::Response(wrong_owner);
    let mut registry = PeerCredentialRegistryV1::new();
    registry.enroll(credential).expect("enroll");
    let mut replay = ReplayCacheV1::new(/*capacity*/ 4).expect("replay");
    assert!(matches!(
        frame.verify(&id("consumer"), NOW + 1, &registry, &mut replay),
        Err(FederationProtocolError::FrontierOwnerMismatch)
    ));
    assert!(replay.is_empty());
}

#[test]
fn successor_must_make_progress_without_regressing_either_frontier_component() {
    let previous = frontier();
    let unchanged_position = AuthenticatedFrontierV1 {
        state_digest: Digest32::of_bytes(b"changed-state"),
        parent_witness_digest: previous.binding_digest(),
        observed_unix_ms: NOW + 1,
        ..previous.clone()
    };
    assert!(matches!(
        unchanged_position.require_successor_of(&previous),
        Err(FederationProtocolError::FrontierRollback)
    ));
    let next_generation = AuthenticatedFrontierV1 {
        generation: previous.generation + 1,
        ..unchanged_position
    };
    next_generation
        .require_successor_of(&previous)
        .expect("new generation advances");
    let regressed_frontier = AuthenticatedFrontierV1 {
        frontier: previous.frontier - 1,
        ..next_generation
    };
    assert!(matches!(
        regressed_frontier.require_successor_of(&previous),
        Err(FederationProtocolError::FrontierRollback)
    ));
}
