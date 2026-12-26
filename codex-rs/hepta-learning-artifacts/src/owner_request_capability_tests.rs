use std::collections::BTreeSet;

use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::ArtifactOwnerActionV1;
use super::ArtifactOwnerCapabilityError;
use super::ArtifactOwnerClientGrantV1;
use super::ArtifactOwnerKeyringV1;
use super::MAX_PAYLOAD_BYTES;
use super::SignedArtifactOwnerRequestV1;
use super::VerifiedArtifactOwnerRequestV1;
use crate::test_support::FixtureValue;

fn id(value: &str) -> StableId {
    StableId::new(value.to_owned()).fixture("valid ID")
}

fn grant(key: &SigningKey, client: &str) -> ArtifactOwnerClientGrantV1 {
    ArtifactOwnerClientGrantV1 {
        client_id: id(client),
        verifying_key: key.verifying_key().to_bytes(),
        valid_from: 10,
        expires_at: 100,
        revoked_at: None,
        allowed_actions: BTreeSet::from([ArtifactOwnerActionV1::Status]),
    }
}

fn request(key: &SigningKey) -> SignedArtifactOwnerRequestV1 {
    let mut request = SignedArtifactOwnerRequestV1 {
        keyring_generation: 7,
        request_id: id("request-one"),
        client_id: id("operator"),
        action: ArtifactOwnerActionV1::Status,
        issued_at: 20,
        expires_at: 30,
        nonce: id("request-one"),
        payload: Vec::new(),
        signature: [0; 64],
    };
    sign(key, &mut request);
    request
}

fn sign(key: &SigningKey, request: &mut SignedArtifactOwnerRequestV1) {
    request.signature = key.sign(&request.signing_bytes()).to_bytes();
}

fn rejected(
    result: Result<VerifiedArtifactOwnerRequestV1, ArtifactOwnerCapabilityError>,
    expected: ArtifactOwnerCapabilityError,
) {
    assert_eq!(result.err(), Some(expected));
}

// Retain the original233 named case and each of its identity/authority/action
// assertions. Fixture error handling and public immutable accessors are adapted.
#[test]
fn signed_request_is_action_scoped_current_and_replay_identified() {
    let key = SigningKey::from_bytes(&[41; 32]);
    let keyring = ArtifactOwnerKeyringV1::new(/*generation*/ 7, vec![grant(&key, "operator")])
        .fixture("keyring");
    let request = request(&key);
    let encoded = request.encode();
    let decoded = SignedArtifactOwnerRequestV1::decode(&encoded).fixture("decode");
    let verified = keyring.verify(&decoded, /*now*/ 21).fixture("verify");
    assert_eq!(verified.request_digest(), request.request_digest());
    assert_eq!(verified.keyring_digest(), keyring.digest());
    assert!(!verified.authority().grants_any());
    assert_eq!(verified.request(), &request);

    let mut denied = request;
    denied.action = ArtifactOwnerActionV1::Shutdown;
    sign(&key, &mut denied);
    rejected(
        keyring.verify(&denied, /*now*/ 21),
        ArtifactOwnerCapabilityError::ActionDenied,
    );
}

