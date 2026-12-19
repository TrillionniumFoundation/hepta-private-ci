//! A new research namespace with real Memory/owner/selection API transactions.
//! Its grant covers synthetic integration material, not the physical training owners.

use std::fs::File;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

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
use codex_hepta_neuron::HcsnNative24CyclicProfileV1;
use codex_hepta_neuron::HcsnNative24CyclicScopeV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use crate::AgentdSharedReplayHostV1;
use crate::HcsnNative24LoadV1;
use crate::HcsnNative24ModelProfileV1;
use crate::SharedTerminalRuntimeBootstrapV1;
use crate::SharedTerminalRuntimeModelV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;

use super::Fixture;
use super::WitnessMode;
use super::digest;
use super::id;

// Frozen physical axis payload, 248 bytes; this does not sign for those owners.
pub(super) const PAYLOAD: &[u8; 248] = &[
    0x48, 0x43, 0x53, 0x4e, 0x43, 0x59, 0x30, 0x31, 0x93, 0x97, 0x2d, 0x01, 0x6b, 0x46, 0x46, 0x42,
    0x90, 0xca, 0xc4, 0x6a, 0x6b, 0xed, 0x6f, 0x4e, 0xe8, 0xac, 0x94, 0xf9, 0x09, 0x23, 0x7c, 0xe4,
    0x3d, 0x8e, 0x42, 0x3a, 0x1a, 0x71, 0xfc, 0xbb, 0x69, 0xa1, 0x9c, 0x7a, 0x3f, 0x28, 0x87, 0x91,
    0x3f, 0xae, 0x4d, 0xc8, 0x55, 0x01, 0x9e, 0x24, 0x7b, 0x42, 0xd3, 0x13, 0x0b, 0x30, 0x07, 0x01,
    0x9a, 0xd9, 0x57, 0x2c, 0xb4, 0xfe, 0x55, 0xcd, 0x99, 0xe8, 0x1f, 0x29, 0x54, 0x60, 0xa7, 0x90,
    0x28, 0xbd, 0x1e, 0x26, 0xc6, 0x21, 0x22, 0x58, 0xf5, 0x13, 0xb2, 0x39, 0x37, 0xc6, 0x2a, 0x99,
    0x6e, 0xc5, 0xcc, 0x61, 0xf8, 0x78, 0xde, 0x89, 0xb3, 0xe3, 0x27, 0xd8, 0xe4, 0x6e, 0x7b, 0xf2,
    0xbb, 0xb3, 0x17, 0xbe, 0xdb, 0x2e, 0x82, 0xed, 0xe6, 0x6e, 0x73, 0x95, 0xcc, 0xe8, 0xc4, 0x40,
    0x98, 0x9e, 0x4e, 0x89, 0x1c, 0xef, 0xdf, 0x74, 0x60, 0x8b, 0x3a, 0x76, 0x9e, 0xd0, 0xae, 0x88,
    0x09, 0x71, 0x3a, 0x73, 0x69, 0x3f, 0xc3, 0x77, 0x4c, 0x0c, 0xa3, 0x40, 0x3e, 0x3c, 0xa6, 0xe0,
    0xa5, 0xb9, 0x38, 0x18, 0x4f, 0x73, 0x6e, 0xd7, 0x55, 0xe1, 0x30, 0x9c, 0xb0, 0xf5, 0xda, 0x08,
    0xc6, 0x27, 0xc7, 0xb7, 0x8a, 0x67, 0x1e, 0x2f, 0xa9, 0x14, 0xcf, 0x1d, 0x2f, 0xc3, 0xf0, 0xff,
    0xdf, 0x57, 0x5e, 0xb4, 0xc0, 0x49, 0x56, 0x3e, 0x3f, 0xe6, 0x2e, 0x42, 0xea, 0xa1, 0x1b, 0x24,
    0x3e, 0x51, 0x98, 0xb3, 0x57, 0x28, 0xa8, 0x2f, 0x3e, 0x53, 0xc9, 0x4d, 0x15, 0xa7, 0xa4, 0x43,
    0x3f, 0xe6, 0x2e, 0x47, 0x76, 0x43, 0x51, 0x22, 0x3f, 0xd9, 0xf3, 0x22, 0xd2, 0x59, 0x2a, 0x9b,
    0x3f, 0xcc, 0x8f, 0xec, 0xdd, 0xa5, 0xdd, 0xb3,
];

pub(super) struct ResearchAuthority {
    pub owner: artifacts::LearningArtifactOwnerService,
    pub verifier: artifacts::ArtifactSelectionVerifierV1,
    pub trust: artifacts::ArtifactOwnerTrustV1,
    pub head_key: SigningKey,
    pub selector_key: SigningKey,
    pub storage_binding: Digest32,
}

