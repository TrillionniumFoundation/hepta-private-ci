use ed25519_dalek::Signer as _;
use ed25519_dalek::SigningKey;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::ContextAdmissionBindingV2;
use crate::ContextAdmissionRecordV2;
use crate::ContextAdmissionSnapshotV2;
use crate::ContextAdmissionVerifierV2;
use crate::ContextRoleV2;

use super::SignedAdmissionRecordV2;
use super::SignedAdmissionSnapshotV2;
use super::SignedAdmissionVerifierV2;
use super::admission_record_signing_payload_v2;
use super::admission_snapshot_signing_payload_v2;

fn id(value: &str) -> StableId {
    StableId::new(value.to_owned()).unwrap_or_else(|error| panic!("valid id: {error:?}"))
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

#[test]
fn signed_authority_verifies_only_registered_exact_objects() {
    let key = SigningKey::from_bytes(&[17_u8; 32]);
    let issuer = id("context-admission-authority");
    let key_id = id("context-admission-key-1");
    let snapshot = ContextAdmissionSnapshotV2::new(
        id("snapshot-1"),
        digest("scope"),
        digest("authority-domain"),
        100,
        1,
        Vec::new(),
        true,
        None,
    )
    .unwrap_or_else(|error| panic!("valid snapshot: {error:?}"));
    let record = ContextAdmissionRecordV2::new(
        id("admission-1"),
        ContextAdmissionBindingV2 {
            item_id: id("item-1"),
            role: ContextRoleV2::TrustedInstruction,
            content_digest: digest("content"),
            source_digest: digest("source"),
            generation_vector_digest: digest("generation"),
            scope_digest: digest("scope"),
            authority_domain_digest: digest("authority-domain"),
            contains_secret: false,
        },
        90,
        200,
    )
    .unwrap_or_else(|error| panic!("valid record: {error:?}"));

    let record_signature = key
        .sign(&admission_record_signing_payload_v2(
            &issuer, &key_id, &record,
        ))
        .to_bytes();
    let snapshot_signature = key
        .sign(&admission_snapshot_signing_payload_v2(
            &issuer, &key_id, &snapshot,
        ))
        .to_bytes();
    let verifier = SignedAdmissionVerifierV2::new(
        issuer.clone(),
        key_id.clone(),
        key.verifying_key().to_bytes(),
        vec![
            SignedAdmissionRecordV2::new(
                record.clone(),
                issuer.clone(),
                key_id.clone(),
                record_signature,
            )
            .unwrap_or_else(|error| panic!("signed record: {error:?}")),
        ],
        vec![
            SignedAdmissionSnapshotV2::new(snapshot.clone(), issuer, key_id, snapshot_signature)
                .unwrap_or_else(|error| panic!("signed snapshot: {error:?}")),
        ],
    )
    .unwrap_or_else(|error| panic!("verifier: {error:?}"));

    assert!(verifier.verify_record(&record));
    assert!(verifier.verify_snapshot(&snapshot));

    let unknown_record = ContextAdmissionRecordV2::new(
        id("admission-2"),
        ContextAdmissionBindingV2 {
            item_id: id("item-2"),
            role: ContextRoleV2::TrustedInstruction,
            content_digest: digest("other-content"),
            source_digest: digest("source"),
            generation_vector_digest: digest("generation"),
            scope_digest: digest("scope"),
            authority_domain_digest: digest("authority-domain"),
            contains_secret: false,
        },
        90,
        200,
    )
    .unwrap_or_else(|error| panic!("valid unknown record: {error:?}"));
    assert!(!verifier.verify_record(&unknown_record));
}

#[test]
fn verifier_identity_does_not_depend_on_loaded_record_count() {
    let key = SigningKey::from_bytes(&[19_u8; 32]);
    let issuer = id("context-admission-authority");
    let key_id = id("context-admission-key-1");
    let snapshot = ContextAdmissionSnapshotV2::new(
        id("snapshot-1"),
        digest("scope"),
        digest("authority-domain"),
        100,
        1,
        Vec::new(),
        true,
        None,
    )
    .unwrap_or_else(|error| panic!("valid snapshot: {error:?}"));
    let signature = key
        .sign(&admission_snapshot_signing_payload_v2(
            &issuer, &key_id, &snapshot,
        ))
        .to_bytes();
    let signed =
        SignedAdmissionSnapshotV2::new(snapshot, issuer.clone(), key_id.clone(), signature)
            .unwrap_or_else(|error| panic!("signed snapshot: {error:?}"));
    let loaded_record = ContextAdmissionRecordV2::new(
        id("admission-loaded"),
        ContextAdmissionBindingV2 {
            item_id: id("item-loaded"),
            role: ContextRoleV2::TrustedInstruction,
            content_digest: digest("loaded-content"),
            source_digest: digest("source"),
            generation_vector_digest: digest("generation"),
            scope_digest: digest("scope"),
            authority_domain_digest: digest("authority-domain"),
            contains_secret: false,
        },
        /*issued_unix_ms*/ 90,
        /*expires_unix_ms*/ 200,
    )
    .unwrap_or_else(|error| panic!("loaded record: {error:?}"));
    let loaded_signature = key
        .sign(&admission_record_signing_payload_v2(
            &issuer,
            &key_id,
            &loaded_record,
        ))
        .to_bytes();
    let signed_record = SignedAdmissionRecordV2::new(
        loaded_record.clone(),
        issuer.clone(),
        key_id.clone(),
        loaded_signature,
    )
    .unwrap_or_else(|error| panic!("signed loaded record: {error:?}"));
    let first = SignedAdmissionVerifierV2::new(
        issuer.clone(),
        key_id.clone(),
        key.verifying_key().to_bytes(),
        Vec::new(),
        vec![signed.clone()],
    )
    .unwrap_or_else(|error| panic!("first verifier: {error:?}"));
    let second = SignedAdmissionVerifierV2::new(
        issuer,
        key_id,
        key.verifying_key().to_bytes(),
        vec![signed_record],
        vec![signed],
    )
    .unwrap_or_else(|error| panic!("second verifier: {error:?}"));
    assert!(!first.verify_record(&loaded_record));
    assert!(second.verify_record(&loaded_record));
    assert_eq!(
        ContextAdmissionVerifierV2::verifier_digest(&first),
        ContextAdmissionVerifierV2::verifier_digest(&second)
    );
}