#[test]
fn signed_request_requires_live_grant_and_current_request_window() {
    let key = SigningKey::from_bytes(&[42; 32]);
    let keyring = ArtifactOwnerKeyringV1::new(/*generation*/ 7, vec![grant(&key, "operator")])
        .fixture("keyring");
    let original = request(&key);
    keyring
        .verify(&original, /*now*/ 30)
        .fixture("inclusive request expiry");
    rejected(
        keyring.verify(&original, /*now*/ 31),
        ArtifactOwnerCapabilityError::RequestContext,
    );

    let mut early = original.clone();
    early.issued_at = 10;
    early.expires_at = 20;
    sign(&key, &mut early);
    rejected(
        keyring.verify(&early, /*now*/ 9),
        ArtifactOwnerCapabilityError::ClientRevoked,
    );
    keyring
        .verify(&early, /*now*/ 10)
        .fixture("grant starts now");

    let mut skew = original.clone();
    skew.issued_at = 26;
    sign(&key, &mut skew);
    keyring
        .verify(&skew, /*now*/ 21)
        .fixture("bounded future skew");
    skew.issued_at = 27;
    sign(&key, &mut skew);
    rejected(
        keyring.verify(&skew, /*now*/ 21),
        ArtifactOwnerCapabilityError::RequestContext,
    );

    let mut lifetime = original.clone();
    lifetime.expires_at = 140;
    sign(&key, &mut lifetime);
    keyring
        .verify(&lifetime, /*now*/ 21)
        .fixture("maximum request lifetime");
    lifetime.expires_at = 141;
    sign(&key, &mut lifetime);
    rejected(
        keyring.verify(&lifetime, /*now*/ 21),
        ArtifactOwnerCapabilityError::RequestContext,
    );

    let mut revoked_grant = grant(&key, "operator");
    revoked_grant.revoked_at = Some(22);
    let revoked = ArtifactOwnerKeyringV1::new(/*generation*/ 7, vec![revoked_grant])
        .fixture("revocation keyring");
    revoked
        .verify(&original, /*now*/ 21)
        .fixture("before revocation");
    rejected(
        revoked.verify(&original, /*now*/ 22),
        ArtifactOwnerCapabilityError::ClientRevoked,
    );

    let mut expired_grant = grant(&key, "operator");
    expired_grant.expires_at = 20;
    let expired = ArtifactOwnerKeyringV1::new(/*generation*/ 7, vec![expired_grant])
        .fixture("expiring keyring");
    expired
        .verify(&original, /*now*/ 20)
        .fixture("inclusive grant expiry");
    rejected(
        expired.verify(&original, /*now*/ 21),
        ArtifactOwnerCapabilityError::ClientRevoked,
    );

    let mut wrong_nonce = original.clone();
    wrong_nonce.nonce = id("another-request");
    sign(&key, &mut wrong_nonce);
    rejected(
        keyring.verify(&wrong_nonce, /*now*/ 21),
        ArtifactOwnerCapabilityError::RequestContext,
    );
    let mut wrong_generation = original;
    wrong_generation.keyring_generation = 8;
    sign(&key, &mut wrong_generation);
    rejected(
        keyring.verify(&wrong_generation, /*now*/ 21),
        ArtifactOwnerCapabilityError::RequestContext,
    );
}

#[test]
fn signed_request_signature_binds_identity_action_time_and_payload() {
    let key = SigningKey::from_bytes(&[43; 32]);
    let mut allowed = grant(&key, "operator");
    allowed
        .allowed_actions
        .insert(ArtifactOwnerActionV1::Metrics);
    let keyring = ArtifactOwnerKeyringV1::new(/*generation*/ 7, vec![allowed]).fixture("keyring");
    let mut original = request(&key);
    original.payload = b"exact payload".to_vec();
    sign(&key, &mut original);
    let mut identity = original.clone();
    identity.request_id = id("another-request");
    identity.nonce = id("another-request");
    let mut action = original.clone();
    action.action = ArtifactOwnerActionV1::Metrics;
    let mut issue = original.clone();
    issue.issued_at = 19;
    let mut expiry = original.clone();
    expiry.expires_at = 31;
    let mut payload = original.clone();
    payload.payload = b"changed payload".to_vec();
    for changed in [identity, action, issue, expiry, payload] {
        rejected(
            keyring.verify(&changed, /*now*/ 21),
            ArtifactOwnerCapabilityError::InvalidSignature,
        );
    }
    let verified = keyring
        .verify(&original, /*now*/ 21)
        .fixture("original remains valid");
    assert_eq!(verified.request(), &original);
    assert_eq!(verified.request_digest(), original.request_digest());
    assert!(!verified.authority().grants_any());
}

fn edited_frame(
    request: &SignedArtifactOwnerRequestV1,
    index: usize,
    replacement: &str,
) -> Vec<u8> {
    let text = String::from_utf8(request.encode()).fixture("UTF-8 envelope");
    let mut lines: Vec<String> = text.split_terminator('\n').map(str::to_owned).collect();
    lines[index] = replacement.to_owned();
    (lines.join("\n") + "\n").into_bytes()
}

