//! Reopening a public client must preserve one coherent durable attempt frontier.
use super::*;
use crate::FederationCancelMessageV1;
use crate::FederationCancellationReasonV1;
use crate::FederationOutboundCredentialV1;
use crate::FederationQueryMessageV1;
use crate::FederationRecoveryError;
use crate::FederationWireClientV1;
use crate::InMemoryFederationRecoveryStoreV1;
use crate::PeerCredentialRegistryV1;
use crate::PeerCredentialV1;

const NOW: u64 = 10_000_000;
const EXPIRES: u64 = NOW + 100;

type Client = FederationWireClientV1<InMemoryFederationRecoveryStoreV1>;

fn id(value: &str) -> StableId {
    StableId::new(value.to_owned()).expect("fixture identity")
}

fn limits() -> FederationRecoveryLimitsV1 {
    FederationRecoveryLimitsV1 {
        replay_capacity: 8,
        replay_per_peer_capacity: 4,
        attempt_capacity: 8,
        attempt_per_peer_capacity: 4,
    }
}

fn credentials() -> PeerCredentialRegistryV1 {
    let mut credentials = PeerCredentialRegistryV1::new();
    credentials
        .enroll(
            PeerCredentialV1::new(
                id("client"),
                id("peer"),
                id("outbound-key"),
                /*generation*/ 1,
                NOW - 100,
                EXPIRES + 100,
                [31; crate::FEDERATION_MAC_KEY_BYTES],
            )
            .expect("credential"),
        )
        .expect("enroll");
    credentials
}

fn query() -> FederationQueryMessageV1 {
    FederationQueryMessageV1 {
        query_id: id("query"),
        query_binding_digest: Digest32::of_bytes(b"query-binding"),
        scope_digest: Digest32::of_bytes(b"scope"),
        purpose_digest: Digest32::of_bytes(b"purpose"),
        generation_vector_digest: Digest32::of_bytes(b"generation"),
        maximum_results: 4,
    }
}

fn pending_client() -> Client {
    let mut client = FederationWireClientV1::open(
        id("client"),
        credentials(),
        /*replay_capacity*/ 8,
        /*replay_per_credential_capacity*/ 4,
        limits(),
        InMemoryFederationRecoveryStoreV1::default(),
        NOW,
    )
    .expect("client");
    client
        .bind_outbound_credential(
            id("peer"),
            FederationOutboundCredentialV1::new(id("outbound-key"), /*generation*/ 1)
                .expect("selector"),
        )
        .expect("bind");
    client
        .begin_query(&id("peer"), query(), NOW + 1, EXPIRES)
        .expect("durable pending query");
    client
}

fn snapshot(client: &Client) -> ClientSnapshotEnvelope {
    serde_json::from_slice(&client.recovery_snapshot().expect("snapshot"))
        .expect("canonical client envelope")
}

fn cancelled_snapshot() -> ClientSnapshotEnvelope {
    let mut client = pending_client();
    let query = query();
    client
        .cancel_query(
            &id("peer"),
            FederationCancelMessageV1 {
                query_id: query.query_id,
                query_binding_digest: query.query_binding_digest,
                cancellation_id: id("original-cancel"),
                reason: FederationCancellationReasonV1::CallerCancelled,
            },
            NOW + 2,
            EXPIRES,
        )
        .expect("durable cancellation");
    snapshot(&client)
}

fn reopen(
    mut envelope: ClientSnapshotEnvelope,
    now_unix_ms: u64,
) -> Result<Client, FederationClientError> {
    // Preserve canonical encoding and integrity so only the semantic boundary
    // under review can reject the inconsistent persisted state.
    envelope.digest =
        client_snapshot_digest(&serde_json::to_vec(&envelope.payload).expect("payload"));
    let bytes = serde_json::to_vec(&envelope).expect("canonical envelope");
    let result = FederationWireClientV1::open(
        id("client"),
        credentials(),
        /*replay_capacity*/ 8,
        /*replay_per_credential_capacity*/ 4,
        limits(),
        InMemoryFederationRecoveryStoreV1::from_snapshot(bytes),
        now_unix_ms,
    );
    eprintln!("reopen result: {:?}", result.as_ref().map(|_| ()));
    result
}

#[test]
fn valid_pending_and_cancelled_metadata_survive_reopen() {
    let pending = reopen(snapshot(&pending_client()), NOW + 3).expect("pending restored");
    let pending = snapshot(&pending);
    assert_eq!(pending.payload.attempts.len(), 1);
    assert_eq!(pending.payload.attempts[0].cancellation_id, None);
    let cancelled = reopen(cancelled_snapshot(), NOW + 3).expect("cancelled restored");
    let cancelled = snapshot(&cancelled);
    assert_eq!(cancelled.payload.attempts.len(), 1);
    assert_eq!(
        cancelled.payload.attempts[0].cancellation_id.as_deref(),
        Some("original-cancel")
    );
}

#[test]
fn missing_pending_metadata_is_rejected_on_reopen() {
    let mut envelope = snapshot(&pending_client());
    envelope.payload.attempts.clear();
    assert!(matches!(
        reopen(envelope, NOW + 3),
        Err(FederationClientError::SnapshotStateInvalid)
    ));
}

#[test]
fn metadata_for_an_unknown_attempt_is_rejected_on_reopen() {
    let mut envelope = snapshot(&pending_client());
    envelope.payload.attempts[0].query_id = "different-query".to_owned();
    assert!(matches!(
        reopen(envelope, NOW + 3),
        Err(FederationClientError::SnapshotStateInvalid)
    ));
}

