//! Controlled existing-owner fixture; no deployment credentials or production claims.
use super::*;
use crate::source_fixture::Fixture;
use crate::source_fixture::NOW;
use crate::source_fixture::Q;
use crate::source_fixture::d;
use crate::source_fixture::id;
use codex_hepta_head_candidate_research::encode_head_v1;
use codex_hepta_types::*;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

pub(super) fn request(
    owner: &LearningArtifactOwnerService,
    name: &str,
    manifest: LearningArtifactManifestV2,
    payload: Vec<u8>,
) -> LearningArtifactPublishRequestV1 {
    // Public deterministic identity already used by the source-admission test realm.
    let key = SigningKey::from_bytes(&[29; 32]);
    let predecessor = owner.registry().snapshot().head_digest;
    let admission = admit_manifest_at_withdrawal_head_v3(
        owner.withdrawal_registry(),
        owner.withdrawal_registry().head_digest(),
        manifest,
        NOW,
    )
    .unwrap();
    let operation_id = id(name);
    let preview = ArtifactPublicationTransactionV1::begin(
        operation_id.clone(),
        admission.clone(),
        owner.withdrawal_registry(),
        owner.registry(),
        predecessor,
        NOW,
    )
    .unwrap();
    let mut staged = owner.registry().clone();
    staged
        .append(ArtifactEvent::Register {
            event_id: id(&format!(
                "artifact-publication:{}",
                preview.intent().intent_digest
            )),
            manifest: lineage::projection(&admission.validated_manifest),
        })
        .unwrap();
    let mut signed = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: owner.withdrawal_registry().scope_digest().unwrap(),
        binding: d("controlled.storage"),
        witness: RegistryHeadWitnessV1 {
            registry_id: id("controlled.registry"),
            generation: Generation::new(staged.records().len() as u64).unwrap(),
            head_digest: staged.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: id("controlled.signer"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: NOW,
            expires_at: 1000,
        },
        signature: [0; 64],
    };
    signed.signature = key.sign(&signed.signing_bytes()).to_bytes();
    LearningArtifactPublishRequestV1 {
        operation_id,
        admission,
        payload,
        signed_current_head: signed,
        expected_registry_predecessor_head: predecessor,
        now: NOW,
    }
}

/// Publish a distinct typed parent and admit its actual bundle BEFORE training.
/// Earlier generic fixture artifacts remain untouched and are not reinterpreted.
pub(super) fn action_fixture() -> (Fixture, CellActionHeadSpecV1) {
    let mut f = Fixture::new(/*payload_override*/ None);
    let profile = d("controlled.publication.action-input.v1");
    let generation = Generation::new(1).unwrap();
    let encoder = CellActivationIdentityEncoderV1::new(profile, generation, 5).unwrap();
    let mut weights = vec![0; 20];
    weights[0] = Q;
    weights[1] = 2 * Q;
    weights[5] = -Q;
    weights[10] = Q / 4;
    weights[11] = Q / 8;
    let bias = vec![0, 0, Q / 2, Q / 4];
    let digest = canonical_cell_head_digest_v1(
        f.head.cell_id(),
        generation,
        encoder.encoder_digest(),
        5,
        2,
        &weights,
        &bias,
        Q / 2,
    );
    let head = CellHeadV1::new(
        f.head.cell_id().clone(),
        generation,
        encoder.encoder_digest(),
        digest,
        5,
        2,
        weights,
        bias,
        Q / 2,
    )
    .unwrap();
    let native = CellHeadArtifactV1::from_head(head.clone())
        .to_bytes()
        .unwrap();
    let spec = CellActionHeadSpecV1 {
        artifact_digest: Digest32::of_bytes(&native),
        source_profile_digest: profile,
        source_input_width: 5,
        candidate_ids: vec![id("action.read"), id("action.write")],
    };
    let binding = FrozenCellActionHeadV1::from_activation_identity_bytes(&native, spec.clone())
        .unwrap()
        .binding()
        .clone();
    let payload = encode_head_v1(&head).unwrap();
    let mut manifest = f.head_manifest.manifest.clone();
    manifest.artifact_id = id("controlled.prebound.action.parent");
    manifest.bytes_digest = Digest32::of_bytes(&payload);
    manifest.encoded_size_bytes = payload.len() as u64;
    manifest.compatibility_digest = binding.binding_digest;
    manifest.normalization_digest = profile;
    manifest.provenance_mode = ProvenanceModeV1::DatasetDerived;
    manifest.source_dataset_digests = vec![d("controlled.parent.dataset")];
    let issued = request(f.service(), "publication.parent", manifest, payload.clone());
    f.service.as_mut().unwrap().publish(issued.clone()).unwrap();
    f.head_manifest = issued.admission.validated_manifest.clone();
    f.head_request = issued;
    f.head = head;
    f.payload = payload;
    let mut bundle = f.bundles.current().unwrap().clone();
    bundle.bundle_id = id("controlled.prebound.action.bundle");
    let reference = CasArtifactRefV1 {
        artifact_id: f.head_manifest.manifest.artifact_id.clone(),
        content_digest: f.head_manifest.manifest.bytes_digest,
        manifest_digest: f.head_manifest.manifest_digest,
        compatibility_digest: binding.binding_digest,
        encoded_size_bytes: f.head_manifest.manifest.encoded_size_bytes,
    };
    bundle.head.artifact = reference.clone();
    bundle.head.compatibility_digest = binding.binding_digest;
    bundle.artifact_manifest = CellArtifactManifestV1::from_entries(
        id("controlled.prebound.action.bundle-manifest"),
        vec![
            bundle.shared_base.clone(),
            bundle.adapter.artifact.clone(),
            reference,
        ],
    )
    .unwrap();
    bundle.bundle_digest = Digest32::ZERO;
    bundle.seal().unwrap();
    f.bundles = CellParameterBundleOwnerV1::new(f.scope.digest()).unwrap();
    f.bundles.append(Digest32::ZERO, bundle).unwrap();
    (f, spec)
}

