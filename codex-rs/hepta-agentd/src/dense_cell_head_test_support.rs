//! Actual durable Memory/artifact owners with explicitly synthetic test keys.
//! Candidate parameters are authored fixtures, not an attested production fit.

use std::fs::File;
use std::path::PathBuf;
use std::sync::Arc;

use super::public_api::AgentdSharedReplayHostV1;
use super::public_api::DenseCellHeadLoadSpecV1;
use super::public_api::DenseCellHeadProfileV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_artifacts::*;
use codex_hepta_memory::*;
use codex_hepta_neuron::*;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

pub type TestResult<T> = Result<T, Box<dyn std::error::Error>>;
pub const Q: i64 = 1 << 24;

pub fn id(value: &str) -> StableId {
    match StableId::new(value) {
        Ok(value) => value,
        Err(error) => panic!("invalid fixture identity: {error}"),
    }
}
pub fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
pub fn now() -> u64 {
    match std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH) {
        Ok(elapsed) => elapsed.as_millis() as u64,
        Err(error) => panic!("invalid fixture clock: {error}"),
    }
}

// Retain the TempDir owner while using its canonical, private fixture root.
// On Windows, create a new protected child rather than repair an existing ACL.
fn owned_fixture_root(directory: &tempfile::TempDir) -> std::io::Result<PathBuf> {
    #[cfg(windows)]
    {
        let root = directory.path().join("private-owner");
        let _pin = codex_utils_path::create_private_state_directory(&root)?;
        root.canonicalize()
    }
    #[cfg(not(windows))]
    {
        directory.path().canonicalize()
    }
}

pub struct Source {
    pub store: Arc<CognitiveStore>,
    pub access: CognitiveAccess,
    pub grant: SharedExperienceGrantV1,
    pub current: SharedExperienceUseV1,
    _directory: tempfile::TempDir,
}

impl Source {
    pub async fn new() -> TestResult<Self> {
        let directory = tempfile::tempdir()?;
        let fleet = HeptaFleetRoot::parse(owned_fixture_root(&directory)?)?.layout();
        let owner = AgentId::parse("00000000-0000-4000-8000-000000000031")?;
        let consumer = AgentId::parse("00000000-0000-4000-8000-000000000032")?;
        let store = Arc::new(CognitiveStore::open(&fleet.agent(&owner)).await?);
        let access = CognitiveAccess::agent_private(owner);
        let seconds = (now() / 1_000) as i64;
        let citation = store
            .append_source(
                &access,
                &SourceDraft {
                    scope: CognitiveScope::AgentPrivate,
                    kind: LedgerSourceKind::PersistedToolResult,
                    event_key: "dense.fixture.observation".into(),
                    content: b"authored qualification observations".to_vec(),
                    observed_at_unix_seconds: seconds,
                },
            )
            .await?;
        let memory = store
            .remember_memory(
                &access,
                &MemoryDraft {
                    stable_key: "dense.fixture.memory".into(),
                    revision: MemoryRevisionDraft {
                        scope: CognitiveScope::AgentPrivate,
                        content: "authored qualification observations".into(),
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: seconds,
                        valid_to_unix_seconds: None,
                        citations: vec![citation],
                    },
                },
            )
            .await?;
        let grant = SharedExperienceGrantV1 {
            memory_id: memory.id.memory_id,
            memory_revision: memory.id.revision,
            consumer: FederationConsumerAccess::new(
                consumer.clone(),
                Sha256Digest::for_bytes(b"dense.workspace"),
            ),
            purpose: SharedExperiencePurposeV1::Replay {
                parameter_scope: "dense.cell.action-head".into(),
                artifact_consumer: consumer,
            },
            expires_at_unix_seconds: seconds + 3_600,
        };
        let current = store
            .grant_shared_experience(&access, &grant, /*expected_revision*/ 0)
            .await?;
        Ok(Self {
            _directory: directory,
            store,
            access,
            grant,
            current,
        })
    }

    pub fn host(&self) -> TestResult<AgentdSharedReplayHostV1> {
        Ok(AgentdSharedReplayHostV1::new(
            Arc::clone(&self.store),
            self.current.consumer().clone(),
            "dense.cell.action-head".into(),
            self.current.consumer().agent_id().clone(),
        )?)
    }
}

pub struct Owner {
    _directory: tempfile::TempDir,
    pub config: LearningArtifactOwnerServiceConfigV1,
    pub key: SigningKey,
}

