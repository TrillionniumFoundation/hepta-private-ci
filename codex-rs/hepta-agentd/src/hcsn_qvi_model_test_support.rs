//! Research fixture: real Memory Replay grant and test-signed owner publication.
//! This retains the original host fixture authority boundary; no production credentials.

use std::path::PathBuf;

use codex_hepta_learning_artifacts as artifacts;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SharedExperienceGrantV1;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_memory::SourceDraft;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use crate::HcsnQviProfileV1;
use codex_hepta_neuron::hcsn_qvi;

use super::Fixture;
use super::digest;
use super::id;

pub(super) struct Publication {
    pub manifest: artifacts::LearningArtifactManifestV2,
    pub source: SharedExperienceUseV1,
    pub snapshot: PathBuf,
    pub payload: PathBuf,
}

pub(super) async fn publish(
    fixture: &mut Fixture,
    payload: &[u8],
    edit: impl FnOnce(&mut artifacts::LearningArtifactManifestV2),
) -> Publication {
    let access = CognitiveAccess::agent_private(fixture.source.owner_agent_id().clone());
    let seconds =
        i64::try_from(crate::authbus_ingress::now_ms().expect("clock") / 1_000).expect("seconds");
    let citation = fixture
        .source
        .append_source(
            &access,
            &SourceDraft {
                scope: CognitiveScope::AgentPrivate,
                kind: LedgerSourceKind::PersistedToolResult,
                event_key: "native.qvi.frozen-fixture".into(),
                content: b"Read-only frozen PenDigits model fixture; no new training attestation"
                    .to_vec(),
                observed_at_unix_seconds: seconds,
            },
        )
        .await
        .expect("source");
    let memory = fixture
        .source
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "native.qvi.replay-fixture".into(),
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content: "Frozen public PenDigits fixture for numeric integration testing"
                        .into(),
                    verification: MemoryVerification::Verified,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: seconds,
                    valid_to_unix_seconds: None,
                    citations: vec![citation],
                },
            },
        )
        .await
        .expect("Memory");
    let source = fixture
        .source
        .grant_shared_experience(
            &access,
            &SharedExperienceGrantV1 {
                memory_id: memory.id.memory_id,
                memory_revision: memory.id.revision,
                consumer: FederationConsumerAccess::new(
                    fixture.identity.agent_id.clone(),
                    codex_hepta_memory::workspace_binding_digest(&fixture.identity.workspace),
                ),
                purpose: SharedExperiencePurposeV1::Replay {
                    parameter_scope: "native.terminal".into(),
                    artifact_consumer: fixture.identity.agent_id.clone(),
                },
                expires_at_unix_seconds: seconds + 3_600,
            },
            0,
        )
        .await
        .expect("explicit test Replay grant");
    let now = crate::authbus_ingress::now_ms().expect("clock");
    let profile = HcsnQviProfileV1::native_scalar();
    let mut manifest = artifacts::LearningArtifactManifestV2 {
        artifact_id: id("native-qvi-frozen-model"),
        kind: artifacts::ArtifactKind::Model,
        generation: Generation::new(1).expect("generation"),
        provenance_mode: artifacts::ProvenanceModeV1::DatasetDerived,
        source_dataset_digests: vec![
            "f2fa113df27bcb7b79f8131e0477b7560b5d44c6788aeccd9bbe92bcb9e47160"
                .parse()
                .expect("archive SHA"),
        ],
        lineage_digests: vec![HcsnQviProfileV1::source_use_digest(&source).expect("source pin")],
        predecessor_ids: Vec::new(),
        rollback_predecessor: None,
        bytes_digest: Digest32::of_bytes(payload),
        encoded_size_bytes: payload.len() as u64,
        training_code_digest: digest("synthetic-publication-fixture-not-new-training-evidence"),
        runtime_tuple_digest: profile.runtime,
        device_profile_digest: profile.device,
        objective_class_digest: profile.objective,
        compatibility_digest: profile.compatibility,
        schema_profile_digest: profile.schema,
        normalization_digest: Digest32::of_bytes(hcsn_qvi::NORMALIZATION_PROFILE.as_bytes()),
        producer_id: id("native-cell-producer"),
        created_at: now,
        expires_at: now + 30_000,
    };
    edit(&mut manifest);
    let owner = &mut fixture.owner.as_mut().expect("unstarted owner").artifacts;
    let withdrawals = owner.withdrawal_registry();
    let registry = artifacts::ArtifactRegistry::new();
    let predecessor = registry.snapshot().head_digest;
    assert_eq!(owner.registry().snapshot().head_digest, predecessor);
    let admission = artifacts::admit_manifest_at_withdrawal_head_v3(
        withdrawals,
        withdrawals.head_digest(),
        manifest,
        now,
    )
    .expect("manifest admission");
    let manifest = admission.validated_manifest.manifest.clone();
    let operation_id = id("native-qvi-publish-fixture");
    let preview = artifacts::ArtifactPublicationTransactionV1::begin(
        operation_id.clone(),
        admission.clone(),
        withdrawals,
        &registry,
        predecessor,
        now,
    )
    .expect("publication preview");
    let mut staged = registry;
    staged
        .append(artifacts::ArtifactEvent::Register {
            event_id: id(&format!(
                "artifact-publication:{}",
                preview.intent().intent_digest
            )),
            manifest: artifacts::ArtifactManifest {
                artifact_id: manifest.artifact_id.clone(),
                kind: manifest.kind,
                generation: manifest.generation,
                predecessor_id: None,
                content_digest: manifest.bytes_digest,
                objective_digest: manifest.objective_class_digest,
                support_digest: admission.validated_manifest.manifest_digest,
                producer_id: manifest.producer_id.clone(),
                compatibility_digest: manifest.compatibility_digest,
                encoded_size_bytes: manifest.encoded_size_bytes,
            },
        })
        .expect("independent signed registry projection");
    let key = SigningKey::from_bytes(&[9; 32]);
    let mut signed_current_head = artifacts::SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: withdrawals.scope_digest().expect("scope"),
        binding: digest("native-artifact-binding"),
        witness: artifacts::RegistryHeadWitnessV1 {
            registry_id: id("native-artifacts"),
            generation: Generation::new(1).expect("generation"),
            head_digest: staged.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: id("native-artifact-authority"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: now,
            expires_at: now + 30_000,
        },
        signature: [0; 64],
    };
    signed_current_head.signature = key.sign(&signed_current_head.signing_bytes()).to_bytes();
    let receipt = owner
        .publish(artifacts::LearningArtifactPublishRequestV1 {
            operation_id,
            admission,
            payload: payload.to_vec(),
            signed_current_head,
            expected_registry_predecessor_head: predecessor,
            now,
        })
        .expect("real durable signed publication");
    let root = fixture.root.path().join("artifacts");
    let snapshot = std::fs::read_dir(root.join("registries"))
        .expect("registry directory")
        .map(|entry| entry.expect("registry entry").path())
        .find(|path| {
            path.file_name()
                .expect("file")
                .to_string_lossy()
                .starts_with(&format!("{}-", receipt.registry_head_digest))
        })
        .expect("published registry file");
    let payload = root.join("payloads").join(format!(
        "{}-{}.bin",
        manifest.artifact_id, manifest.bytes_digest
    ));
    Publication {
        manifest,
        source,
        snapshot,
        payload,
    }
}
