//! Real Artifact Owner files with fixture-only signing keys and clock 20.
//! Base/adapter are literal Q24 parameter bytes; their forward is not executed.
use super::Result;
use super::checked;
use super::digest;
use super::files;
use super::generation;
use super::id;
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::Digest32;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::fs::File;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;

fn artifact_key() -> SigningKey {
    SigningKey::from_bytes(&[29; 32])
}

pub(super) fn owner_config(root: &Path) -> LearningArtifactOwnerServiceConfigV1 {
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
        authority_domain_id: id("fixture-dataset-authority"),
        registry_id: id("fixture-withdrawals"),
        scope_id: id("fixture-scope"),
    });
    let scope_digest = withdrawals.scope_digest().expect("scope");
    let key = artifact_key();
    let signer = TrustedArtifactSignerV1 {
        signer_id: id("fixture-artifact-authority"),
        verifying_key: key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 1,
        valid_from: 1,
        expires_at: 1_000,
        revoked_at: None,
    };
    let mut lease = SignedArtifactWriterLeaseV1 {
        lease_id: id("fixture-writer-lease"),
        producer_id: id("fixture-artifact-producer"),
        registry_id: id("fixture-artifacts"),
        withdrawal_scope_digest: scope_digest,
        signer_id: signer.signer_id.clone(),
        signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
        authority_epoch: 1,
        lease_generation: 1,
        issued_at: 10,
        expires_at: 1_000,
        signature: [0; 64],
    };
    lease.signature = key.sign(&lease.signing_bytes()).to_bytes();
    LearningArtifactOwnerServiceConfigV1 {
        root: root.to_owned(),
        trust: ArtifactOwnerTrustV1 {
            registry_id: id("fixture-artifacts"),
            withdrawal_scope_digest: scope_digest,
            minimum_registry_generation: generation(/*value*/ 1),
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![signer.clone()],
            head_signers: vec![signer],
        },
        writer_lease: lease,
        required_current_head: None,
        withdrawal_registry: withdrawals,
        storage_binding: digest("fixture-storage-binding"),
        now: 20,
    }
}

fn publish(
    owner: &mut LearningArtifactOwnerService,
    name: &str,
    bytes: &[u8],
    artifact_generation: u64,
    head_generation: u64,
) -> LearningArtifactManifestV2 {
    let manifest = LearningArtifactManifestV2 {
        artifact_id: id(name),
        kind: ArtifactKind::Parameters,
        generation: generation(artifact_generation),
        provenance_mode: ProvenanceModeV1::DatasetIndependent,
        source_dataset_digests: vec![],
        lineage_digests: vec![digest("literal-parameter-fixture")],
        predecessor_ids: vec![],
        rollback_predecessor: None,
        bytes_digest: Digest32::of_bytes(bytes),
        encoded_size_bytes: bytes.len() as u64,
        training_code_digest: Digest32::of_bytes(include_bytes!("artifacts.rs")),
        runtime_tuple_digest: digest("declared-upstream-runtime"),
        device_profile_digest: digest("declared-device"),
        objective_class_digest: digest("fixture-objective"),
        compatibility_digest: digest("fixture-reference-compatibility"),
        schema_profile_digest: digest("fixture-parameter-format"),
        normalization_digest: digest("fixture-normalization"),
        producer_id: id("fixture-artifact-producer"),
        created_at: 10,
        expires_at: 1_000,
    };
    let predecessor = owner.registry().snapshot().head_digest;
    let admission = admit_manifest_at_withdrawal_head_v3(
        owner.withdrawal_registry(),
        owner.withdrawal_registry().head_digest(),
        manifest.clone(),
        /*now*/ 20,
    )
    .expect("original admission");
    let operation = id(&format!("publish-{name}"));
    let preview = ArtifactPublicationTransactionV1::begin(
        operation.clone(),
        admission.clone(),
        owner.withdrawal_registry(),
        owner.registry(),
        predecessor,
        /*now*/ 20,
    )
    .expect("preview");
    let mut staged = owner.registry().clone();
    let m = &admission.validated_manifest.manifest;
    staged
        .append(ArtifactEvent::Register {
            event_id: id(&format!(
                "artifact-publication:{}",
                preview.intent().intent_digest
            )),
            manifest: ArtifactManifest {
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
            },
        })
        .expect("independent fixture preview");
    let key = artifact_key();
    let mut current = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: owner.withdrawal_registry().scope_digest().expect("scope"),
        binding: digest("fixture-storage-binding"),
        witness: RegistryHeadWitnessV1 {
            registry_id: id("fixture-artifacts"),
            generation: generation(head_generation),
            head_digest: staged.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: id("fixture-artifact-authority"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: 20,
            expires_at: 1_000,
        },
        signature: [0; 64],
    };
    current.signature = key.sign(&current.signing_bytes()).to_bytes();
    owner
        .publish(LearningArtifactPublishRequestV1 {
            operation_id: operation,
            admission,
            payload: bytes.to_vec(),
            signed_current_head: current,
            expected_registry_predecessor_head: predecessor,
            now: 20,
        })
        .expect("actual owner publication");
    manifest
}

/// One actual file-backed artifact owner throughout A then B.
pub struct Artifacts {
    directory: PathBuf,
    pub owner: Arc<Mutex<LearningArtifactOwnerService>>,
    base: LearningArtifactManifestV2,
    adapter: LearningArtifactManifestV2,
    heads: u64,
}
impl Artifacts {
    pub fn new(directory: &Path, base: &[u8], adapter: &[u8]) -> Result<Self> {
        files::create_dir(directory)?;
        let mut owner = checked(LearningArtifactOwnerService::open(owner_config(directory)))?;
        let base = publish(&mut owner, "base", base, 1, 1);
        let adapter = publish(&mut owner, "adapter", adapter, 1, 2);
        Ok(Self {
            directory: directory.to_owned(),
            owner: Arc::new(Mutex::new(owner)),
            base,
            adapter,
            heads: 0,
        })
    }
    pub fn publish_head(
        &mut self,
        generation: u64,
        bytes: &[u8],
    ) -> Result<[LearningArtifactManifestV2; 3]> {
        if generation != self.heads + 1 || generation > 2 {
            return Err("exact two sequential artifact heads".into());
        }
        let head = {
            let mut owner = self.owner.lock().map_err(|_| "artifact owner mutex")?;
            publish(
                &mut owner,
                &format!("head-{generation}"),
                bytes,
                generation,
                generation + 2,
            )
        };
        self.heads = generation;
        Ok([self.base.clone(), self.adapter.clone(), head])
    }
    pub fn file(&self, manifest: &LearningArtifactManifestV2) -> Result<File> {
        Ok(File::open(self.directory.join("payloads").join(format!(
            "{}-{}.bin",
            manifest.artifact_id, manifest.bytes_digest
        )))?)
    }
    pub fn inputs(
        &self,
        manifests: &[LearningArtifactManifestV2; 3],
    ) -> Result<CellParameterClosureInputsV1> {
        Ok(CellParameterClosureInputsV1 {
            shared_base: CellParameterPayloadV1 {
                file: self.file(&manifests[0])?,
                manifest: manifests[0].clone(),
            },
            adapter: CellParameterPayloadV1 {
                file: self.file(&manifests[1])?,
                manifest: manifests[1].clone(),
            },
            head: CellParameterPayloadV1 {
                file: self.file(&manifests[2])?,
                manifest: manifests[2].clone(),
            },
            maximum_payload_bytes: 128 * 1024,
        })
    }
}
