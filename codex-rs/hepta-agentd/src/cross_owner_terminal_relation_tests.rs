//! Canonical relation checks with the existing activated test verifier.
//! Test keys and invented digest labels do not qualify source data or utility.

use super::support::WitnessMode;
use super::support::digest;
use super::support::id;
use super::support::learning;
use crate::CrossOwnerTerminalReuseBindingV1 as Binding;
use crate::cross_owner_terminal_reuse_payload_v1 as payload;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_types::Digest32;

fn binding() -> Binding {
    Binding {
        reuse_id: id("test-reuse"),
        artifact_digest: digest("artifact"),
        payload_digest: digest("payload"),
        training_dataset_digest: digest("training-dataset"),
        training_source_use_digest: digest("training-source-use"),
        recipient_source_use_digest: digest("recipient-source-use"),
        manifest_digest: digest("manifest"),
        publication_digest: digest("publication"),
        artifact_storage_binding: digest("artifact-storage"),
        artifact_trust_digest: digest("artifact-trust"),
        recipient_trust_digest: digest("recipient-trust"),
        qualification_digest: digest("qualification"),
        selection_digest: digest("selection"),
        final_use_binding: FinalUseBinding {
            subject_id: "test-subject".into(),
            destination_id: "test-destination".into(),
            request_sha256: [1; 32],
            scope_sha256: [2; 32],
            payload_sha256: [3; 32],
        },
    }
}

fn commitment_mutations() -> Vec<fn(&mut Binding)> {
    vec![
        |b| b.reuse_id = id("different-reuse"),
        |b| b.artifact_digest = digest("different"),
        |b| b.payload_digest = digest("different"),
        |b| b.training_dataset_digest = digest("different"),
        |b| b.training_source_use_digest = digest("different"),
        |b| b.recipient_source_use_digest = digest("different"),
        |b| b.manifest_digest = digest("different"),
        |b| b.publication_digest = digest("different"),
        |b| b.artifact_storage_binding = digest("different"),
        |b| b.artifact_trust_digest = digest("different"),
        |b| b.recipient_trust_digest = digest("different"),
        |b| b.qualification_digest = digest("different"),
        |b| b.selection_digest = digest("different"),
        |b| b.final_use_binding.subject_id = "different".into(),
        |b| b.final_use_binding.destination_id = "different".into(),
        |b| b.final_use_binding.request_sha256 = [4; 32],
        |b| b.final_use_binding.scope_sha256 = [4; 32],
        |b| b.final_use_binding.payload_sha256 = [4; 32],
    ]
}

#[test]
fn original_signature_cannot_authorize_a_changed_relation_commitment() {
    let root = tempfile::tempdir().expect("test root");
    let (_owner, signing) = learning(
        &root.path().join("ledger"),
        WitnessMode::Writable,
        /*now*/ 100_000,
    );
    let original = binding();
    let bytes = payload(&original).expect("valid signing material");
    let role = LearningEvidenceRoleV1::Generator;
    let evidence = signing.sign(role, &bytes);
    signing
        .verifier
        .verify(role, &evidence, &bytes, signing.now)
        .expect("original signature");
    for mutate in commitment_mutations() {
        let mut changed = original.clone();
        mutate(&mut changed);
        let changed_bytes = payload(&changed).expect("well-formed changed material");
        assert_ne!(bytes, changed_bytes);
        assert!(
            signing
                .verifier
                .verify(role, &evidence, &changed_bytes, signing.now)
                .is_err()
        );
        let newly_signed = signing.sign(role, &changed_bytes);
        signing
            .verifier
            .verify(role, &newly_signed, &changed_bytes, signing.now)
            .expect("separately signed positive control");
    }
}

#[test]
fn variable_length_identity_fields_cannot_alias_or_escape_the_domain() {
    let root = tempfile::tempdir().expect("test root");
    let (_owner, signing) = learning(
        &root.path().join("ledger"),
        WitnessMode::Writable,
        /*now*/ 100_000,
    );
    let mut left = binding();
    left.final_use_binding.subject_id = "ab".into();
    left.final_use_binding.destination_id = "c".into();
    let mut right = left.clone();
    right.final_use_binding.subject_id = "a".into();
    right.final_use_binding.destination_id = "bc".into();
    let bytes = payload(&left).expect("first pair");
    let other = payload(&right).expect("different pair");
    assert_eq!(bytes.len(), other.len());
    assert_ne!(bytes, other);
    let role = LearningEvidenceRoleV1::Generator;
    let evidence = signing.sign(role, &bytes);
    assert!(
        signing
            .verifier
            .verify(role, &evidence, &other, signing.now)
            .is_err()
    );
    let mut foreign_domain = bytes.clone();
    foreign_domain[0] ^= 1;
    assert!(
        signing
            .verifier
            .verify(role, &evidence, &foreign_domain, signing.now)
            .is_err()
    );
    assert!(
        signing
            .verifier
            .verify(
                LearningEvidenceRoleV1::Evaluator,
                &evidence,
                &bytes,
                signing.now,
            )
            .is_err()
    );
    signing
        .verifier
        .verify(role, &evidence, &bytes, evidence.expires_at)
        .expect("the existing signature contract includes its final timestamp");
    assert!(
        signing
            .verifier
            .verify(role, &evidence, &bytes, evidence.expires_at + 1)
            .is_err()
    );
    signing
        .verifier
        .verify(role, &evidence, &bytes, signing.now)
        .expect("original remains valid");
}

#[test]
fn incomplete_or_ambiguous_material_is_refused_before_signing() {
    let zero_digest_mutations: Vec<fn(&mut Binding)> = vec![
        |b| b.artifact_digest = Digest32::ZERO,
        |b| b.payload_digest = Digest32::ZERO,
        |b| b.training_dataset_digest = Digest32::ZERO,
        |b| b.training_source_use_digest = Digest32::ZERO,
        |b| b.recipient_source_use_digest = Digest32::ZERO,
        |b| b.manifest_digest = Digest32::ZERO,
        |b| b.publication_digest = Digest32::ZERO,
        |b| b.artifact_storage_binding = Digest32::ZERO,
        |b| b.artifact_trust_digest = Digest32::ZERO,
        |b| b.recipient_trust_digest = Digest32::ZERO,
        |b| b.qualification_digest = Digest32::ZERO,
        |b| b.selection_digest = Digest32::ZERO,
        |b| b.final_use_binding.request_sha256 = [0; 32],
        |b| b.final_use_binding.scope_sha256 = [0; 32],
        |b| b.final_use_binding.payload_sha256 = [0; 32],
    ];
    for mutate in zero_digest_mutations {
        let mut incomplete = binding();
        mutate(&mut incomplete);
        assert!(payload(&incomplete).is_err());
    }
    for invalid in ["".to_owned(), "a\0b".to_owned(), "x".repeat(513)] {
        let mut subject = binding();
        subject.final_use_binding.subject_id = invalid.clone();
        assert!(payload(&subject).is_err());
        let mut destination = binding();
        destination.final_use_binding.destination_id = invalid;
        assert!(payload(&destination).is_err());
    }
    payload(&binding()).expect("complete positive control");
}
