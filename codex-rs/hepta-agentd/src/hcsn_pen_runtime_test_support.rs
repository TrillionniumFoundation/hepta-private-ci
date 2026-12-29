//! Synthetic signed publication of a frozen model, never a training receipt.

use std::fs::File;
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
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use crate::HcsnPenPhaseProfileV1;
use crate::SharedTerminalRuntimeModelV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;

use super::Fixture;
use super::digest;

pub(super) const MODEL: &[u8] = include_bytes!("../../hepta-neuron/fixtures/hcsn-pen-phase-v1.bin");
pub(super) const ROWS: &[u8] =
    include_bytes!("../../hepta-neuron/fixtures/hcsn-pen-phase-v1-rows.bin");

pub(super) type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

pub(super) struct Publication {
    pub manifest: artifacts::LearningArtifactManifestV2,
    pub source: SharedExperienceUseV1,
    pub snapshot: PathBuf,
    pub payload: PathBuf,
}

impl Publication {
    pub fn request(&self) -> std::io::Result<Request> {
        Ok(Request::LoadPenPhase {
            manifest: Box::new(self.manifest.clone()),
            policy_id: self.source.policy_id().clone(),
            snapshot: File::open(&self.snapshot)?,
            payload: File::open(&self.payload)?,
        })
    }
}

pub(super) async fn load(
    fixture: &impl AsRef<crate::SharedTerminalRuntimeHandleV1>,
    publication: &Publication,
) -> TestResult<SharedTerminalRuntimeModelV1> {
    let Reply::Loaded(model) = fixture.as_ref().call(publication.request()?).await? else {
        return Err("expected model handle".into());
    };
    Ok(model)
}

pub(super) async fn publish(
    fixture: &mut Fixture,
    payload: &[u8],
    edit: impl FnOnce(&mut artifacts::LearningArtifactManifestV2),
) -> TestResult<Publication> {
    let access = CognitiveAccess::agent_private(fixture.source.owner_agent_id().clone());
    let seconds = i64::try_from(crate::authbus_ingress::now_ms()? / 1_000)?;
    let citation = fixture
        .source
        .append_source(
            &access,
            &SourceDraft {
                scope: CognitiveScope::AgentPrivate,
                kind: LedgerSourceKind::PersistedToolResult,
                event_key: "native.pen.frozen-fixture".into(),
                content: b"Read-only frozen PenDigits model fixture; no new training attestation"
                    .to_vec(),
                observed_at_unix_seconds: seconds,
            },
        )
        .await?;
    let memory = fixture
        .source
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "native.pen.replay-fixture".into(),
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
        .await?;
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
            /*expected_revision*/ 0,
        )
        .await?;
    let now = crate::authbus_ingress::now_ms()?;
    let profile = HcsnPenPhaseProfileV1::native_scalar();
    let mut manifest = artifacts::LearningArtifactManifestV2 {
        artifact_id: StableId::new("native-pen-frozen-model")?,
        kind: artifacts::ArtifactKind::Model,
        generation: Generation::new(/*value*/ 1)?,
        provenance_mode: artifacts::ProvenanceModeV1::DatasetDerived,
        source_dataset_digests: vec![
            "1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64".parse()?,
        ],
        lineage_digests: vec![HcsnPenPhaseProfileV1::source_use_digest(&source)?],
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
        normalization_digest: Digest32::of_bytes(&payload[8..24]),
        producer_id: StableId::new("native-cell-producer")?,
        created_at: now,
        expires_at: now + 30_000,
    };
    edit(&mut manifest);
    let owner = &mut fixture.owner.as_mut().ok_or("unstarted owner")?.artifacts;
    let withdrawals = owner.withdrawal_registry();
    let registry = artifacts::ArtifactRegistry::new();
    let predecessor = registry.snapshot().head_digest;
    assert_eq!(owner.registry().snapshot().head_digest, predecessor);
    let admission = artifacts::admit_manifest_at_withdrawal_head_v3(
        withdrawals,
        withdrawals.head_digest(),
        manifest,
        now,
    )?;
    let manifest = admission.validated_manifest.manifest.clone();
    let operation_id = StableId::new("native-pen-publish-fixture")?;
    let preview = artifacts::ArtifactPublicationTransactionV1::begin(
        operation_id.clone(),
        admission.clone(),
        withdrawals,
        &registry,
        predecessor,
        now,
    )?;
    let mut staged = registry;
    staged.append(artifacts::ArtifactEvent::Register {
        event_id: StableId::new(&format!(
            "artifact-publication:{}",
            preview.intent().intent_digest
        ))?,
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
    })?;
    let key = SigningKey::from_bytes(&[9; 32]);
    let mut signed_current_head = artifacts::SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: withdrawals.scope_digest().ok_or("scope")?,
        binding: digest("native-artifact-binding"),
        witness: artifacts::RegistryHeadWitnessV1 {
            registry_id: StableId::new("native-artifacts")?,
            generation: Generation::new(/*value*/ 1)?,
            head_digest: staged.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: StableId::new("native-artifact-authority")?,
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: now,
            expires_at: now + 30_000,
        },
        signature: [0; 64],
    };
    signed_current_head.signature = key.sign(&signed_current_head.signing_bytes()).to_bytes();
    let receipt = owner.publish(artifacts::LearningArtifactPublishRequestV1 {
        operation_id,
        admission,
        payload: payload.to_vec(),
        signed_current_head: signed_current_head.clone(),
        expected_registry_predecessor_head: predecessor,
        now,
    })?;
    fixture.artifact_config.required_current_head = Some(signed_current_head);
    let root = fixture.root.path().join("artifacts");
    let mut snapshot = None;
    for entry in std::fs::read_dir(root.join("registries"))? {
        let path = entry?.path();
        if path
            .file_name()
            .ok_or("file")?
            .to_string_lossy()
            .starts_with(&format!("{}-", receipt.registry_head_digest))
        {
            snapshot = Some(path);
            break;
        }
    }
    let snapshot = snapshot.ok_or("published registry file")?;
    let payload = root.join("payloads").join(format!(
        "{}-{}.bin",
        manifest.artifact_id, manifest.bytes_digest
    ));
    Ok(Publication {
        manifest,
        source,
        snapshot,
        payload,
    })
}
