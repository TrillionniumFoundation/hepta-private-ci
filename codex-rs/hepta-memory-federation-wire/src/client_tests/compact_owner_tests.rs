use pretty_assertions::assert_eq;

use super::support::*;
use crate::*;

fn compact_credentials() -> CompactPeerCredentialRegistryV2 {
    let mut credentials =
        CompactPeerCredentialRegistryV2::with_capacity(2).expect("two directions");
    credentials
        .enroll(credential(
            "peer-a", "peer-b", "key-a-b", /*generation*/ 1, /*byte*/ 81,
        ))
        .expect("A->B credential");
    credentials
        .enroll(credential(
            "peer-b", "peer-a", "key-b-a", /*generation*/ 1, /*byte*/ 82,
        ))
        .expect("B->A credential");
    credentials
}

#[test]
fn compact_owners_rotate_at_capacity_and_recheck_pending_request_authority() {
    let mut client = FederationWireClientV1::open_compact_v2(
        id("peer-a"),
        compact_credentials(),
        /*replay_capacity*/ 32,
        /*replay_per_credential_capacity*/ 8,
        limits(),
        InMemoryFederationRecoveryStoreV1::default(),
        NOW,
    )
    .expect("compact client");
    let mut server = FederationWireHostV1::open_compact_v2(
        id("peer-b"),
        compact_credentials(),
        /*replay_capacity*/ 32,
        /*replay_per_credential_capacity*/ 8,
        limits(),
        InMemoryFederationRecoveryStoreV1::default(),
        NOW,
    )
    .expect("compact server");
    client
        .bind_outbound_credential(
            id("peer-b"),
            FederationOutboundCredentialV1::new(id("key-a-b"), /*generation*/ 1).expect("selector"),
        )
        .expect("client selector");
    server
        .bind_outbound_credential(
            id("peer-a"),
            FederationOutboundCredentialV1::new(id("key-b-a"), /*generation*/ 1).expect("selector"),
        )
        .expect("server selector");

    let old_query = query();
    let old_payload = client
        .begin_query(&id("peer-b"), old_query.clone(), NOW + 1, NOW + 20_000)
        .expect("old generation query");
    let FederationHostAdmissionV1::Query(old_admission) = server
        .admit(&id("peer-a"), &old_payload, NOW + 2)
        .expect("old generation admission")
    else {
        panic!("query admission")
    };
    let before_rotation = server.recovery_snapshot().expect("pending snapshot");
    server
        .rotate_credential(credential(
            "peer-a", "peer-b", "key-a-b", /*generation*/ 2, /*byte*/ 83,
        ))
        .expect("rotation at full directional capacity");
    assert!(matches!(
        server.complete_query(old_admission, result(/*frontier*/ 500, NOW + 3), NOW + 3),
        Err(FederationHostError::Credential(CredentialError::Revoked))
    ));
    assert!(matches!(
        server.admit(&id("peer-a"), &old_payload, NOW + 3),
        Err(FederationHostError::Protocol(
            FederationProtocolError::Credential(CredentialError::Revoked)
        ))
    ));
    assert_eq!(
        server
            .recovery_snapshot()
            .expect("unchanged pending snapshot"),
        before_rotation
    );

    client
        .rotate_credential(credential(
            "peer-a", "peer-b", "key-a-b", /*generation*/ 2, /*byte*/ 83,
        ))
        .expect("client rotation at capacity");
    let before_new_query = client.recovery_snapshot().expect("old client intent");
    assert!(matches!(
        client.begin_query(&id("peer-b"), query(), NOW + 4, NOW + 20_000),
        Err(FederationClientError::Credential(CredentialError::Revoked))
    ));
    assert_eq!(
        client.recovery_snapshot().expect("unchanged client intent"),
        before_new_query
    );
    client
        .bind_outbound_credential(
            id("peer-b"),
            FederationOutboundCredentialV1::new(id("key-a-b"), /*generation*/ 2).expect("selector"),
        )
        .expect("new client selector");
    let current_query = FederationQueryMessageV1 {
        query_id: id("compact-current-query"),
        query_binding_digest: digest(b"compact-current-binding"),
        ..query()
    };
    let payload = client
        .begin_query(&id("peer-b"), current_query.clone(), NOW + 4, NOW + 20_000)
        .expect("current query");
    let FederationHostAdmissionV1::Query(admitted) = server
        .admit(&id("peer-a"), &payload, NOW + 5)
        .expect("current admission")
    else {
        panic!("query admission")
    };
    let response = server
        .complete_query(admitted, result(/*frontier*/ 501, NOW + 6), NOW + 6)
        .expect("current completion");
    let verified = client
        .admit(&id("peer-b"), &response, NOW + 7)
        .expect("correlated current response");
    let FederationWireMessageV1::Response(response) = verified.message() else {
        panic!("response")
    };
    assert_eq!(
        (&response.query_id, response.query_binding_digest),
        (&current_query.query_id, current_query.query_binding_digest)
    );

    // Rotation does not discard the older durable intent: the current key can
    // still cancel that exact pending query, and both owners correlate its ACK.
    let cancellation = FederationCancelMessageV1 {
        query_id: old_query.query_id,
        query_binding_digest: old_query.query_binding_digest,
        cancellation_id: id("compact-old-query-cancel"),
        reason: FederationCancellationReasonV1::CallerCancelled,
    };
    let cancel = client
        .cancel_query(&id("peer-b"), cancellation.clone(), NOW + 8, NOW + 20_000)
        .expect("original pending intent remains");
    let FederationHostAdmissionV1::Reply(ack) = server
        .admit(&id("peer-a"), &cancel, NOW + 9)
        .expect("current credential cancels original intent")
    else {
        panic!("cancel ACK")
    };
    let verified = client
        .admit(&id("peer-b"), &ack, NOW + 10)
        .expect("correlated cancellation ACK");
    assert_eq!(
        verified.message(),
        &FederationWireMessageV1::CancelAck(FederationCancelAckMessageV1 {
            query_id: cancellation.query_id,
            query_binding_digest: cancellation.query_binding_digest,
            cancellation_id: cancellation.cancellation_id,
            disposition: FederationCancellationDispositionV1::ObservedBeforeTerminal,
            observed_unix_ms: NOW + 9,
        })
    );
    server
        .revoke_credential(
            &id("peer-a"),
            &id("peer-b"),
            &id("key-a-b"),
            /*generation*/ 2,
        )
        .expect("strict first revoke");
    assert!(matches!(
        server.revoke_credential(
            &id("peer-a"),
            &id("peer-b"),
            &id("key-a-b"),
            /*generation*/ 2
        ),
        Err(FederationHostError::Credential(CredentialError::Revoked))
    ));
}