impl Owner {
    pub fn new() -> TestResult<Self> {
        let directory = tempfile::tempdir()?;
        let root = owned_fixture_root(&directory)?;
        let key = SigningKey::from_bytes(&[39; 32]);
        let time = now();
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
            authority_domain_id: id("dense.dataset.authority"),
            registry_id: id("dense.withdrawals"),
            scope_id: id("dense.scope"),
        });
        let scope = withdrawals.scope_digest().ok_or("withdrawal scope")?;
        let signer = TrustedArtifactSignerV1 {
            signer_id: id("dense.artifact.authority"),
            verifying_key: key.verifying_key().to_bytes(),
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 1,
            valid_from: time - 1_000,
            expires_at: time + 3_600_000,
            revoked_at: None,
        };
        let trust = ArtifactOwnerTrustV1 {
            registry_id: id("dense.artifacts"),
            withdrawal_scope_digest: scope,
            minimum_registry_generation: Generation::new(1)?,
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![signer.clone()],
            head_signers: vec![signer],
        };
        let mut lease = SignedArtifactWriterLeaseV1 {
            lease_id: id("dense.writer.lease"),
            producer_id: id("dense.producer"),
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest: scope,
            signer_id: id("dense.artifact.authority"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            authority_epoch: 1,
            lease_generation: 1,
            issued_at: time - 1_000,
            expires_at: time + 3_600_000,
            signature: [0; 64],
        };
        lease.signature = key.sign(&lease.signing_bytes()).to_bytes();
        Ok(Self {
            config: LearningArtifactOwnerServiceConfigV1 {
                root,
                trust,
                writer_lease: lease,
                required_current_head: None,
                withdrawal_registry: withdrawals,
                storage_binding: digest("dense.original.owner.storage"),
                now: time,
            },
            _directory: directory,
            key,
        })
    }

    pub fn open(&self) -> TestResult<LearningArtifactOwnerService> {
        let mut config = self.config.clone();
        config.now = now();
        Ok(LearningArtifactOwnerService::open(config)?)
    }

    pub fn publish(
        &mut self,
        owner: &mut LearningArtifactOwnerService,
        manifest: LearningArtifactManifestV2,
        payload: Vec<u8>,
    ) -> TestResult<ArtifactPublicationReceiptV1> {
        let time = now();
        let admission = admit_manifest_at_withdrawal_head_v3(
            owner.withdrawal_registry(),
            owner.withdrawal_registry().head_digest(),
            manifest,
            time,
        )?;
        let predecessor = owner.registry().snapshot().head_digest;
        let operation = id(&format!(
            "publish.{}",
            admission.validated_manifest.manifest.artifact_id
        ));
        let preview = ArtifactPublicationTransactionV1::begin(
            operation.clone(),
            admission.clone(),
            owner.withdrawal_registry(),
            owner.registry(),
            predecessor,
            time,
        )?;
        let value = &admission.validated_manifest.manifest;
        let mut staged = owner.registry().clone();
        staged.append(ArtifactEvent::Register {
            event_id: id(&format!(
                "artifact-publication:{}",
                preview.intent().intent_digest
            )),
            manifest: ArtifactManifest {
                artifact_id: value.artifact_id.clone(),
                kind: value.kind,
                generation: value.generation,
                predecessor_id: value.predecessor_ids.first().cloned(),
                content_digest: value.bytes_digest,
                objective_digest: value.objective_class_digest,
                support_digest: admission.validated_manifest.manifest_digest,
                producer_id: value.producer_id.clone(),
                compatibility_digest: value.compatibility_digest,
                encoded_size_bytes: value.encoded_size_bytes,
            },
        })?;
        let mut signed = SignedCurrentArtifactHeadV1 {
            withdrawal_scope_digest: self.config.trust.withdrawal_scope_digest,
            binding: self.config.storage_binding,
            witness: RegistryHeadWitnessV1 {
                registry_id: self.config.trust.registry_id.clone(),
                generation: Generation::new(staged.records().len() as u64)?,
                head_digest: staged.snapshot().head_digest,
                predecessor_head_digest: predecessor,
                authority_epoch: 1,
                signer_id: id("dense.artifact.authority"),
                signing_key_digest: Digest32::of_bytes(&self.key.verifying_key().to_bytes()),
                issued_at: time,
                expires_at: self.config.writer_lease.expires_at,
            },
            signature: [0; 64],
        };
        signed.signature = self.key.sign(&signed.signing_bytes()).to_bytes();
        let receipt = owner.publish(LearningArtifactPublishRequestV1 {
            operation_id: operation,
            admission,
            payload,
            signed_current_head: signed.clone(),
            expected_registry_predecessor_head: predecessor,
            now: time,
        })?;
        self.config.required_current_head = Some(signed);
        Ok(receipt)
    }

    pub fn files(
        &self,
        owner: &LearningArtifactOwnerService,
        manifest: &LearningArtifactManifestV2,
    ) -> TestResult<(File, File)> {
        let receipt = owner.current_registry_view(now())?.receipt();
        Ok((
            File::open(self.config.root.join("registries").join(format!(
                "{}-{}.snapshot",
                receipt.head_digest, receipt.file_digest,
            )))?,
            File::open(self.config.root.join("payloads").join(format!(
                "{}-{}.bin",
                manifest.artifact_id, manifest.bytes_digest,
            )))?,
        ))
    }
}