pub(super) fn authority(path: &Path, now: u64) -> ResearchAuthority {
    let writer_key = SigningKey::from_bytes(&[41; 32]);
    let head_key = SigningKey::from_bytes(&[42; 32]);
    let selector_key = SigningKey::from_bytes(&[43; 32]);
    let withdrawals =
        artifacts::DatasetWithdrawalRegistry::new_scoped(artifacts::DatasetWithdrawalScopeV1 {
            authority_domain_id: id("research-native24-source-domain"),
            registry_id: id("research-native24-withdrawals"),
            scope_id: id("research-native24-integration"),
        });
    let scope = withdrawals.scope_digest().expect("research scope");
    let signer = |name: &str, key: &SigningKey| artifacts::TrustedArtifactSignerV1 {
        signer_id: id(name),
        verifying_key: key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 1,
        valid_from: now - 1_000,
        expires_at: now + 120_000,
        revoked_at: None,
    };
    let trust = artifacts::ArtifactOwnerTrustV1 {
        registry_id: id("research-native24-registry"),
        withdrawal_scope_digest: scope,
        minimum_registry_generation: Generation::new(/*value*/ 1).expect("generation"),
        genesis_predecessor_head_digest: Digest32::ZERO,
        minimum_authority_epoch: 1,
        writer_signers: vec![signer("research-native24-writer-authority", &writer_key)],
        head_signers: vec![signer("research-native24-head-authority", &head_key)],
    };
    let mut writer_lease = artifacts::SignedArtifactWriterLeaseV1 {
        lease_id: id("research-native24-import-lease"),
        producer_id: id("research-native24-importer"),
        registry_id: trust.registry_id.clone(),
        withdrawal_scope_digest: scope,
        signer_id: id("research-native24-writer-authority"),
        signing_key_digest: Digest32::of_bytes(&writer_key.verifying_key().to_bytes()),
        authority_epoch: 1,
        lease_generation: 1,
        issued_at: now - 100,
        expires_at: now + 60_000,
        signature: [0; 64],
    };
    writer_lease.signature = writer_key.sign(&writer_lease.signing_bytes()).to_bytes();
    let storage_binding = Digest32::of_bytes(path.to_string_lossy().as_bytes());
    let owner = artifacts::LearningArtifactOwnerService::open(
        artifacts::LearningArtifactOwnerServiceConfigV1 {
            root: path.to_path_buf(),
            trust: trust.clone(),
            writer_lease,
            required_current_head: None,
            withdrawal_registry: withdrawals,
            storage_binding,
            now,
        },
    )
    .expect("new isolated research owner");
    let verifier = artifacts::ArtifactSelectionVerifierV1::new(
        artifacts::ArtifactSelectionTrustV1 {
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest: scope,
            minimum_authority_epoch: 1,
            selectors: vec![artifacts::TrustedArtifactSelectorV1 {
                selector_id: id("research-native24-selector"),
                verifying_key: selector_key.verifying_key().to_bytes(),
                minimum_authority_epoch: 1,
                maximum_authority_epoch: 1,
                valid_from: now - 1_000,
                expires_at: now + 120_000,
                revoked_at: None,
            }],
        },
        &trust,
    )
    .expect("independent research selector");
    ResearchAuthority {
        owner,
        verifier,
        trust,
        head_key,
        selector_key,
        storage_binding,
    }
}

pub(super) struct Publication {
    pub manifest: artifacts::LearningArtifactManifestV2,
    pub source: SharedExperienceUseV1,
    pub scope: HcsnNative24CyclicScopeV1,
    pub selection: artifacts::SignedArtifactSelectionV1,
    pub selector_key: SigningKey,
    pub snapshot: PathBuf,
    pub payload: PathBuf,
}

impl Publication {
    pub fn proposal(&self) -> HcsnNative24LoadV1 {
        HcsnNative24LoadV1 {
            manifest: self.manifest.clone(),
            selection: self.selection.clone(),
            scope: self.scope,
            policy_id: self.source.policy_id().clone(),
            snapshot: File::open(&self.snapshot).expect("research signed registry"),
            payload: File::open(&self.payload).expect("same physical payload"),
        }
    }

    pub fn resign(&self, selection: &mut artifacts::SignedArtifactSelectionV1) {
        selection.signature = self
            .selector_key
            .sign(&selection.signing_bytes())
            .to_bytes();
    }
}

pub(super) async fn load(
    fixture: &Fixture,
    publication: &Publication,
) -> SharedTerminalRuntimeModelV1 {
    let Reply::Loaded(model) = fixture
        .handle
        .call(Request::LoadNative24(Box::new(publication.proposal())))
        .await
        .expect("actual research signed cold load")
    else {
        panic!("expected loaded model")
    };
    model
}