#[test]
fn legacy_client_constructor_preserves_rotation_capacity_and_idempotent_revoke() {
    let mut credentials = PeerCredentialRegistryV1::with_capacity(2).expect("legacy capacity");
    credentials
        .enroll(credential(
            "peer-a", "peer-b", "key-a-b", /*generation*/ 1, /*byte*/ 81,
        ))
        .expect("outbound credential");
    credentials
        .enroll(credential(
            "peer-b", "peer-a", "key-b-a", /*generation*/ 1, /*byte*/ 82,
        ))
        .expect("inbound credential");
    let mut client = FederationWireClientV1::open(
        id("peer-a"),
        credentials,
        /*replay_capacity*/ 32,
        /*replay_per_credential_capacity*/ 8,
        limits(),
        InMemoryFederationRecoveryStoreV1::default(),
        NOW,
    )
    .expect("legacy client");
    client
        .bind_outbound_credential(
            id("peer-b"),
            FederationOutboundCredentialV1::new(id("key-a-b"), /*generation*/ 1).expect("selector"),
        )
        .expect("legacy selector");
    assert!(matches!(
        client.rotate_credential(credential(
            "peer-a", "peer-b", "key-a-b", /*generation*/ 2, /*byte*/ 83,
        )),
        Err(FederationClientError::Credential(
            CredentialError::CapacityExhausted
        ))
    ));
    let payload = client
        .begin_query(&id("peer-b"), query(), NOW + 1, NOW + 20_000)
        .expect("failed rotation preserves the old current credential");
    let mut server = open_server(InMemoryFederationRecoveryStoreV1::default(), NOW);
    assert!(matches!(
        server.admit(&id("peer-a"), &payload, NOW + 2),
        Ok(FederationHostAdmissionV1::Query(_))
    ));
    client
        .revoke_credential(
            &id("peer-a"),
            &id("peer-b"),
            &id("key-a-b"),
            /*generation*/ 1,
        )
        .expect("legacy revoke");
    client
        .revoke_credential(
            &id("peer-a"),
            &id("peer-b"),
            &id("key-a-b"),
            /*generation*/ 1,
        )
        .expect("legacy repeated revoke remains idempotent");
}
