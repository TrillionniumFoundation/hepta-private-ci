//! Actual isolated Artifact publisher and a separately keyed selector.
//! Keys are OS sampled and privately held by the respective components. This
//! establishes functional role separation, not independent scientific benefit.

use super::*;
use codex_hepta_learning_artifacts::*;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::io::Read;

type DevResult<T = ()> = PipelineResult<T>;

fn key() -> DevResult<SigningKey> {
    let mut secret = [0_u8; 32];
    File::open("/dev/urandom")?.read_exact(&mut secret)?;
    let key = SigningKey::from_bytes(&secret);
    secret.fill(0);
    Ok(key)
}

pub(super) struct Publisher {
    pub config: LearningArtifactOwnerServiceConfigV1,
    pub parent: ValidatedArtifactManifestV2,
    key: SigningKey,
}

impl Publisher {
    pub fn new(
        root: &Path,
        parent: &CellHeadArtifactV1,
        binding: &CellActionHeadBindingV1,
        class: Digest32,
        now: u64,
    ) -> DevResult<Self> {
        let root = root.join("artifact-owner");
        private_dir(&root)?;
        let key = key()?;
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
            authority_domain_id: id("dev-dataset-controller"),
            registry_id: id("dev-withdrawals"),
            scope_id: id("observed-daemon-data"),
        });
        let withdrawal_scope_digest = withdrawals.scope_digest().ok_or("withdrawal scope")?;
        let signer = TrustedArtifactSignerV1 {
            signer_id: id("dev-artifact-controller"),
            verifying_key: key.verifying_key().to_bytes(),
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 1,
            valid_from: now,
            expires_at: now + 600,
            revoked_at: None,
        };
        let trust = ArtifactOwnerTrustV1 {
            registry_id: id("dev-learned-cell-artifacts"),
            withdrawal_scope_digest,
            minimum_registry_generation: Generation::new(/*value*/ 1)?,
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![signer.clone()],
            head_signers: vec![signer],
        };
        let mut writer_lease = SignedArtifactWriterLeaseV1 {
            lease_id: id("dev-artifact-writer"),
            producer_id: id("dev-training-owner"),
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest,
            signer_id: id("dev-artifact-controller"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            authority_epoch: 1,
            lease_generation: 1,
            issued_at: now,
            expires_at: now + 600,
            signature: [0; 64],
        };
        writer_lease.signature = key.sign(&writer_lease.signing_bytes()).to_bytes();
        let config = LearningArtifactOwnerServiceConfigV1 {
            root,
            trust,
            writer_lease,
            required_current_head: None,
            withdrawal_registry: withdrawals,
            storage_binding: digest("dev-retained-cell-artifacts"),
            now,
        };
        let bytes = parent.to_bytes()?;
        let parent = validate_artifact_manifest_v2(
            LearningArtifactManifestV2 {
                artifact_id: id("dev-parent-head"),
                kind: ArtifactKind::Policy,
                generation: parent.head().generation(),
                provenance_mode: ProvenanceModeV1::DatasetDerived,
                source_dataset_digests: vec![digest("explicit-parent-configuration")],
                lineage_digests: vec![Digest32::of_bytes(&bytes)],
                predecessor_ids: vec![],
                rollback_predecessor: None,
                bytes_digest: Digest32::of_bytes(&bytes),
                encoded_size_bytes: bytes.len() as u64,
                training_code_digest: digest("explicit-parent-no-fit"),
                runtime_tuple_digest: digest("native-dev-realm"),
                device_profile_digest: digest("dev-cpu"),
                objective_class_digest: class,
                compatibility_digest: binding.binding_digest,
                schema_profile_digest: digest("cell-head-affine-q24-v1"),
                normalization_digest: binding.spec.source_profile_digest,
                producer_id: id("dev-training-owner"),
                created_at: now,
                expires_at: now + 300,
            },
            now,
        )?;
        Ok(Self {
            config,
            parent,
            key,
        })
    }

    pub fn pins(&self) -> CellHeadPublicationPinsV1 {
        CellHeadPublicationPinsV1 {
            artifact_id: id("dev-fitted-head"),
            predecessor_artifact_id: self.parent.manifest.artifact_id.clone(),
            predecessor_closure: vec![self.parent.clone()],
            objective_class_digest: self.parent.manifest.objective_class_digest,
            training_code_digest: digest("actual-action-only-ridge-fit"),
            runtime_tuple_digest: digest("native-dev-realm"),
            device_profile_digest: digest("dev-cpu"),
        }
    }

    pub fn request(
        &self,
        owner: &LearningArtifactOwnerService,
        operation: &str,
        manifest: LearningArtifactManifestV2,
        payload: Vec<u8>,
        now: u64,
    ) -> DevResult<LearningArtifactPublishRequestV1> {
        let admission = admit_manifest_at_withdrawal_head_v3(
            owner.withdrawal_registry(),
            owner.withdrawal_registry().head_digest(),
            manifest,
            now,
        )?;
        let predecessor = owner.registry().snapshot().head_digest;
        let transaction = ArtifactPublicationTransactionV1::begin(
            id(operation),
            admission.clone(),
            owner.withdrawal_registry(),
            owner.registry(),
            predecessor,
            now,
        )?;
        let value = &admission.validated_manifest.manifest;
        let mut staged = owner.registry().clone();
        staged.append(ArtifactEvent::Register {
            event_id: id(&format!(
                "artifact-publication:{}",
                transaction.intent().intent_digest
            )),
            manifest: ArtifactManifest {
                artifact_id: value.artifact_id.clone(),
                kind: value.kind,
                generation: value.generation,
                predecessor_id: if value.predecessor_ids.len() == 1 {
                    value.predecessor_ids.first().cloned()
                } else {
                    None
                },
                content_digest: value.bytes_digest,
                objective_digest: value.objective_class_digest,
                support_digest: admission.validated_manifest.manifest_digest,
                producer_id: value.producer_id.clone(),
                compatibility_digest: value.compatibility_digest,
                encoded_size_bytes: value.encoded_size_bytes,
            },
        })?;
        let mut signed_current_head = SignedCurrentArtifactHeadV1 {
            withdrawal_scope_digest: self.config.trust.withdrawal_scope_digest,
            binding: self.config.storage_binding,
            witness: RegistryHeadWitnessV1 {
                registry_id: self.config.trust.registry_id.clone(),
                generation: Generation::new(owner.registry().records().len() as u64 + 1)?,
                head_digest: staged.snapshot().head_digest,
                predecessor_head_digest: predecessor,
                authority_epoch: 1,
                signer_id: id("dev-artifact-controller"),
                signing_key_digest: Digest32::of_bytes(&self.key.verifying_key().to_bytes()),
                issued_at: now,
                expires_at: now + 300,
            },
            signature: [0; 64],
        };
        signed_current_head.signature = self
            .key
            .sign(&signed_current_head.signing_bytes())
            .to_bytes();
        Ok(LearningArtifactPublishRequestV1 {
            operation_id: id(operation),
            admission,
            payload,
            signed_current_head,
            expected_registry_predecessor_head: predecessor,
            now,
        })
    }

    pub fn files(
        &self,
        owner: &LearningArtifactOwnerService,
        artifact_digest: Digest32,
        now: u64,
    ) -> DevResult<(File, File)> {
        let receipt = owner.current_registry_view(now)?.receipt();
        Ok((
            File::open(self.config.root.join("registries").join(format!(
                "{}-{}.snapshot",
                receipt.head_digest, receipt.file_digest
            )))?,
            File::open(
                self.config
                    .root
                    .join("payloads")
                    .join(format!("{}-{artifact_digest}.bin", self.pins().artifact_id)),
            )?,
        ))
    }
}

