//! Fresh native count Artifact authority. Public originals retain signatures;
//! process-local signing keys never enter an archive or a child request.
use super::*;
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::io::Read;

pub(super) struct CountPublisher {
    pub config: LearningArtifactOwnerServiceConfigV1,
    writer: SigningKey,
}

impl CountPublisher {
    pub(super) fn new(root: &Path, now: u64) -> ImportResult<Self> {
        std::fs::DirBuilder::new().mode(0o700).create(root)?;
        let mut secret = [0; 32];
        File::open("/dev/urandom")?.read_exact(&mut secret)?;
        let writer = SigningKey::from_bytes(&secret);
        secret.fill(0);
        let id = |s: &str| StableId::new(s);
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
            authority_domain_id: id("imported-count-dev-dataset-controller")?,
            registry_id: id("imported-count-dev-withdrawals")?,
            scope_id: id("imported-external-count-research")?,
        });
        let scope = withdrawals
            .scope_digest()
            .ok_or("actual count withdrawal scope absent")?;
        let trusted = TrustedArtifactSignerV1 {
            signer_id: id("imported-count-artifact-writer")?,
            verifying_key: writer.verifying_key().to_bytes(),
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 1,
            valid_from: now,
            expires_at: now + 600,
            revoked_at: None,
        };
        let trust = ArtifactOwnerTrustV1 {
            registry_id: id("imported-count-research-artifacts")?,
            withdrawal_scope_digest: scope,
            minimum_registry_generation: Generation::new(1)?,
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![trusted.clone()],
            head_signers: vec![trusted],
        };
        let mut lease = SignedArtifactWriterLeaseV1 {
            lease_id: id("imported-count-artifact-writer-lease")?,
            producer_id: id("imported-count-dev-learner")?,
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest: scope,
            signer_id: id("imported-count-artifact-writer")?,
            signing_key_digest: Digest32::of_bytes(&writer.verifying_key().to_bytes()),
            authority_epoch: 1,
            lease_generation: 1,
            issued_at: now,
            expires_at: now + 600,
            signature: [0; 64],
        };
        lease.signature = writer.sign(&lease.signing_bytes()).to_bytes();
        let config = LearningArtifactOwnerServiceConfigV1 {
            root: root.to_path_buf(),
            trust,
            writer_lease: lease,
            required_current_head: None,
            withdrawal_registry: withdrawals,
            storage_binding: Digest32::of_bytes(root.as_os_str().as_encoded_bytes()),
            now,
        };
        crate::cell_semantic_process::write_new(
            &root.join("PUBLIC-COUNT-ARTIFACT-AUTHORITY.json"),
            &serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.imported-count-dev-artifact-public-authority.v1","registry_id":config.trust.registry_id.as_str(),
            "withdrawal_scope_sha256":scope.to_string(),"storage_binding_sha256":config.storage_binding.to_string(),
            "genesis_predecessor_head":"0".repeat(64),"minimum_generation":1,"minimum_authority_epoch":1,
            "signer":{"id":config.writer_lease.signer_id.as_str(),"key":writer.verifying_key().to_bytes().to_vec(),
                "minimum_authority_epoch":1,"maximum_authority_epoch":1,"valid_from":now,"expires_at":now+600,"revoked_at":null},
            "original_writer_lease_signing_bytes":config.writer_lease.signing_bytes(),"original_writer_lease_signature":config.writer_lease.signature.to_vec(),
            "scientific_independence":false,"adoption_status":"NO_ADOPTION"}))?,
        )?;
        File::open(root)?.sync_all()?;
        Ok(Self { config, writer })
    }

    pub(super) fn request(
        &self,
        owner: &LearningArtifactOwnerService,
        manifest: LearningArtifactManifestV2,
        payload: Vec<u8>,
        operation: &str,
        now: u64,
    ) -> ImportResult<LearningArtifactPublishRequestV1> {
        let operation_id = StableId::new(operation)?;
        let admission = admit_manifest_at_withdrawal_head_v3(
            owner.withdrawal_registry(),
            owner.withdrawal_registry().head_digest(),
            manifest,
            now,
        )?;
        let predecessor = owner.registry().snapshot().head_digest;
        let transaction = ArtifactPublicationTransactionV1::begin(
            operation_id.clone(),
            admission.clone(),
            owner.withdrawal_registry(),
            owner.registry(),
            predecessor,
            now,
        )?;
        let m = &admission.validated_manifest.manifest;
        let projection = ArtifactManifest {
            artifact_id: m.artifact_id.clone(),
            kind: m.kind,
            generation: m.generation,
            predecessor_id: m.predecessor_ids.first().cloned(),
            content_digest: m.bytes_digest,
            objective_digest: m.objective_class_digest,
            support_digest: admission.validated_manifest.manifest_digest,
            producer_id: m.producer_id.clone(),
            compatibility_digest: m.compatibility_digest,
            encoded_size_bytes: m.encoded_size_bytes,
        };
        let mut staged = owner.registry().clone();
        staged.append(ArtifactEvent::Register {
            event_id: StableId::new(format!(
                "artifact-publication:{}",
                transaction.intent().intent_digest
            ))?,
            manifest: projection,
        })?;
        let mut head = SignedCurrentArtifactHeadV1 {
            withdrawal_scope_digest: self.config.trust.withdrawal_scope_digest,
            binding: self.config.storage_binding,
            witness: RegistryHeadWitnessV1 {
                registry_id: self.config.trust.registry_id.clone(),
                generation: Generation::new(owner.registry().records().len() as u64 + 1)?,
                head_digest: staged.snapshot().head_digest,
                predecessor_head_digest: predecessor,
                authority_epoch: 1,
                signer_id: self.config.writer_lease.signer_id.clone(),
                signing_key_digest: self.config.writer_lease.signing_key_digest,
                issued_at: now,
                expires_at: self.config.writer_lease.expires_at,
            },
            signature: [0; 64],
        };
        head.signature = self.writer.sign(&head.signing_bytes()).to_bytes();
        crate::cell_semantic_process::write_new(
            &self.config.root.join("ORIGINAL-PUBLICATION-HEAD.json"),
            &serde_json::to_vec(&serde_json::json!({
            "original_signing_bytes":head.signing_bytes(),"signature":head.signature.to_vec(),"manifest_sha256":admission.validated_manifest.manifest_digest.to_string(),
            "payload_sha256":m.bytes_digest.to_string(),"operation_id":operation,"adoption_status":"NO_ADOPTION"}))?,
        )?;
        File::open(&self.config.root)?.sync_all()?;
        Ok(LearningArtifactPublishRequestV1 {
            operation_id,
            admission,
            payload,
            signed_current_head: head,
            expected_registry_predecessor_head: predecessor,
            now,
        })
    }

    pub(super) fn cold_source(
        &self,
        owner: &LearningArtifactOwnerService,
        id: &StableId,
        head: SignedCurrentArtifactHeadV1,
        now: u64,
    ) -> ImportResult<crate::current_artifact_replay_source::CurrentArtifactReplaySourceV1> {
        let view = owner.current_registry_view(now)?;
        let spec = PinnedCandidateSpec {
            registry_receipt: view.receipt(),
            manifest: view
                .registry()
                .manifest(id)
                .ok_or("published count candidate absent")?
                .clone(),
        };
        let snapshot = File::open(self.config.root.join("registries").join(format!(
            "{}-{}.snapshot",
            spec.registry_receipt.head_digest, spec.registry_receipt.file_digest
        )))?;
        let payload = File::open(self.config.root.join("payloads").join(format!(
            "{}-{}.bin",
            spec.manifest.artifact_id, spec.manifest.content_digest
        )))?;
        let loaded = load_pinned_candidate(snapshot, payload, spec)?;
        let reader = ArtifactOwnerCurrentReaderV1::open_existing(
            &self.config.root,
            self.config.trust.clone(),
            head,
            now,
        )?;
        owner.revalidate_current_registry_view(&view, now)?;
        Ok(
            crate::current_artifact_replay_source::CurrentArtifactReplaySourceV1::new(
                reader, loaded,
            ),
        )
    }
}
