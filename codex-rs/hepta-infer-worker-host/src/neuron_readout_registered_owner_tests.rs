//! Deterministic research fixture keys. These never authorize a deployed owner.

use std::fs::File;
use std::path::PathBuf;
use std::sync::Arc;

use codex_hepta_learning_artifacts::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use super::now_seconds;
use crate::neuron_microbatch::readout_artifact::Result;
use crate::neuron_microbatch::readout_artifact::projection;

pub fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub struct Publisher {
    pub config: LearningArtifactOwnerServiceConfigV1,
    key: SigningKey,
    selector_key: SigningKey,
}

impl Publisher {
    pub fn new(root: PathBuf, now: u64) -> Result<Self> {
        let key = SigningKey::from_bytes(&[9; 32]);
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
            authority_domain_id: StableId::new("fixture-dataset-authority")?,
            registry_id: StableId::new("fixture-withdrawals")?,
            scope_id: StableId::new("fixture-readout-registration-scope")?,
        });
        let scope = withdrawals
            .scope_digest()
            .ok_or("fixture withdrawal scope absent")?;
        let signer = TrustedArtifactSignerV1 {
            signer_id: StableId::new("fixture-owner-authority")?,
            verifying_key: key.verifying_key().to_bytes(),
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 10,
            valid_from: now.saturating_sub(/* rhs */ 10),
            expires_at: now + 600,
            revoked_at: None,
        };
        let initial_registry_generation = 1;
        let trust = ArtifactOwnerTrustV1 {
            registry_id: StableId::new("fixture-readout-registration-artifacts")?,
            withdrawal_scope_digest: scope,
            minimum_registry_generation: Generation::new(initial_registry_generation)?,
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![signer.clone()],
            head_signers: vec![signer],
        };
        let mut lease = SignedArtifactWriterLeaseV1 {
            lease_id: StableId::new("fixture-writer-lease")?,
            producer_id: StableId::new("fixture-readout-registration-producer")?,
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest: scope,
            signer_id: StableId::new("fixture-owner-authority")?,
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            authority_epoch: 1,
            lease_generation: 1,
            issued_at: now,
            expires_at: now + 600,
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
                storage_binding: digest("explicit-fixture-readout-registration-owner-store"),
                now,
            },
            key,
            selector_key: SigningKey::from_bytes(&[41; 32]),
        })
    }

    pub fn request(
        &self,
        owner: &LearningArtifactOwnerService,
        manifest: &ValidatedArtifactManifestV2,
        payload: &[u8],
    ) -> Result<LearningArtifactPublishRequestV1> {
        let now = now_seconds();
        let admission = admit_manifest_at_withdrawal_head_v3(
            owner.withdrawal_registry(),
            owner.withdrawal_registry().head_digest(),
            manifest.manifest.clone(),
            now,
        )?;
        let predecessor = owner.registry().snapshot().head_digest;
        let operation_id =
            StableId::new(format!("fixture-publish:{}", manifest.manifest.artifact_id))?;
        let preview = ArtifactPublicationTransactionV1::begin(
            operation_id.clone(),
            admission.clone(),
            owner.withdrawal_registry(),
            owner.registry(),
            predecessor,
            now,
        )?;
        let mut staged = owner.registry().clone();
        // Same public preview used by existing terminal-publication fixtures.
        // The real owner independently reproduces and commits this exact head.
        staged.append(ArtifactEvent::Register {
            event_id: StableId::new(format!(
                "artifact-publication:{}",
                preview.intent().intent_digest
            ))?,
            manifest: projection(manifest),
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
                signer_id: StableId::new("fixture-owner-authority")?,
                signing_key_digest: Digest32::of_bytes(&self.key.verifying_key().to_bytes()),
                issued_at: now,
                expires_at: now + 600,
            },
            signature: [0; 64],
        };
        signed.signature = self.key.sign(&signed.signing_bytes()).to_bytes();
        Ok(LearningArtifactPublishRequestV1 {
            operation_id,
            admission,
            payload: payload.to_vec(),
            signed_current_head: signed,
            expected_registry_predecessor_head: predecessor,
            now,
        })
    }

    pub fn selection(
        &self,
        owner: &LearningArtifactOwnerService,
        manifest: &ValidatedArtifactManifestV2,
        expires_at: u64,
    ) -> Result<(SignedArtifactSelectionV1, Arc<ArtifactSelectionVerifierV1>)> {
        let now = now_seconds();
        let current = owner.current_registry_view(now)?;
        let value = &manifest.manifest;
        let selector_id = StableId::new("fixture-independent-selector")?;
        let verifier = ArtifactSelectionVerifierV1::new(
            ArtifactSelectionTrustV1 {
                registry_id: self.config.trust.registry_id.clone(),
                withdrawal_scope_digest: self.config.trust.withdrawal_scope_digest,
                minimum_authority_epoch: 1,
                selectors: vec![TrustedArtifactSelectorV1 {
                    selector_id: selector_id.clone(),
                    verifying_key: self.selector_key.verifying_key().to_bytes(),
                    minimum_authority_epoch: 1,
                    maximum_authority_epoch: 10,
                    valid_from: now.saturating_sub(/* rhs */ 10),
                    expires_at: now + 600,
                    revoked_at: None,
                }],
            },
            &self.config.trust,
        )?;
        let mut selection = SignedArtifactSelectionV1 {
            selection_id: StableId::new(format!("fixture-select:{}", value.artifact_id))?,
            artifact_id: value.artifact_id.clone(),
            registry_id: self.config.trust.registry_id.clone(),
            withdrawal_scope_digest: self.config.trust.withdrawal_scope_digest,
            registry_head_digest: current.receipt().head_digest,
            current_witness_digest: current.witness_digest(),
            current_trust_digest: current.trust_digest(),
            artifact_kind: value.kind,
            artifact_generation: value.generation,
            predecessor_id: projection(manifest).predecessor_id,
            content_digest: value.bytes_digest,
            objective_digest: value.objective_class_digest,
            support_digest: manifest.manifest_digest,
            compatibility_digest: value.compatibility_digest,
            encoded_size_bytes: value.encoded_size_bytes,
            selector_id,
            selector_credential_digest: digest("explicit-fixture-selection-credential"),
            signing_key_digest: Digest32::of_bytes(&self.selector_key.verifying_key().to_bytes()),
            authority_epoch: 1,
            issued_at: now,
            expires_at,
            signature: [0; 64],
        };
        selection.signature = self
            .selector_key
            .sign(&selection.signing_bytes())
            .to_bytes();
        let verified = verifier.verify(&selection, &current, now)?;
        if verified.authority().grants_any() {
            return Err("fixture selection granted authority".into());
        }
        Ok((selection, Arc::new(verifier)))
    }

    pub fn files(
        &self,
        owner: &LearningArtifactOwnerService,
        manifest: &ValidatedArtifactManifestV2,
    ) -> Result<(File, File)> {
        let now = now_seconds();
        let current = owner.current_registry_view(now)?;
        let receipt = current.receipt();
        let snapshot = self.config.root.join("registries").join(format!(
            "{}-{}.snapshot",
            receipt.head_digest, receipt.file_digest,
        ));
        let value = &manifest.manifest;
        let payload = self
            .config
            .root
            .join("payloads")
            .join(format!("{}-{}.bin", value.artifact_id, value.bytes_digest,));
        Ok((File::open(snapshot)?, File::open(payload)?))
    }
}