#[test]
fn metadata_expiry_cannot_hide_or_extend_a_live_durable_attempt() {
    for wrong_expiry in [NOW + 1, EXPIRES + 1] {
        let mut envelope = snapshot(&pending_client());
        envelope.payload.attempts[0].expires_unix_ms = wrong_expiry;
        assert!(
            matches!(
                reopen(envelope, NOW + 3),
                Err(FederationClientError::SnapshotStateInvalid)
            ),
            "mismatched metadata expiry {wrong_expiry}"
        );
    }
}

#[test]
fn cancelled_metadata_cannot_drop_or_replace_the_durable_cancellation_id() {
    for wrong_id in [None, Some("different-cancel".to_owned())] {
        let mut envelope = cancelled_snapshot();
        envelope.payload.attempts[0].cancellation_id = wrong_id;
        assert!(matches!(
            reopen(envelope, NOW + 3),
            Err(FederationClientError::SnapshotStateInvalid)
        ));
    }
}

#[test]
fn expired_metadata_cannot_bypass_the_configured_attempt_capacity() {
    let mut envelope = snapshot(&pending_client());
    let template = envelope.payload.attempts[0].clone();
    envelope.payload.attempts = (0..=limits().attempt_capacity)
        .map(|slot| StoredClientAttempt {
            query_id: format!("query-{slot:03}"),
            expires_unix_ms: NOW + 1,
            ..template.clone()
        })
        .collect();
    assert!(matches!(
        reopen(envelope, NOW + 3),
        Err(FederationClientError::Recovery(
            FederationRecoveryError::SnapshotCapacityExceeded
        ))
    ));
}

#[test]
fn restored_frontier_cannot_exceed_the_persisted_observation_clock() {
    let mut envelope = snapshot(&pending_client());
    envelope.payload.frontiers.push(StoredClientFrontier {
        peer_id: "peer".to_owned(),
        owner_peer_id: "peer".to_owned(),
        generation: 1,
        frontier: 1,
        state_digest: *Digest32::of_bytes(b"frontier").as_array(),
        parent_witness_digest: [0; 32],
        observed_unix_ms: NOW + 10,
    });
    // Reopen itself is later than the forged witness: the comparison must be
    // against the persisted clock, not the newly observed wall clock.
    assert!(matches!(
        reopen(envelope, NOW + 20),
        Err(FederationClientError::SnapshotStateInvalid)
    ));
}

#[test]
fn oversized_outer_snapshot_is_rejected_before_decode() {
    let bytes = vec![b' '; crate::recovery::MAX_FEDERATION_RECOVERY_BYTES + 1];
    assert!(matches!(
        FederationWireClientV1::open(
            id("client"),
            credentials(),
            /*replay_capacity*/ 8,
            /*replay_per_credential_capacity*/ 4,
            limits(),
            InMemoryFederationRecoveryStoreV1::from_snapshot(bytes),
            NOW,
        ),
        Err(FederationClientError::Recovery(
            FederationRecoveryError::SnapshotCapacityExceeded
        ))
    ));
}

#[test]
fn outer_encoding_rejects_a_snapshot_that_the_bounded_store_cannot_reopen() {
    let capacity = crate::MAX_FEDERATION_ATTEMPTS;
    let limits = FederationRecoveryLimitsV1 {
        replay_capacity: capacity,
        replay_per_peer_capacity: 1024,
        attempt_capacity: capacity,
        attempt_per_peer_capacity: 1024,
    };
    let local = id("client");
    let mut recovery =
        DurableFederationStateV1::empty(local.clone(), limits, NOW).expect("recovery");
    let mut attempts = BTreeMap::new();
    for slot in 0..capacity {
        let peer = slot / limits.attempt_per_peer_capacity;
        let peer_id = id(&format!("peer-{peer:04}-{}", "p".repeat(/*n*/ 118)));
        let query_id = id(&format!("query-{slot:05}-{}", "q".repeat(/*n*/ 116)));
        let cancellation_id = id(&format!("cancel-{slot:05}-{}", "c".repeat(/*n*/ 115)));
        let binding = Digest32::of_bytes(format!("binding-{slot}").as_bytes());
        recovery
            .record_verified_frame(*binding.as_array(), &peer_id, EXPIRES)
            .expect("replay within partition capacity");
        recovery
            .begin_attempt(&peer_id, &query_id, binding, EXPIRES, NOW)
            .expect("attempt within partition capacity");
        recovery
            .observe_cancel(
                &peer_id,
                &FederationCancelMessageV1 {
                    query_id: query_id.clone(),
                    query_binding_digest: binding,
                    cancellation_id: cancellation_id.clone(),
                    reason: FederationCancellationReasonV1::CallerCancelled,
                },
                NOW,
            )
            .expect("cancel pending attempt");
        attempts.insert(
            ClientAttemptIdentity::new(&peer_id, &query_id, binding),
            ClientAttemptMetadata {
                expires_unix_ms: EXPIRES,
                cancellation_id: Some(cancellation_id),
            },
        );
    }
    let recovery = recovery.snapshot_bytes().expect("bounded durable snapshot");
    assert!(recovery.len() <= crate::recovery::MAX_FEDERATION_RECOVERY_BYTES);
    let result = encode_client_snapshot(&local, limits, recovery, &attempts, &BTreeMap::new())
        .map(|bytes| bytes.len());
    assert!(
        matches!(
            result,
            Err(FederationClientError::Recovery(
                FederationRecoveryError::SnapshotCapacityExceeded
            ))
        ),
        "outer snapshot must obey its reopen byte cap, got {result:?}"
    );
}
