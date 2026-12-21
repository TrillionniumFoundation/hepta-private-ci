//! Controlled existing-owner fixture; no deployment credentials or production claims.
use super::source_fixture::d;
use super::source_fixture::id;
use super::source_fixture::Fixture;
use super::source_fixture::NOW;
use super::*;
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
            manifest: super::projection(&admission.validated_manifest),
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