pub(super) struct Selector {
    key: SigningKey,
    pub verifier: Arc<ArtifactSelectionVerifierV1>,
}

impl Selector {
    pub fn new(publisher: &Publisher, now: u64) -> DevResult<Self> {
        let key = key()?;
        let verifier = Arc::new(ArtifactSelectionVerifierV1::new(
            ArtifactSelectionTrustV1 {
                registry_id: publisher.config.trust.registry_id.clone(),
                withdrawal_scope_digest: publisher.config.trust.withdrawal_scope_digest,
                minimum_authority_epoch: 1,
                selectors: vec![TrustedArtifactSelectorV1 {
                    selector_id: id("dev-cold-start-selector"),
                    verifying_key: key.verifying_key().to_bytes(),
                    minimum_authority_epoch: 1,
                    maximum_authority_epoch: 1,
                    valid_from: now,
                    expires_at: now + 300,
                    revoked_at: None,
                }],
            },
            &publisher.config.trust,
        )?);
        Ok(Self { key, verifier })
    }

    /// Selection binds an actual published current candidate. The integration
    /// caller has already observed the real retention-accepted strict result;
    /// this grants only exact loading and makes no independent quality claim.
    pub fn select(
        &self,
        publisher: &Publisher,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> DevResult<SignedArtifactSelectionV1> {
        let current = owner.current_registry_view(now)?;
        let manifest = current
            .registry()
            .manifest(&publisher.pins().artifact_id)
            .ok_or("published candidate missing")?;
        let mut value = SignedArtifactSelectionV1 {
            selection_id: id("dev-one-cold-selection"),
            artifact_id: manifest.artifact_id.clone(),
            registry_id: publisher.config.trust.registry_id.clone(),
            withdrawal_scope_digest: publisher.config.trust.withdrawal_scope_digest,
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
            selector_id: id("dev-cold-start-selector"),
            selector_credential_digest: digest("dev-selector-enrolled-by-test-operator"),
            signing_key_digest: Digest32::of_bytes(&self.key.verifying_key().to_bytes()),
            authority_epoch: 1,
            issued_at: now,
            expires_at: now + 240,
            signature: [0; 64],
        };
        value.signature = self.key.sign(&value.signing_bytes()).to_bytes();
        self.verifier.verify(&value, &current, now)?;
        Ok(value)
    }
}
