//! Original native owner publication, with test-only credential material.
//!
//! The tabular runtime publication factory has a candidate-specific payload.
//! This adapter uses the same withdrawal admission, transaction preview, signed
//! CURRENT and real owner publish API for the four parameter source artifacts.
//! Every returned body is the original admitted V2 body, never a V1 reconstruction.

use codex_hepta_learning_artifacts as artifacts;
use codex_hepta_plasticity::ParameterMutationPolicyV1;
use codex_hepta_plasticity::ParameterMutationSurfaceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::native;
use crate::PlasticityDynamicSignalBindingV1;
use crate::shared_terminal_runtime::SharedTerminalRuntimeOwnerV1;

pub(super) struct PublishedContextArtifact {
    pub request: artifacts::LearningArtifactPublishRequestV1,
    pub projection: artifacts::ArtifactManifest,
}

pub(super) fn publish(
    fixture: &mut native::Fixture,
    artifact_id: &str,
    kind: artifacts::ArtifactKind,
    payload: Vec<u8>,
    registry_generation: u64,
) -> PublishedContextArtifact {
    let now = native::owners::now_ms().expect("native publication clock");
    let expires_at = fixture.signing.now + 60_000;
    let manifest = artifacts::LearningArtifactManifestV2 {
        artifact_id: native::id(artifact_id),
        kind,
        generation: Generation::new(/*value*/ 1).expect("artifact generation"),
        provenance_mode: artifacts::ProvenanceModeV1::DatasetIndependent,
        source_dataset_digests: Vec::new(),
        lineage_digests: vec![native::digest("parameter-context-qualification-source")],
        predecessor_ids: Vec::new(),
        rollback_predecessor: None,
        bytes_digest: Digest32::of_bytes(&payload),
        encoded_size_bytes: u64::try_from(payload.len()).expect("fixture payload size"),
        training_code_digest: native::digest("parameter-context-qualification-code"),
        runtime_tuple_digest: native::digest("parameter-context-qualification-runtime"),
        device_profile_digest: native::digest("parameter-context-qualification-host"),
        objective_class_digest: native::digest("native-objective"),
        compatibility_digest: native::digest("parameter-context-qualification-compatibility"),
        schema_profile_digest: native::digest("parameter-context-qualification-schema"),
        normalization_digest: native::digest("parameter-context-qualification-units"),
        producer_id: native::id("native-cell-producer"),
        created_at: now,
        expires_at,
    };
    publish_manifest(fixture, manifest, payload, registry_generation)
}

// The original writer lease and independent CURRENT signature still authorize
// publication. A numerical materialization receipt is not an input authority.
pub(super) fn publish_manifest(
    fixture: &mut native::Fixture,
    manifest: artifacts::LearningArtifactManifestV2,
    payload: Vec<u8>,
    registry_generation: u64,
) -> PublishedContextArtifact {
    let now = native::owners::now_ms().expect("native publication clock");
    let expires_at = manifest.expires_at;
    SharedTerminalRuntimeOwnerV1::require_admission(&fixture.state, &fixture.cancellation)
        .expect("original native lifecycle admission");
    let owner = &mut fixture.owner.as_mut().expect("original owner").artifacts;
    let withdrawals = owner.withdrawal_registry();
    let registry = owner.registry().clone();
    let predecessor = registry.snapshot().head_digest;
    let admission = artifacts::admit_manifest_at_withdrawal_head_v3(
        withdrawals,
        withdrawals.head_digest(),
        manifest,
        now,
    )
    .expect("original withdrawal-bound admission");
    let operation_id = native::id(&format!("parameter-context-publish-{registry_generation}"));
    let preview = artifacts::ArtifactPublicationTransactionV1::begin(
        operation_id.clone(),
        admission.clone(),
        withdrawals,
        &registry,
        predecessor,
        now,
    )
    .expect("original publication preview");
    let manifest = &admission.validated_manifest.manifest;
    let projection = artifacts::ArtifactManifest {
        artifact_id: manifest.artifact_id.clone(),
        kind: manifest.kind,
        generation: manifest.generation,
        predecessor_id: manifest.predecessor_ids.first().cloned(),
        content_digest: manifest.bytes_digest,
        objective_digest: manifest.objective_class_digest,
        support_digest: admission.validated_manifest.manifest_digest,
        producer_id: manifest.producer_id.clone(),
        compatibility_digest: manifest.compatibility_digest,
        encoded_size_bytes: manifest.encoded_size_bytes,
    };
    let mut staged = registry;
    staged
        .append(artifacts::ArtifactEvent::Register {
            event_id: native::id(&format!(
                "artifact-publication:{}",
                preview.intent().intent_digest
            )),
            manifest: projection.clone(),
        })
        .expect("independent authority previews the original registry event");
    let key = SigningKey::from_bytes(&[9; 32]);
    let mut signed_current_head = artifacts::SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: withdrawals.scope_digest().expect("native withdrawal scope"),
        binding: native::digest("native-artifact-binding"),
        witness: artifacts::RegistryHeadWitnessV1 {
            registry_id: native::id("native-artifacts"),
            generation: Generation::new(registry_generation).expect("registry generation"),
            head_digest: staged.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: native::id("native-artifact-authority"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: now,
            expires_at,
        },
        signature: [0; 64],
    };
    signed_current_head.signature = key.sign(&signed_current_head.signing_bytes()).to_bytes();
    let request = artifacts::LearningArtifactPublishRequestV1 {
        operation_id,
        admission,
        payload,
        signed_current_head,
        expected_registry_predecessor_head: predecessor,
        now,
    };
    let receipt = owner
        .publish(request.clone())
        .expect("original durable owner publication with writer lease and witness");
    assert_eq!(receipt.registry_head_digest, staged.snapshot().head_digest);
    assert_eq!(
        owner.registry().manifest(&projection.artifact_id),
        Some(&projection)
    );
    PublishedContextArtifact {
        request,
        projection,
    }
}

