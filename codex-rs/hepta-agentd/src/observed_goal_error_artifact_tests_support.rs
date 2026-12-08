//! Actual independently keyed development Artifact writer and selector. Cold
//! reopening retains public signatures only and cannot issue another selection.

use super::test_realm::TestResult;
use super::test_realm::digest;
use super::test_realm::id;
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde::Deserialize;
use serde::Serialize;
use std::fs::File;
use std::io::Read;
use std::path::Path;
use std::sync::Arc;

#[derive(Serialize, Deserialize)]
pub(super) struct Public {
    pub issued_at: u64,
    writer_key: Vec<u8>,
    writer_signature: Vec<u8>,
    selector_key: Vec<u8>,
    selection_signature: Vec<u8>,
    selection_bytes: Vec<u8>,
}

pub(super) struct Publisher {
    pub config: LearningArtifactOwnerServiceConfigV1,
    writer: SigningKey,
    selector: SigningKey,
    public: Public,
}

pub(super) fn fresh_key() -> TestResult<SigningKey> {
    let mut secret = [0; 32];
    File::open("/dev/urandom")?.read_exact(&mut secret)?;
    let key = SigningKey::from_bytes(&secret);
    secret.fill(0);
    Ok(key)
}

impl Public {
    pub fn config(
        &self,
        root: &Path,
        now: u64,
    ) -> TestResult<LearningArtifactOwnerServiceConfigV1> {
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
            authority_domain_id: id("observed-development-dataset-controller"),
            registry_id: id("observed-development-withdrawals"),
            scope_id: id("observed-goal-error-research"),
        });
        let withdrawal_scope_digest = withdrawals.scope_digest().ok_or("withdrawal scope")?;
        let key: [u8; 32] = self
            .writer_key
            .clone()
            .try_into()
            .map_err(|_| "writer public key")?;
        let trusted = TrustedArtifactSignerV1 {
            signer_id: id("observed-artifact-writer"),
            verifying_key: key,
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 1,
            valid_from: self.issued_at,
            expires_at: self.issued_at + 600,
            revoked_at: None,
        };
        let trust = ArtifactOwnerTrustV1 {
            registry_id: id("observed-goal-error-artifacts"),
            withdrawal_scope_digest,
            minimum_registry_generation: Generation::new(1)?,
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![trusted.clone()],
            head_signers: vec![trusted],
        };
        let lease = SignedArtifactWriterLeaseV1 {
            lease_id: id("observed-artifact-writer-lease"),
            producer_id: id("observed-goal-error-learner"),
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest,
            signer_id: id("observed-artifact-writer"),
            signing_key_digest: Digest32::of_bytes(&key),
            authority_epoch: 1,
            lease_generation: 1,
            issued_at: self.issued_at,
            expires_at: self.issued_at + 600,
            signature: self
                .writer_signature
                .clone()
                .try_into()
                .map_err(|_| "writer signature")?,
        };
        Ok(LearningArtifactOwnerServiceConfigV1 {
            root: root.to_path_buf(),
            trust,
            writer_lease: lease,
            required_current_head: None,
            withdrawal_registry: withdrawals,
            storage_binding: digest("observed-goal-error-original-artifact-store"),
            now,
        })
    }

    pub fn verifier(
        &self,
        config: &LearningArtifactOwnerServiceConfigV1,
    ) -> TestResult<Arc<ArtifactSelectionVerifierV1>> {
        Ok(Arc::new(ArtifactSelectionVerifierV1::new(
            ArtifactSelectionTrustV1 {
                registry_id: config.trust.registry_id.clone(),
                withdrawal_scope_digest: config.trust.withdrawal_scope_digest,
                minimum_authority_epoch: 1,
                selectors: vec![TrustedArtifactSelectorV1 {
                    selector_id: id("observed-research-selector"),
                    verifying_key: self
                        .selector_key
                        .clone()
                        .try_into()
                        .map_err(|_| "selector public key")?,
                    minimum_authority_epoch: 1,
                    maximum_authority_epoch: 1,
                    valid_from: self.issued_at,
                    expires_at: self.issued_at + 600,
                    revoked_at: None,
                }],
            },
            &config.trust,
        )?))
    }

    pub fn selection(
        &self,
        config: &LearningArtifactOwnerServiceConfigV1,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> TestResult<SignedArtifactSelectionV1> {
        let current = owner.current_registry_view(now)?;
        let manifest = current
            .registry()
            .manifest(&id("observed-goal-candidate"))
            .ok_or("actual publication absent")?;
        let key: [u8; 32] = self
            .selector_key
            .clone()
            .try_into()
            .map_err(|_| "selector public key")?;
        let value = SignedArtifactSelectionV1 {
            selection_id: id("observed-research-numerical-selection"),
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
            selector_id: id("observed-research-selector"),
            selector_credential_digest: Digest32::of_parts(&[
                b"isolated-research-selector-enrollment",
                &key,
            ]),
            signing_key_digest: Digest32::of_bytes(&key),
            authority_epoch: 1,
            issued_at: self.issued_at,
            expires_at: self.issued_at + 300,
            signature: self
                .selection_signature
                .clone()
                .try_into()
                .map_err(|_| "selection signature")?,
        };
        if !self.selection_bytes.is_empty() && value.signing_bytes() != self.selection_bytes {
            return Err("cold selection changed its original public signed payload".into());
        }
        Ok(value)
    }
}

