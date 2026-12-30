#![cfg(test)]

//! Original explicit test signers around the real durable artifact service.
//! These constructors neither install a product issuer nor establish model quality.

use std::path::PathBuf;
use std::sync::Mutex;

use codex_hepta_learning_artifacts::ArtifactEvent;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::ArtifactOwnerTrustV1;
use codex_hepta_learning_artifacts::ArtifactPublicationTransactionV1;
use codex_hepta_learning_artifacts::ArtifactSelectionTrustV1;
use codex_hepta_learning_artifacts::DatasetWithdrawalRegistry;
use codex_hepta_learning_artifacts::DatasetWithdrawalScopeV1;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactOwnerServiceConfigV1;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::RegistryHeadWitnessV1;
use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
use codex_hepta_learning_artifacts::SignedArtifactWriterLeaseV1;
use codex_hepta_learning_artifacts::SignedCurrentArtifactHeadV1;
use codex_hepta_learning_artifacts::TrustedArtifactSelectorV1;
use codex_hepta_learning_artifacts::TrustedArtifactSignerV1;
use codex_hepta_learning_artifacts::VerifiedCurrentRegistryViewV1;
use codex_hepta_learning_artifacts::admit_manifest_at_withdrawal_head_v3;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

pub(crate) fn id(value: &str) -> StableId {
    StableId::new(value).expect("test stable id")
}

pub(crate) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub(crate) fn owner_key() -> SigningKey {
    SigningKey::from_bytes(&[31; 32])
}

pub(crate) fn selector_key() -> SigningKey {
    SigningKey::from_bytes(&[47; 32])
}

pub(crate) fn selection_trust(
    config: &LearningArtifactOwnerServiceConfigV1,
) -> ArtifactSelectionTrustV1 {
    ArtifactSelectionTrustV1 {
        registry_id: config.trust.registry_id.clone(),
        withdrawal_scope_digest: config.trust.withdrawal_scope_digest,
        minimum_authority_epoch: 1,
        selectors: vec![TrustedArtifactSelectorV1 {
            selector_id: id("memory-reader-selector"),
            verifying_key: selector_key().verifying_key().to_bytes(),
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 1,
            valid_from: config.now.saturating_sub(/*rhs*/ 5),
            expires_at: config.now + 3_600,
            revoked_at: None,
        }],
    }
}

pub(crate) fn prepare_bound_request(
    service: &Mutex<LearningArtifactOwnerService>,
    config: &LearningArtifactOwnerServiceConfigV1,
    manifest: LearningArtifactManifestV2,
    payload: Vec<u8>,
    generation: u64,
) -> LearningArtifactPublishRequestV1 {
    let now = super::now().expect("publication clock");
    let service = service.lock().expect("service");
    let withdrawals = service.withdrawal_registry();
    let admission =
        admit_manifest_at_withdrawal_head_v3(withdrawals, withdrawals.head_digest(), manifest, now)
            .expect("real admission");
    let predecessor = service.registry().snapshot().head_digest;
    let operation_id = id(&format!("memory-publication:{generation}"));
    let preview = ArtifactPublicationTransactionV1::begin(
        operation_id.clone(),
        admission.clone(),
        withdrawals,
        service.registry(),
        predecessor,
        now,
    )
    .expect("publication preview");
    // Construct only the proposed head on a cloned registry. The real owner
    // still validates the writer, admission, payload and signature at publish.
    let manifest = &admission.validated_manifest.manifest;
    let mut staged = service.registry().clone();
    staged
        .append(ArtifactEvent::Register {
            event_id: id(&format!(
                "artifact-publication:{}",
                preview.intent().intent_digest
            )),
            manifest: ArtifactManifest {
                artifact_id: manifest.artifact_id.clone(),
                kind: manifest.kind,
                generation: manifest.generation,
                predecessor_id: if manifest.predecessor_ids.len() == 1 {
                    manifest.predecessor_ids.first().cloned()
                } else {
                    None
                },
                content_digest: manifest.bytes_digest,
                objective_digest: manifest.objective_class_digest,
                support_digest: admission.validated_manifest.manifest_digest,
                producer_id: manifest.producer_id.clone(),
                compatibility_digest: manifest.compatibility_digest,
                encoded_size_bytes: manifest.encoded_size_bytes,
            },
        })
        .expect("proposed registry head");
    let head = staged.snapshot().head_digest;
    let mut signed = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: config.trust.withdrawal_scope_digest,
        binding: config.storage_binding,
        witness: RegistryHeadWitnessV1 {
            registry_id: config.trust.registry_id.clone(),
            generation: Generation::new(service.registry().records().len() as u64 + 1)
                .expect("registry generation"),
            head_digest: head,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: id("memory-artifact-owner"),
            signing_key_digest: Digest32::of_bytes(&owner_key().verifying_key().to_bytes()),
            issued_at: now,
            expires_at: config.now + 3_600,
        },
        signature: [0; 64],
    };
    signed.signature = owner_key().sign(&signed.signing_bytes()).to_bytes();
    LearningArtifactPublishRequestV1 {
        operation_id,
        admission,
        payload,
        signed_current_head: signed,
        expected_registry_predecessor_head: predecessor,
        now,
    }
}