pub(super) fn training_publisher(f: &mut Fixture, producer: &StableId) {
    let key = SigningKey::from_bytes(&[29; 32]);
    drop(f.service.take());
    let mut lease = f.config.writer_lease.clone();
    lease.lease_id = id("controlled.temporal.publication.writer");
    lease.producer_id = producer.clone();
    lease.signature = key.sign(&lease.signing_bytes()).to_bytes();
    f.config.writer_lease = lease;
    f.config.required_current_head = Some(f.head_request.signed_current_head.clone());
    f.service = Some(LearningArtifactOwnerService::open(f.config.clone()).unwrap());
}

pub(super) fn samples(
    source: &CellHeadV1,
    candidate: &CellHeadV1,
    profile: Digest32,
) -> Vec<ScalarCreditEvaluationSampleV1> {
    let values = [Q / 2, Q / 4, Q / 8, 0, 0];
    let batch = |head: &CellHeadV1| {
        CellActivationIdentityEncoderV1::new(profile, head.generation(), 5)
            .unwrap()
            .into_owner()
            .unwrap()
            .encode_for_cells(
                &SharedEncoderRequestV1 {
                    request_id: id("controlled.publication.evaluation"),
                    generation: head.generation(),
                    encoder_digest: head.encoder_digest(),
                    input_digest: canonical_shared_encoder_input_digest_v1(&values),
                    input_features_q24: values.to_vec(),
                },
                std::slice::from_ref(head.cell_id()),
            )
            .unwrap()
    };
    vec![ScalarCreditEvaluationSampleV1 {
        row_id: d("controlled.publication.evaluation.row"),
        source_receipt_digest: d("controlled.publication.evaluation.source"),
        baseline_features: batch(source),
        candidate_features: batch(candidate),
        targets_q24: vec![0; 3],
    }]
}

/// Copy the stopped owner bytes before the original fixture removes its directory.
pub(super) fn archive_owner(f: &Fixture, target: &std::path::Path) {
    let mut pending = vec![(f.directory.clone(), target.to_path_buf())];
    while let Some((source, target)) = pending.pop() {
        std::fs::create_dir(&target).unwrap();
        for entry in std::fs::read_dir(source).unwrap() {
            let entry = entry.unwrap();
            if entry.file_type().unwrap().is_dir() {
                pending.push((entry.path(), target.join(entry.file_name())));
            } else {
                std::fs::copy(entry.path(), target.join(entry.file_name())).unwrap();
            }
        }
    }
}