impl Publisher {
    pub fn new(root: &Path, now: u64) -> TestResult<Self> {
        std::fs::create_dir(root)?;
        let writer = fresh_key()?;
        let selector = fresh_key()?;
        let mut public = Public {
            issued_at: now,
            writer_key: writer.verifying_key().to_bytes().to_vec(),
            writer_signature: vec![0; 64],
            selector_key: selector.verifying_key().to_bytes().to_vec(),
            selection_signature: vec![0; 64],
            selection_bytes: vec![],
        };
        let mut config = public.config(root, now)?;
        config.writer_lease.signature =
            writer.sign(&config.writer_lease.signing_bytes()).to_bytes();
        public.writer_signature = config.writer_lease.signature.to_vec();
        Ok(Self {
            config,
            writer,
            selector,
            public,
        })
    }

    // Test-only publisher signs a new, genuinely short-lived head before it
    // is published. It never edits an already issued signature or its bytes.
    pub fn with_original_head_expiry(
        &self,
        mut request: LearningArtifactPublishRequestV1,
        expires_at: u64,
    ) -> TestResult<LearningArtifactPublishRequestV1> {
        if expires_at < request.now || expires_at > request.signed_current_head.witness.expires_at {
            return Err("test head expiry must be a bounded original future window".into());
        }
        request.signed_current_head.witness.expires_at = expires_at;
        request.signed_current_head.signature = self
            .writer
            .sign(&request.signed_current_head.signing_bytes())
            .to_bytes();
        Ok(request)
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
            id(operation),
            admission.clone(),
            owner.withdrawal_registry(),
            owner.registry(),
            predecessor,
            now,
        )?;
        let mut staged = owner.registry().clone();
        staged.append(ArtifactEvent::Register {
            event_id: id(&format!(
                "artifact-publication:{}",
                transaction.intent().intent_digest
            )),
            manifest: super::artifact_lineage::projection(&admission.validated_manifest),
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
                signer_id: id("observed-artifact-writer"),
                signing_key_digest: Digest32::of_bytes(&self.writer.verifying_key().to_bytes()),
                issued_at: now,
                expires_at: self.public.issued_at + 300,
            },
            signature: [0; 64],
        };
        signed_current_head.signature = self
            .writer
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

    pub fn seal_selection(
        mut self,
        owner: &LearningArtifactOwnerService,
        now: u64,
        path: &Path,
    ) -> TestResult<Public> {
        let mut selection = self.public.selection(&self.config, owner, now)?;
        selection.signature = self.selector.sign(&selection.signing_bytes()).to_bytes();
        self.public.selection_signature = selection.signature.to_vec();
        self.public.selection_bytes = selection.signing_bytes();
        let verifier = self.public.verifier(&self.config)?;
        verifier.verify(&selection, &owner.current_registry_view(now)?, now)?;
        crate::cell_semantic_process::write_new(path, &serde_json::to_vec(&self.public)?)?;
        File::open(path.parent().ok_or("public selector parent")?)?.sync_all()?;
        Ok(self.public)
    }
}

pub(super) fn files(
    root: &Path,
    owner: &LearningArtifactOwnerService,
    manifest: &ValidatedArtifactManifestV2,
    now: u64,
) -> TestResult<(File, File)> {
    let receipt = owner.current_registry_view(now)?.receipt();
    Ok((
        File::open(root.join("registries").join(format!(
            "{}-{}.snapshot",
            receipt.head_digest, receipt.file_digest
        )))?,
        File::open(root.join("payloads").join(format!(
            "{}-{}.bin",
            manifest.manifest.artifact_id, manifest.manifest.bytes_digest
        )))?,
    ))
}