pub fn head(generation: u64, weights: Vec<i64>, bias: Vec<i64>) -> TestResult<CellHeadArtifactV1> {
    let generation = Generation::new(generation)?;
    let encoder = CellActivationIdentityEncoderV1::new(
        digest("dense.source.profile"),
        generation,
        /*input_width*/ 5,
    )?;
    let cell = id("dense.cell");
    let identity = canonical_cell_head_digest_v1(
        &cell,
        generation,
        encoder.encoder_digest(),
        /*input_width*/ 5,
        /*action_width*/ 2,
        &weights,
        &bias,
        /*abstain_threshold_q24*/ Q,
    );
    Ok(CellHeadArtifactV1::from_head(CellHeadV1::new(
        cell,
        generation,
        encoder.encoder_digest(),
        identity,
        /*input_width*/ 5,
        /*action_width*/ 2,
        weights,
        bias,
        /*abstain_threshold_q24*/ Q,
    )?))
}

pub fn batch(artifact: &CellHeadArtifactV1) -> TestResult<SharedFeatureBatchV1> {
    let head = artifact.head();
    let mut encoder = CellActivationIdentityEncoderV1::new(
        digest("dense.source.profile"),
        head.generation(),
        /*input_width*/ 5,
    )?
    .into_owner()?;
    let input = vec![Q, Q / 2, 0, 0, 0];
    Ok(encoder.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: id("dense.inference"),
            generation: head.generation(),
            encoder_digest: head.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&input),
            input_features_q24: input,
        },
        std::slice::from_ref(head.cell_id()),
    )?)
}

pub fn manifest(
    name: &str,
    artifact: &CellHeadArtifactV1,
) -> TestResult<LearningArtifactManifestV2> {
    let bytes = artifact.to_bytes()?;
    let profile = DenseCellHeadProfileV1::native_scalar();
    let time = now();
    Ok(LearningArtifactManifestV2 {
        artifact_id: id(name),
        kind: ArtifactKind::Parameters,
        generation: artifact.head().generation(),
        provenance_mode: ProvenanceModeV1::DatasetDerived,
        source_dataset_digests: vec![digest("dense.parent.dataset")],
        lineage_digests: vec![artifact.head().head_digest()],
        predecessor_ids: Vec::new(),
        rollback_predecessor: None,
        bytes_digest: Digest32::of_bytes(&bytes),
        encoded_size_bytes: bytes.len() as u64,
        training_code_digest: digest("dense.authored-fixture.no-training-claim"),
        runtime_tuple_digest: profile.runtime,
        device_profile_digest: profile.device,
        objective_class_digest: digest("dense.action-objective"),
        compatibility_digest: digest("temporary.fixture.compatibility"),
        schema_profile_digest: profile.schema,
        normalization_digest: profile.normalization,
        producer_id: id("dense.producer"),
        created_at: time,
        expires_at: time + 1_800_000,
    })
}

pub fn specification(
    source: &Source,
    candidate: &CellHeadArtifactV1,
) -> TestResult<DenseCellHeadLoadSpecV1> {
    let parent = head(/*generation*/ 1, vec![0; 20], vec![0, 0, Q / 7, Q / 2])?;
    let mut spec = DenseCellHeadLoadSpecV1 {
        manifest: manifest("dense.candidate", candidate)?,
        parent_manifest: manifest("dense.parent", &parent)?,
        action: CellActionHeadSpecV1 {
            artifact_digest: Digest32::of_bytes(&candidate.to_bytes()?),
            source_profile_digest: digest("dense.source.profile"),
            source_input_width: 5,
            candidate_ids: vec![id("action.a"), id("action.b")],
        },
        parent,
        update_dataset_digest: digest("dense.update.dataset"),
        training_use_digest: digest("authored-fixture-history.not-an-authorization"),
    };
    let compatibility = spec.compatibility_digest()?;
    spec.parent_manifest.compatibility_digest = compatibility;
    spec.parent_manifest.lineage_digests.extend([
        spec.parent.head().encoder_digest(),
        spec.action.source_profile_digest,
        DenseCellHeadProfileV1::source_use_digest(&source.current)?,
    ]);
    spec.manifest.compatibility_digest = compatibility;
    spec.manifest.predecessor_ids = vec![spec.parent_manifest.artifact_id.clone()];
    spec.manifest.rollback_predecessor = Some(spec.parent_manifest.artifact_id.clone());
    spec.manifest
        .source_dataset_digests
        .push(spec.update_dataset_digest);
    let parent = validate_artifact_manifest_v2(spec.parent_manifest.clone(), now())?;
    spec.parent_manifest = parent.manifest.clone();
    spec.manifest.lineage_digests.extend([
        parent.manifest_digest,
        spec.parent_manifest.bytes_digest,
        spec.parent.head().head_digest(),
        spec.parent.head().encoder_digest(),
        spec.action.source_profile_digest,
        spec.training_use_digest,
        DenseCellHeadProfileV1::source_use_digest(&source.current)?,
    ]);
    spec.manifest = validate_artifact_manifest_v2(spec.manifest, now())?.manifest;
    Ok(spec)
}

pub fn candidate() -> TestResult<CellHeadArtifactV1> {
    let mut weights = vec![0; 20];
    weights[0] = Q;
    weights[6] = Q / 2;
    head(/*generation*/ 2, weights, vec![0, 0, Q / 7, Q / 2])
}