/// Encode the original public mutation-policy fields using its existing digest
/// preimage. This does not modify the generated policy or manufacture its digest.
pub(super) fn mutation_payload(policy: &ParameterMutationPolicyV1) -> Vec<u8> {
    let mut bytes = b"hepta.plasticity.parameter-mutation-policy.v1\0".to_vec();
    push_id(&mut bytes, &policy.policy_id);
    bytes.extend_from_slice(policy.mutation_grammar_digest.as_array());
    bytes.extend_from_slice(policy.selected_artifact_digest.as_array());
    push_id(&mut bytes, &policy.window.window_id);
    bytes.extend_from_slice(policy.window.window_digest.as_array());
    push_len(&mut bytes, policy.rules.len());
    for rule in &policy.rules {
        assert_eq!(rule.surface, ParameterMutationSurfaceV1::LearnableParameter);
        push_id(&mut bytes, &rule.parameter_id);
        push_id(&mut bytes, &rule.layer_id);
        bytes.push(/*value*/ 0);
        bytes.extend_from_slice(&rule.minimum_delta.raw().to_be_bytes());
        bytes.extend_from_slice(&rule.maximum_delta.raw().to_be_bytes());
    }
    assert_eq!(Digest32::of_bytes(&bytes), policy.policy_digest);
    bytes
}

/// The original fixture has exactly one ordered binding; its real owner still
/// recomputes and verifies the broadcast digest with the actual eligibility owner.
pub(super) fn broadcast_payload(
    binding: &PlasticityDynamicSignalBindingV1,
    expected_digest: Digest32,
) -> Vec<u8> {
    let mut bytes = b"hepta.neuron.modulator-broadcast.v1\0".to_vec();
    push_id(&mut bytes, &binding.layer_id);
    push_id(&mut bytes, &binding.parameter_id);
    bytes.extend_from_slice(&binding.eligibility_index.to_be_bytes());
    push_len(&mut bytes, binding.modulator_weights.len());
    for weight in &binding.modulator_weights {
        bytes.extend_from_slice(&weight.raw().to_be_bytes());
    }
    assert_eq!(Digest32::of_bytes(&bytes), expected_digest);
    bytes
}

fn push_id(bytes: &mut Vec<u8>, id: &StableId) {
    push_len(bytes, id.as_str().len());
    bytes.extend_from_slice(id.as_str().as_bytes());
}

fn push_len(bytes: &mut Vec<u8>, value: usize) {
    bytes.extend_from_slice(
        &u32::try_from(value)
            .expect("bounded fixture length")
            .to_be_bytes(),
    );
}
