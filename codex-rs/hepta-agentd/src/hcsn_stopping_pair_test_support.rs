//! Canonical real payloads under explicitly synthetic integration-test roles.
use super::Fixture;
use super::digest;
use super::id;
use codex_hepta_learning_artifacts as a;
use codex_hepta_neuron::HcsnLatticeStoppingHeadV1;
use codex_hepta_neuron::HcsnThreeStepStoppingHeadV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::fs::File;
use std::path::PathBuf;

pub(crate) const CANDIDATE: &[u8] =
    include_bytes!("../../hepta-neuron/fixtures/hcsn-lattice-stopping-v1.json");
pub(crate) const BASELINE: &[u8] =
    include_bytes!("../../hepta-neuron/fixtures/hcsn-three-step-stopping-v1.json");
pub(crate) struct Publication {
    pub manifest: a::LearningArtifactManifestV2,
    pub snapshot: PathBuf,
    pub payload: PathBuf,
    pub current: a::SignedCurrentArtifactHeadV1,
}
impl Publication {
    pub fn candidate_request(&self) -> crate::SharedTerminalRuntimeRequestV1 {
        crate::SharedTerminalRuntimeRequestV1::LoadLattice {
            manifest: Box::new(self.manifest.clone()),
            snapshot: File::open(&self.snapshot).expect("current registry"),
            payload: File::open(&self.payload).expect("candidate"),
        }
    }
    pub fn baseline_request(&self) -> crate::SharedTerminalRuntimeRequestV1 {
        crate::SharedTerminalRuntimeRequestV1::LoadThreeStep {
            manifest: Box::new(self.manifest.clone()),
            snapshot: File::open(&self.snapshot).expect("current registry"),
            payload: File::open(&self.payload).expect("baseline"),
        }
    }
}
pub(crate) struct Pair {
    pub candidate: Publication,
    pub baseline: Publication,
}

pub(crate) fn publish(f: &mut Fixture, candidate_bytes: &[u8]) -> Pair {
    let head =
        HcsnLatticeStoppingHeadV1::load(candidate_bytes, Digest32::of_bytes(candidate_bytes))
            .expect("actual candidate");
    let p = crate::HcsnLatticeProfileV1::native_exact(&head).expect("candidate profile");
    let c = manifest(
        "stopping-candidate-head",
        a::ArtifactKind::Model,
        candidate_bytes,
        [
            p.schema,
            p.runtime,
            p.device,
            p.objective,
            p.compatibility,
            p.normalization,
            p.authoring_code,
            p.theory,
        ],
    );
    let mut candidate = commit(f, candidate_bytes, c, 1);
    let head = HcsnThreeStepStoppingHeadV1::load(BASELINE, Digest32::of_bytes(BASELINE))
        .expect("actual baseline");
    let p = crate::HcsnThreeStepProfileV1::native_exact(&head).expect("baseline profile");
    let b = manifest(
        "stopping-baseline-head",
        a::ArtifactKind::Parameters,
        BASELINE,
        [
            p.schema,
            p.runtime,
            p.device,
            p.objective,
            p.compatibility,
            p.normalization,
            p.authoring_code,
            p.theory,
        ],
    );
    let baseline = commit(f, BASELINE, b, 2);
    candidate.snapshot = baseline.snapshot.clone();
    Pair {
        candidate,
        baseline,
    }
}
pub(crate) fn manifest(
    name: &str,
    kind: a::ArtifactKind,
    bytes: &[u8],
    profile: [Digest32; 8],
) -> a::LearningArtifactManifestV2 {
    let [
        schema,
        runtime,
        device,
        objective,
        compatibility,
        normalization,
        authoring_code,
        theory,
    ] = profile;
    let now = crate::authbus_ingress::now_ms().expect("clock");
    a::LearningArtifactManifestV2 {
        artifact_id: id(name),
        kind,
        generation: Generation::new(1).expect("generation"),
        provenance_mode: a::ProvenanceModeV1::DatasetIndependent,
        source_dataset_digests: Vec::new(),
        lineage_digests: vec![authoring_code, theory],
        predecessor_ids: Vec::new(),
        rollback_predecessor: None,
        bytes_digest: Digest32::of_bytes(bytes),
        encoded_size_bytes: bytes.len() as u64,
        training_code_digest: authoring_code,
        runtime_tuple_digest: runtime,
        device_profile_digest: device,
        objective_class_digest: objective,
        compatibility_digest: compatibility,
        schema_profile_digest: schema,
        normalization_digest: normalization,
        producer_id: id("native-cell-producer"),
        created_at: now,
        expires_at: now + 30_000,
    }
}
pub(crate) fn prepare_request(
    f: &Fixture,
    bytes: &[u8],
    manifest: a::LearningArtifactManifestV2,
    sequence: u64,
) -> a::LearningArtifactPublishRequestV1 {
    let now = manifest.created_at;
    let owner = &f.owner.as_ref().expect("unstarted owner").artifacts;
    let withdrawals = owner.withdrawal_registry();
    let registry = owner.registry().clone();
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
    let operation_id = id(&format!(
        "stopping-fixture-publication-{}",
        manifest.artifact_id
    ));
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
            generation: Generation::new(sequence).expect("generation"),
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
    a::LearningArtifactPublishRequestV1 {
        operation_id,
        admission,
        payload: bytes.to_vec(),
        signed_current_head,
        expected_registry_predecessor_head: predecessor,
        now,
    }
}

pub(crate) fn commit(
    f: &mut Fixture,
    bytes: &[u8],
    manifest: a::LearningArtifactManifestV2,
    sequence: u64,
) -> Publication {
    let request = prepare_request(f, bytes, manifest, sequence);
    let manifest = request.admission.validated_manifest.manifest.clone();
    let signed_current_head = request.signed_current_head.clone();
    let receipt = f
        .owner
        .as_mut()
        .expect("unstarted owner")
        .artifacts
        .publish(request)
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