pub(super) async fn prepare() -> (Fixture, Publication) {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let now = crate::authbus_ingress::now_ms().expect("native time");
    let seconds = i64::try_from(now / 1_000).expect("seconds");
    let access = CognitiveAccess::agent_private(fixture.source.owner_agent_id().clone());
    let citation = fixture.source.append_source(&access, &SourceDraft {
        scope: CognitiveScope::AgentPrivate, kind: LedgerSourceKind::PersistedToolResult,
        event_key: "research.native24.integration-only".into(),
        content: b"Synthetic research permission for read-only integration; not a physical training-owner grant".to_vec(),
        observed_at_unix_seconds: seconds,
    }).await.expect("research source");
    let memory = fixture.source.remember_memory(&access, &MemoryDraft {
        stable_key: "research.native24.integration-only".into(),
        revision: MemoryRevisionDraft {
            scope: CognitiveScope::AgentPrivate,
            content: "Synthetic integration material; no production or training authorization asserted".into(),
            verification: MemoryVerification::Verified, lifecycle: MemoryLifecycleState::Active,
            valid_from_unix_seconds: seconds, valid_to_unix_seconds: None, citations: vec![citation],
        },
    }).await.expect("research Memory");
    let consumer = FederationConsumerAccess::new(
        fixture.identity.agent_id.clone(),
        codex_hepta_memory::workspace_binding_digest(&fixture.identity.workspace),
    );
    let source = fixture
        .source
        .grant_shared_experience(
            &access,
            &SharedExperienceGrantV1 {
                memory_id: memory.id.memory_id,
                memory_revision: memory.id.revision,
                consumer: consumer.clone(),
                purpose: SharedExperiencePurposeV1::Replay {
                    parameter_scope: HcsnNative24ModelProfileV1::parameter_scope().into(),
                    artifact_consumer: fixture.identity.agent_id.clone(),
                },
                expires_at_unix_seconds: seconds + 3_600,
            },
            /*expected_revision*/ 0,
        )
        .await
        .expect("actual isolated research grant");

    let root = fixture.root.path().join("research-native24-artifacts");
    let mut authority = authority(&root, now);
    let profile = HcsnNative24ModelProfileV1::fixed_contexts();
    let parse = |value: &str| value.parse::<Digest32>().expect("frozen digest");
    let scope = HcsnNative24CyclicScopeV1 {
        artifact: parse("8654c5ce56069eea8042e8e5a00df705f43e2dc9d38f1a9a16f1a9386d321ec9"),
        profile: HcsnNative24CyclicProfileV1::FixedUpwindHostF64,
        session: parse("69a19c7a3f2887913fae4dc855019e247b42d3130b3007019ad9572cb4fe55cd"),
        physical_source: parse("99e81f295460a79028bd1e26c6212258f513b23937c62a996ec5cc61f878de89"),
        owner_results: [
            parse("b3e327d8e46e7bf2bbb317bedb2e82ede66e7395cce8c440989e4e891cefdf74"),
            parse("608b3a769ed0ae8809713a73693fc3774c0ca3403e3ca6e0a5b938184f736ed7"),
        ],
        boundary: parse("55e1309cb0f5da08c627c7b78a671e2fa914cf1d2fc3f0ffdf575eb4c049563e"),
    };
    assert_eq!(Digest32::of_bytes(PAYLOAD), scope.artifact);
    let manifest = artifacts::LearningArtifactManifestV2 {
        artifact_id: id("research-native24-axis-import"),
        kind: artifacts::ArtifactKind::Model,
        generation: Generation::new(/*value*/ 1).expect("generation"),
        provenance_mode: artifacts::ProvenanceModeV1::DatasetIndependent,
        source_dataset_digests: Vec::new(),
        lineage_digests: vec![
            scope.session,
            scope.physical_source,
            scope.owner_results[0],
            scope.owner_results[1],
            scope.boundary,
            HcsnNative24ModelProfileV1::source_use_digest(&source)
                .expect("research source binding"),
        ],
        predecessor_ids: Vec::new(),
        rollback_predecessor: None,
        bytes_digest: scope.artifact,
        encoded_size_bytes: PAYLOAD.len() as u64,
        training_code_digest: digest("research-native24-immutable-import-not-training"),
        runtime_tuple_digest: profile.runtime,
        device_profile_digest: profile.device,
        objective_class_digest: profile.objective,
        compatibility_digest: profile.compatibility,
        schema_profile_digest: profile.schema,
        normalization_digest: profile.normalization,
        producer_id: id("research-native24-importer"),
        created_at: now,
        expires_at: now + 60_000,
    };
    let withdrawals = authority.owner.withdrawal_registry();
    let registry = authority.owner.registry().clone();
    let predecessor = registry.snapshot().head_digest;
    let admission = artifacts::admit_manifest_at_withdrawal_head_v3(
        withdrawals,
        withdrawals.head_digest(),
        manifest,
        now,
    )
    .expect("research manifest admission");
    let manifest = admission.validated_manifest.manifest.clone();
    let operation_id = id("research-native24-import-operation");
    let preview = artifacts::ArtifactPublicationTransactionV1::begin(
        operation_id.clone(),
        admission.clone(),
        withdrawals,
        &registry,
        predecessor,
        now,
    )
    .expect("actual publication preview");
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
        .expect("signed CURRENT projection");
    let mut signed_current_head = artifacts::SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: authority.trust.withdrawal_scope_digest,
        binding: authority.storage_binding,
        witness: artifacts::RegistryHeadWitnessV1 {
            registry_id: authority.trust.registry_id.clone(),
            generation: Generation::new(/*value*/ 1).expect("generation"),
            head_digest: staged.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: id("research-native24-head-authority"),
            signing_key_digest: Digest32::of_bytes(&authority.head_key.verifying_key().to_bytes()),
            issued_at: now,
            expires_at: now + 60_000,
        },
        signature: [0; 64],
    };
    signed_current_head.signature = authority
        .head_key
        .sign(&signed_current_head.signing_bytes())
        .to_bytes();
    let receipt = authority
        .owner
        .publish(artifacts::LearningArtifactPublishRequestV1 {
            operation_id,
            admission,
            payload: PAYLOAD.to_vec(),
            signed_current_head,
            expected_registry_predecessor_head: predecessor,
            now,
        })
        .expect("durable publication only under research root");
    let current = authority
        .owner
        .current_registry_view(now)
        .expect("actual signed CURRENT");
    let registered = current
        .registry()
        .manifest(&manifest.artifact_id)
        .expect("registered model");
    let mut selection = artifacts::SignedArtifactSelectionV1 {
        selection_id: id("research-native24-read-only-selection"),
        artifact_id: registered.artifact_id.clone(),
        registry_id: authority.trust.registry_id.clone(),
        withdrawal_scope_digest: authority.trust.withdrawal_scope_digest,
        registry_head_digest: current.receipt().head_digest,
        current_witness_digest: current.witness_digest(),
        current_trust_digest: current.trust_digest(),
        artifact_kind: registered.kind,
        artifact_generation: registered.generation,
        predecessor_id: registered.predecessor_id.clone(),
        content_digest: registered.content_digest,
        objective_digest: registered.objective_digest,
        support_digest: registered.support_digest,
        compatibility_digest: registered.compatibility_digest,
        encoded_size_bytes: registered.encoded_size_bytes,
        selector_id: id("research-native24-selector"),
        selector_credential_digest: digest("research-native24-selector-private-namespace"),
        signing_key_digest: Digest32::of_bytes(&authority.selector_key.verifying_key().to_bytes()),
        authority_epoch: 1,
        issued_at: now,
        expires_at: now + 60_000,
        signature: [0; 64],
    };
    selection.signature = authority
        .selector_key
        .sign(&selection.signing_bytes())
        .to_bytes();
    let snapshot = std::fs::read_dir(root.join("registries"))
        .expect("research registries")
        .map(|entry| entry.expect("registry entry").path())
        .find(|path| {
            path.file_name()
                .expect("file name")
                .to_string_lossy()
                .starts_with(&format!("{}-", receipt.registry_head_digest))
        })
        .expect("actual signed registry file");
    let payload = root.join("payloads").join(format!(
        "{}-{}.bin",
        manifest.artifact_id, manifest.bytes_digest
    ));
    let native24_replay = AgentdSharedReplayHostV1::new(
        Arc::clone(&fixture.source),
        consumer,
        HcsnNative24ModelProfileV1::parameter_scope().into(),
        fixture.identity.agent_id.clone(),
    )
    .expect("dedicated exact-scope Replay host");
    let previous = fixture.owner.take().expect("unstarted fixture composition");
    let (bootstrap, handle) = SharedTerminalRuntimeBootstrapV1::new(
        fixture.identity.agent_id.clone(),
        fixture.identity.spawn_generation,
        previous.replay,
        Arc::clone(&fixture.learning),
        authority.owner,
        /*capacity*/ 1,
    )
    .expect("public bootstrap");
    let bootstrap = bootstrap
        .with_native24_family(native24_replay, authority.verifier)
        .expect("public native24 configuration");
    bootstrap
        .require_identity(&fixture.identity)
        .expect("actual daemon consumer identity");
    fixture.owner = Some(bootstrap.into_owner());
    fixture.handle = handle;
    (
        fixture,
        Publication {
            manifest,
            source,
            scope,
            selection,
            selector_key: authority.selector_key,
            snapshot,
            payload,
        },
    )
}