pub(crate) fn fixture_config_for_scope(
    scope: &codex_hepta_cognitive_types::hnmf::ContractIdV1,
    root: PathBuf,
    now: u64,
) -> LearningArtifactOwnerServiceConfigV1 {
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
        authority_domain_id: id("memory-dataset-owner"),
        registry_id: id("memory-withdrawals"),
        scope_id: scope.as_stable_id().clone(),
    });
    let scope_digest = withdrawals.scope_digest().expect("withdrawal scope");
    let key = owner_key();
    let signer = TrustedArtifactSignerV1 {
        signer_id: id("memory-artifact-owner"),
        verifying_key: key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 1,
        valid_from: now.saturating_sub(/*rhs*/ 5),
        expires_at: now + 3_600,
        revoked_at: None,
    };
    let trust = ArtifactOwnerTrustV1 {
        registry_id: id("memory-parameter-registry"),
        withdrawal_scope_digest: scope_digest,
        minimum_registry_generation: Generation::new(/*value*/ 1).expect("generation"),
        genesis_predecessor_head_digest: Digest32::ZERO,
        minimum_authority_epoch: 1,
        writer_signers: vec![signer.clone()],
        head_signers: vec![signer],
    };
    let mut lease = SignedArtifactWriterLeaseV1 {
        lease_id: id("memory-writer-lease"),
        producer_id: id("memory-trainer"),
        registry_id: trust.registry_id.clone(),
        withdrawal_scope_digest: scope_digest,
        signer_id: id("memory-artifact-owner"),
        signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
        authority_epoch: 1,
        lease_generation: 1,
        issued_at: now.saturating_sub(/*rhs*/ 5),
        expires_at: now + 3_600,
        signature: [0; 64],
    };
    lease.signature = key.sign(&lease.signing_bytes()).to_bytes();
    LearningArtifactOwnerServiceConfigV1 {
        root,
        trust,
        writer_lease: lease,
        required_current_head: None,
        withdrawal_registry: withdrawals,
        storage_binding: digest("memory-artifact-storage"),
        now,
    }
}

pub(crate) fn fixture_manifest_template(
    config: &LearningArtifactOwnerServiceConfigV1,
    generation: u64,
    training_code_digest: Digest32,
) -> LearningArtifactManifestV2 {
    LearningArtifactManifestV2 {
        artifact_id: id(&format!("memory-bundle:{generation}")),
        kind: ArtifactKind::Parameters,
        generation: Generation::new(generation).expect("generation"),
        provenance_mode: ProvenanceModeV1::DatasetDerived,
        source_dataset_digests: vec![],
        lineage_digests: vec![],
        predecessor_ids: if generation == 1 {
            vec![]
        } else {
            vec![id(&format!("memory-bundle:{}", generation - 1))]
        },
        rollback_predecessor: None,
        bytes_digest: Digest32::ZERO,
        encoded_size_bytes: 0,
        training_code_digest,
        runtime_tuple_digest: Digest32::ZERO,
        device_profile_digest: digest("test-cpu-f64"),
        objective_class_digest: Digest32::ZERO,
        compatibility_digest: Digest32::ZERO,
        schema_profile_digest: Digest32::ZERO,
        normalization_digest: Digest32::ZERO,
        producer_id: id("memory-trainer"),
        created_at: config.now,
        expires_at: config.now + 3_600,
    }
}

pub(crate) fn fixture_selection(
    service: &Mutex<LearningArtifactOwnerService>,
    config: &LearningArtifactOwnerServiceConfigV1,
    request: &LearningArtifactPublishRequestV1,
    current: &VerifiedCurrentRegistryViewV1,
) -> SignedArtifactSelectionV1 {
    let service = service.lock().expect("service");
    let manifest = service
        .registry()
        .manifest(&request.admission.validated_manifest.manifest.artifact_id)
        .expect("published manifest");
    let mut signed = SignedArtifactSelectionV1 {
        selection_id: id(&format!("memory-selection:{}", manifest.generation.get())),
        artifact_id: manifest.artifact_id.clone(),
        registry_id: config.trust.registry_id.clone(),
        withdrawal_scope_digest: config.trust.withdrawal_scope_digest,
        registry_head_digest: current.receipt().head_digest,
        current_witness_digest: current.witness_digest(),
        current_trust_digest: current.trust_digest(),
        artifact_kind: manifest.kind,
        artifact_generation: manifest.generation,
        predecessor_id: manifest.predecessor_id.clone(),
        content_digest: manifest.content_digest,
        objective_digest: manifest.objective_digest,
        support_digest: manifest.support_digest,
        compatibility_digest: manifest.compatibility_digest,
        encoded_size_bytes: manifest.encoded_size_bytes,
        selector_id: id("memory-reader-selector"),
        selector_credential_digest: digest("memory-selector-credential"),
        signing_key_digest: Digest32::of_bytes(&selector_key().verifying_key().to_bytes()),
        authority_epoch: 1,
        issued_at: config.now,
        expires_at: config.now + 3_600,
        signature: [0; 64],
    };
    signed.signature = selector_key().sign(&signed.signing_bytes()).to_bytes();
    signed
}
