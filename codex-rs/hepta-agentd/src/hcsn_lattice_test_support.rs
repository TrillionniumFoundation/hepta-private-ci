//! Real canonical parameter bytes, published only under synthetic test roles.
use super::Fixture;
use super::digest;
use super::id;
use crate::HcsnLatticeProfileV1;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use codex_hepta_learning_artifacts as a;
use codex_hepta_neuron::HcsnLatticeStoppingHeadV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::fs::File;
use std::path::PathBuf;

pub(super) const HEAD: &[u8] =
    include_bytes!("../../hepta-neuron/fixtures/hcsn-lattice-stopping-v1.json");
pub(super) struct Publication {
    pub manifest: a::LearningArtifactManifestV2,
    pub snapshot: PathBuf,
    pub payload: PathBuf,
    pub current: a::SignedCurrentArtifactHeadV1,
}
impl Publication {
    pub fn request(&self) -> Request {
        Request::LoadLattice {
            manifest: Box::new(self.manifest.clone()),
            snapshot: File::open(&self.snapshot).expect("snapshot"),
            payload: File::open(&self.payload).expect("actual head"),
        }
    }
}

pub(super) fn publish(
    f: &mut Fixture,
    kind: a::ArtifactKind,
    edit: impl FnOnce(&mut a::LearningArtifactManifestV2),
) -> Publication {
    let now = crate::authbus_ingress::now_ms().expect("clock");
    let head =
        HcsnLatticeStoppingHeadV1::load(HEAD, Digest32::of_bytes(HEAD)).expect("real parameters");
    let p = HcsnLatticeProfileV1::native_exact(&head).expect("profile");
    let mut manifest = a::LearningArtifactManifestV2 {
        artifact_id: id("lattice-real-authored-head"),
        kind,
        generation: Generation::new(1).expect("generation"),
        provenance_mode: a::ProvenanceModeV1::DatasetIndependent,
        source_dataset_digests: Vec::new(),
        lineage_digests: vec![p.authoring_code, p.theory],
        predecessor_ids: Vec::new(),
        rollback_predecessor: None,
        bytes_digest: head.digest(),
        encoded_size_bytes: HEAD.len() as u64,
        training_code_digest: p.authoring_code,
        runtime_tuple_digest: p.runtime,
        device_profile_digest: p.device,
        objective_class_digest: p.objective,
        compatibility_digest: p.compatibility,
        schema_profile_digest: p.schema,
        normalization_digest: p.normalization,
        producer_id: id("native-cell-producer"),
        created_at: now,
        expires_at: now + 30_000,
    };
    edit(&mut manifest);
    let owner = &mut f.owner.as_mut().expect("unstarted owner").artifacts;
    let withdrawals = owner.withdrawal_registry();
    let registry = a::ArtifactRegistry::new();
    let predecessor = registry.snapshot().head_digest;
    assert_eq!(owner.registry().snapshot().head_digest, predecessor);
    let admission = a::admit_manifest_at_withdrawal_head_v3(
        withdrawals,
        withdrawals.head_digest(),
        manifest,
        now,
    )
    .expect("manifest");
    let manifest = admission.validated_manifest.manifest.clone();
    let operation_id = id("lattice-fixture-publication");
    let preview = a::ArtifactPublicationTransactionV1::begin(
        operation_id.clone(),
        admission.clone(),
        withdrawals,
        &registry,
        predecessor,
        now,
    )
    .expect("preview");
    let mut staged = registry;
    staged
        .append(a::ArtifactEvent::Register {
            event_id: id(&format!(
                "artifact-publication:{}",
                preview.intent().intent_digest
            )),
            manifest: a::ArtifactManifest {
                artifact_id: manifest.artifact_id.clone(),
                kind: manifest.kind,
                generation: manifest.generation,
                predecessor_id: manifest.predecessor_ids.first().cloned(),
                content_digest: manifest.bytes_digest,
                objective_digest: manifest.objective_class_digest,
                support_digest: admission.validated_manifest.manifest_digest,
                producer_id: manifest.producer_id.clone(),
                compatibility_digest: manifest.compatibility_digest,
                encoded_size_bytes: manifest.encoded_size_bytes,
            },
        })
        .expect("signed projection");
    let key = SigningKey::from_bytes(&[9; 32]);
    let mut signed_current_head = a::SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: withdrawals.scope_digest().expect("scope"),
        binding: digest("native-artifact-binding"),
        witness: a::RegistryHeadWitnessV1 {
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
        .publish(a::LearningArtifactPublishRequestV1 {
            operation_id,
            admission,
            payload: HEAD.to_vec(),
            signed_current_head: signed_current_head.clone(),
            expected_registry_predecessor_head: predecessor,
            now,
        })
        .expect("actual durable signed fixture publication");
    let root = f.root.path().join("artifacts");
    let snapshot = std::fs::read_dir(root.join("registries"))
        .expect("registry directory")
        .map(|entry| entry.expect("entry").path())
        .find(|path| {
            path.file_name()
                .expect("name")
                .to_string_lossy()
                .starts_with(&format!("{}-", receipt.registry_head_digest))
        })
        .expect("published snapshot");
    let payload = root.join("payloads").join(format!(
        "{}-{}.bin",
        manifest.artifact_id, manifest.bytes_digest
    ));
    Publication {
        manifest,
        snapshot,
        payload,
        current: signed_current_head,
    }
}
