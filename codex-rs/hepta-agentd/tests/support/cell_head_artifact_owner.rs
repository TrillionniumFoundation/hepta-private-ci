//! A fresh real signed Artifact owner for synthetic qualification only.
//! Keys are sampled from the host OS and never exported.
use super::TestResult;
use super::d;
use super::numeric::id;
use super::memory::PRODUCER;
use super::numeric::Numerical;
use super::numeric::PARENT;
use super::private_dir;
use super::save;
use codex_hepta_agentd::CellHeadPublicationPinsV1;
use codex_hepta_agentd::CompletedCellHeadPublicationV1;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::CellHeadTrainingErrorV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::fs::File;
use std::io::Read;
use std::path::Path;
use std::path::PathBuf;

pub struct Publisher {
    pub root: PathBuf,
    pub config: LearningArtifactOwnerServiceConfigV1,
    pub parent: ValidatedArtifactManifestV2,
    key: SigningKey,
}
impl Publisher {
    pub fn new(root: &Path, n: &Numerical, now: u64) -> TestResult<Self> {
        let root = root.join("artifact-owner");
        private_dir(&root)?;
        let mut secret = [0_u8; 32];
        File::open("/dev/urandom")?.read_exact(&mut secret)?;
        let key = SigningKey::from_bytes(&secret);
        secret.fill(0);
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
            authority_domain_id: id("synthetic-dataset-controller")?,
            registry_id: id("synthetic-dataset-withdrawals")?,
            scope_id: id("fixed-six-scope")?,
        });
        let scope = withdrawals
            .scope_digest()
            .ok_or("missing scoped withdrawal registry")?;
        let signer = TrustedArtifactSignerV1 {
            signer_id: id("synthetic-artifact-controller")?,
            verifying_key: key.verifying_key().to_bytes(),
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 1,
            valid_from: now,
            expires_at: now + 600,
            revoked_at: None,
        };
        let trust = ArtifactOwnerTrustV1 {
            registry_id: id("dense-synthetic-artifacts")?,
            withdrawal_scope_digest: scope,
            minimum_registry_generation: Generation::new(/*value*/ 1)?,
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![signer.clone()],
            head_signers: vec![signer],
        };
        let mut lease = SignedArtifactWriterLeaseV1 {
            lease_id: id("fresh-artifact-writer")?,
            producer_id: id(PRODUCER)?,
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest: scope,
            signer_id: id("synthetic-artifact-controller")?,
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            authority_epoch: 1,
            lease_generation: 1,
            issued_at: now,
            expires_at: now + 600,
            signature: [0; 64],
        };
        lease.signature = key.sign(&lease.signing_bytes()).to_bytes();
        let config = LearningArtifactOwnerServiceConfigV1 {
            root: root.clone(),
            trust,
            writer_lease: lease,
            required_current_head: None,
            withdrawal_registry: withdrawals,
            storage_binding: d("fresh-dense-artifact-storage"),
            now,
        };
        let parent = validate_artifact_manifest_v2(
            LearningArtifactManifestV2 {
                artifact_id: id("frozen-genesis-cell-head")?,
                kind: ArtifactKind::Policy,
                generation: n.parent.head().generation(),
                provenance_mode: ProvenanceModeV1::DatasetDerived,
                // Explicit baseline configuration dependence tests ancestor withdrawal.
                source_dataset_digests: vec![d("authored-genesis-configuration-dataset")],
                lineage_digests: vec![
                    Digest32::of_bytes(PARENT),
                    d("frozen-authored-configuration"),
                ],
                predecessor_ids: Vec::new(),
                rollback_predecessor: None,
                bytes_digest: Digest32::of_bytes(PARENT),
                encoded_size_bytes: PARENT.len() as u64,
                training_code_digest: d("constant-genesis-constructor-no-fit"),
                runtime_tuple_digest: d("synthetic-native-host"),
                device_profile_digest: d("test-host-declaration"),
                objective_class_digest: n.frozen.objective_class_digest.parse()?,
                compatibility_digest: n.binding.binding_digest,
                schema_profile_digest: d("cell-head-affine-q24-v1"),
                normalization_digest: n.binding.spec.source_profile_digest,
                producer_id: id(PRODUCER)?,
                created_at: now,
                expires_at: now + 300,
            },
            now,
        )?;
        save(
            root.parent().ok_or("owner parent")?,
            "artifact-authority-public.json",
            &serde_json::json!({
                "verifying_key":key.verifying_key().to_bytes(),
                "writer_signing_digest":Digest32::of_bytes(&config.writer_lease.signing_bytes()).to_string(),
                "writer_signature":config.writer_lease.signature.to_vec(),
                "issuer":"explicit-synthetic-same-controller",
                "private_key_exported":false,"independent_usefulness":false
            }),
        )?;
        Ok(Self {
            root,
            config,
            parent,
            key,
        })
    }
    pub fn pins(&self) -> Result<CellHeadPublicationPinsV1, CellHeadTrainingErrorV1> {
        Ok(CellHeadPublicationPinsV1 {
            artifact_id: id("one-fitted-dense-cell-head")?,
            predecessor_artifact_id: self.parent.manifest.artifact_id.clone(),
            predecessor_closure: vec![self.parent.clone()],
            objective_class_digest: self.parent.manifest.objective_class_digest,
            training_code_digest: d("frozen-existing-ridge-action-only-test-profile"),
            runtime_tuple_digest: d("synthetic-native-host"),
            device_profile_digest: d("test-host-declaration"),
        })
    }
    pub fn request(
        &self,
        owner: &LearningArtifactOwnerService,
        operation: &str,
        manifest: LearningArtifactManifestV2,
        payload: Vec<u8>,
        now: u64,
    ) -> TestResult<LearningArtifactPublishRequestV1> {
        let admission = admit_manifest_at_withdrawal_head_v3(
            owner.withdrawal_registry(),
            owner.withdrawal_registry().head_digest(),
            manifest,
            now,
        )?;
        let predecessor = owner.registry().snapshot().head_digest;
        let transaction = ArtifactPublicationTransactionV1::begin(
            id(operation)?,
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
            ))?,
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
        let mut signed = SignedCurrentArtifactHeadV1 {
            withdrawal_scope_digest: owner
                .withdrawal_registry()
                .scope_digest()
                .ok_or("withdrawal scope")?,
            binding: self.config.storage_binding,
            witness: RegistryHeadWitnessV1 {
                registry_id: self.config.trust.registry_id.clone(),
                generation: Generation::new(owner.registry().records().len() as u64 + 1)?,
                head_digest: staged.snapshot().head_digest,
                predecessor_head_digest: predecessor,
                authority_epoch: 1,
                signer_id: id("synthetic-artifact-controller")?,
                signing_key_digest: Digest32::of_bytes(&self.key.verifying_key().to_bytes()),
                issued_at: now,
                expires_at: now + 300,
            },
            signature: [0; 64],
        };
        signed.signature = self.key.sign(&signed.signing_bytes()).to_bytes();
        Ok(LearningArtifactPublishRequestV1 {
            operation_id: id(operation)?,
            admission,
            payload,
            signed_current_head: signed,
            expected_registry_predecessor_head: predecessor,
            now,
        })
    }
    pub fn candidate_request(
        &self,
        owner: &LearningArtifactOwnerService,
        candidate: &CompletedCellHeadPublicationV1,
        now: u64,
    ) -> TestResult<LearningArtifactPublishRequestV1> {
        self.request(
            owner,
            "one-original-candidate-publication",
            candidate.manifest(now, now + 240),
            candidate.payload().to_vec(),
            now,
        )
    }
    pub fn snapshot_path(
        &self,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> TestResult<PathBuf> {
        let receipt = owner.current_registry_view(now)?.receipt();
        Ok(self.root.join("registries").join(format!(
            "{}-{}.snapshot",
            receipt.head_digest, receipt.file_digest
        )))
    }
    pub fn files(
        &self,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> TestResult<(File, File)> {
        let payload = self.root.join("payloads").join(format!(
            "{}-{}.bin",
            self.pins()?.artifact_id,
            super::numeric::CANDIDATE_SHA
        ));
        Ok((
            File::open(self.snapshot_path(owner, now)?)?,
            File::open(payload)?,
        ))
    }
    pub fn withdraw_parent(
        &self,
        owner: &mut LearningArtifactOwnerService,
        now: u64,
    ) -> TestResult<()> {
        let mut next = owner.withdrawal_registry().clone();
        next.append(DatasetWithdrawalNoticeV1 {
            notice_id: id("withdraw-authored-genesis-configuration")?,
            dataset_digest: self.parent.manifest.source_dataset_digests[0],
            source_tombstone_digest: d("synthetic-configuration-withdrawal"),
            authority_id: id("synthetic-dataset-controller")?,
            credential_chain_digest: d("explicit-test-controller-installation"),
            signing_key_digest: Digest32::of_bytes(&self.key.verifying_key().to_bytes()),
            authority_epoch: 1,
            issued_at: now,
        })?;
        let receipt = write_dataset_withdrawal_snapshot_beneath(
            &self.root,
            "withdrawal.snapshot",
            &next,
            self.config.storage_binding,
        )?;
        save(
            self.root.parent().ok_or("owner parent")?,
            "withdrawal-receipt.json",
            &serde_json::json!({"receipt":format!("{receipt:?}")}),
        )?;
        owner.install_withdrawal_frontier(next)?;
        Ok(())
    }
    pub fn withdraw_selected_dataset(
        &self,
        owner: &mut LearningArtifactOwnerService,
        dataset: Digest32,
        now: u64,
    ) -> TestResult<()> {
        let mut next = owner.withdrawal_registry().clone();
        next.append(DatasetWithdrawalNoticeV1 {
            notice_id: id("withdraw-selected-gen3-source")?,
            dataset_digest: dataset,
            source_tombstone_digest: d("synthetic-configuration-withdrawal"),
            authority_id: id("synthetic-dataset-controller")?,
            credential_chain_digest: d("explicit-test-controller-installation"),
            signing_key_digest: Digest32::of_bytes(&self.key.verifying_key().to_bytes()),
            authority_epoch: 1,
            issued_at: now,
        })?;
        let receipt = write_dataset_withdrawal_snapshot_beneath(
            &self.root,
            "withdrawal.snapshot",
            &next,
            self.config.storage_binding,
        )?;
        save(
            self.root.parent().ok_or("owner parent")?,
            "selected-withdrawal-receipt.json",
            &serde_json::json!({"receipt":format!("{receipt:?}")}),
        )?;
        owner.install_withdrawal_frontier(next)?;
        Ok(())
    }
}