#[test]
fn signed_request_envelope_is_canonical_and_bounded() {
    let key = SigningKey::from_bytes(&[44; 32]);
    let mut original = request(&key);
    original.payload = vec![0xab];
    sign(&key, &mut original);
    let encoded = original.encode();
    let text = String::from_utf8(encoded.clone()).fixture("UTF-8 envelope");
    let variants = [
        text.replace('\n', "\r\n").into_bytes(),
        encoded[..encoded.len() - 1].to_vec(),
        (text + "\n").into_bytes(),
        edited_frame(&original, /*index*/ 1, "07"),
        edited_frame(&original, /*index*/ 5, "+20"),
        edited_frame(&original, /*index*/ 8, "AB"),
        edited_frame(&original, /*index*/ 9, "00"),
    ];
    for changed in variants {
        assert_eq!(
            SignedArtifactOwnerRequestV1::decode(&changed),
            Err(ArtifactOwnerCapabilityError::InvalidEncoding)
        );
    }
    assert_eq!(
        SignedArtifactOwnerRequestV1::decode(&encoded).fixture("canonical decode"),
        original
    );

    let mut bounded = original;
    bounded.payload = vec![7; MAX_PAYLOAD_BYTES];
    sign(&key, &mut bounded);
    assert_eq!(
        SignedArtifactOwnerRequestV1::decode(&bounded.encode()).fixture("maximum payload"),
        bounded
    );
    bounded.payload.push(7);
    assert_eq!(
        SignedArtifactOwnerRequestV1::decode(&bounded.encode()),
        Err(ArtifactOwnerCapabilityError::Capacity)
    );
    let keyring = ArtifactOwnerKeyringV1::new(/*generation*/ 7, vec![grant(&key, "operator")])
        .fixture("keyring");
    rejected(
        keyring.verify(&bounded, /*now*/ 21),
        ArtifactOwnerCapabilityError::RequestContext,
    );
    let oversized_frame = vec![b'x'; MAX_PAYLOAD_BYTES * 2 + 4097];
    assert_eq!(
        SignedArtifactOwnerRequestV1::decode(&oversized_frame),
        Err(ArtifactOwnerCapabilityError::Capacity)
    );
}

#[test]
fn keyring_digest_is_ordered_and_invalid_grants_fail_closed() {
    let key = SigningKey::from_bytes(&[45; 32]);
    let first = grant(&key, "operator");
    let second = grant(&key, "reader");
    let ordered =
        ArtifactOwnerKeyringV1::new(/*generation*/ 7, vec![first.clone(), second.clone()])
            .fixture("ordered keyring");
    let reversed =
        ArtifactOwnerKeyringV1::new(/*generation*/ 7, vec![second.clone(), first.clone()])
            .fixture("reversed keyring");
    assert_eq!(ordered.digest(), reversed.digest());
    assert_eq!(ordered.generation(), 7);
    let mut revoked = first.clone();
    revoked.revoked_at = Some(50);
    let changed = ArtifactOwnerKeyringV1::new(/*generation*/ 7, vec![revoked, second.clone()])
        .fixture("revoked policy");
    assert_ne!(ordered.digest(), changed.digest());
    let next = ArtifactOwnerKeyringV1::new(/*generation*/ 8, vec![first.clone(), second])
        .fixture("next generation");
    assert_ne!(ordered.digest(), next.digest());
    assert_eq!(
        ArtifactOwnerKeyringV1::new(/*generation*/ 0, vec![first.clone()]).err(),
        Some(ArtifactOwnerCapabilityError::InvalidKeyring)
    );
    assert_eq!(
        ArtifactOwnerKeyringV1::new(/*generation*/ 7, Vec::new()).err(),
        Some(ArtifactOwnerCapabilityError::InvalidKeyring)
    );
    assert_eq!(
        ArtifactOwnerKeyringV1::new(/*generation*/ 7, vec![first.clone(), first.clone()]).err(),
        Some(ArtifactOwnerCapabilityError::DuplicateClient)
    );
    let mut no_actions = first.clone();
    no_actions.allowed_actions.clear();
    let mut backward = first.clone();
    backward.valid_from = 101;
    let mut invalid_revocation = first;
    invalid_revocation.revoked_at = Some(9);
    for invalid in [no_actions, backward, invalid_revocation] {
        assert_eq!(
            ArtifactOwnerKeyringV1::new(/*generation*/ 7, vec![invalid]).err(),
            Some(ArtifactOwnerCapabilityError::InvalidGrant)
        );
    }
    let mut unknown = request(&key);
    unknown.client_id = id("unconfigured-client");
    sign(&key, &mut unknown);
    rejected(
        ordered.verify(&unknown, /*now*/ 21),
        ArtifactOwnerCapabilityError::UnknownClient,
    );
}
