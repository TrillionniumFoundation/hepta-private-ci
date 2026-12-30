//! Real durable publisher fixture; these test keys do not authorize a product.

use std::fs::File;

use codex_hepta_bellman_operator::TabularOperatorArtifactV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

/// Convert fixture construction failures into immediate test failures.
pub trait FixtureValue<T> {
    fn fixture(self) -> T;
}
impl<T, E: std::fmt::Debug> FixtureValue<T> for Result<T, E> {
    fn fixture(self) -> T {
        match self {
            Ok(value) => value,
            Err(error) => panic!("terminal publication fixture: {error:?}"),
        }
    }
}
impl<T> FixtureValue<T> for Option<T> {
    fn fixture(self) -> T {
        match self {
            Some(value) => value,
            None => panic!("terminal publication fixture value is absent"),
        }
    }
}

fn id(value: &str) -> StableId {
    StableId::new(value).fixture()
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub struct PublicationFixture {
    pub directory: tempfile::TempDir,
    pub config: LearningArtifactOwnerServiceConfigV1,
    key: SigningKey,
}

pub struct PublicationAttempt {
    pub operation_id: StableId,
    pub registry_generation: Generation,
    pub now: u64,
}

impl PublicationFixture {
    pub fn new(producer_id: StableId) -> Self {
        let directory = tempfile::tempdir().fixture();
        let key = SigningKey::from_bytes(&[9; 32]);
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
            authority_domain_id: id("dataset-authority"),
            registry_id: id("withdrawals"),
            scope_id: id("scope"),
        });
        let scope = withdrawals.scope_digest().fixture();
        let signer = TrustedArtifactSignerV1 {
            signer_id: id("owner-authority"),
            verifying_key: key.verifying_key().to_bytes(),
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 10,
            valid_from: 1,
            expires_at: 10_000,
            revoked_at: None,
        };
        let trust = ArtifactOwnerTrustV1 {
            registry_id: id("learning-artifacts"),
            withdrawal_scope_digest: scope,
            minimum_registry_generation: Generation::new(1).fixture(),
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![signer.clone()],
            head_signers: vec![signer],
        };
        let mut lease = SignedArtifactWriterLeaseV1 {
            lease_id: id("writer-lease"),
            producer_id,
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest: scope,
            signer_id: id("owner-authority"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            authority_epoch: 1,
            lease_generation: 1,
            issued_at: 10,
            expires_at: 1_000,
            signature: [0; 64],
        };
        lease.signature = key.sign(&lease.signing_bytes()).to_bytes();
        let config = LearningArtifactOwnerServiceConfigV1 {
            root: directory.path().to_path_buf(),
            trust,
            writer_lease: lease,
            required_current_head: None,
            withdrawal_registry: withdrawals,
            storage_binding: digest("shared-terminal-owner-binding"),
            now: 50,
        };
        Self {
            directory,
            config,
            key,
        }
    }

    pub fn request(
        &self,
        owner: &LearningArtifactOwnerService,
        artifact: &TabularOperatorArtifactV1,
        source_use_digest: Digest32,
    ) -> LearningArtifactPublishRequestV1 {
        let payload = encode_tabular_payload_v1(artifact).fixture();
        self.request_payload(
            owner,
            LearningArtifactManifestV2 {
                artifact_id: artifact.artifact_id.clone(),
                kind: ArtifactKind::Policy,
                generation: artifact.generation,
                provenance_mode: ProvenanceModeV1::DatasetDerived,
                source_dataset_digests: vec![artifact.dataset_digest],
                lineage_digests: vec![
                    artifact.artifact_digest,
                    artifact.sensor_core_digest,
                    artifact.training_profile_digest,
                    source_use_digest,
                ],
                predecessor_ids: Vec::new(),
                rollback_predecessor: None,
                bytes_digest: Digest32::of_bytes(&payload),
                encoded_size_bytes: payload.len() as u64,
                training_code_digest: digest("terminal-owner-code"),
                runtime_tuple_digest: digest("terminal-owner-runtime"),
                device_profile_digest: digest("test-host"),
                objective_class_digest: artifact.objective_digest,
                compatibility_digest: artifact.training_profile_digest,
                schema_profile_digest: digest("tabular-payload-v1"),
                normalization_digest: digest("q32-units"),
                producer_id: artifact.producer_id.clone(),
                created_at: 50,
                expires_at: 500,
            },
            payload,
        )
    }

    pub fn request_payload(
        &self,
        owner: &LearningArtifactOwnerService,
        manifest: LearningArtifactManifestV2,
        payload: Vec<u8>,
    ) -> LearningArtifactPublishRequestV1 {
        self.request_payload_at(
            owner,
            manifest,
            payload,
            PublicationAttempt {
                operation_id: id("publish-shared-terminal"),
                registry_generation: Generation::new(1).fixture(),
                now: 50,
            },
        )
    }

    pub fn request_payload_at(
        &self,
        owner: &LearningArtifactOwnerService,
        manifest: LearningArtifactManifestV2,
        payload: Vec<u8>,
        attempt: PublicationAttempt,
    ) -> LearningArtifactPublishRequestV1 {
        let admission = admit_manifest_at_withdrawal_head_v3(
            owner.withdrawal_registry(),
            owner.withdrawal_registry().head_digest(),
            manifest,
            attempt.now,
        )
        .fixture();
        let predecessor = owner.registry().snapshot().head_digest;
        let operation_id = attempt.operation_id;
        let preview = ArtifactPublicationTransactionV1::begin(
            operation_id.clone(),
            admission.clone(),
            owner.withdrawal_registry(),
            owner.registry(),
            predecessor,
            attempt.now,
        )
        .fixture();
        // Independent head authority computes the existing documented registry
        // projection. The real publisher must independently reproduce this head.
        let value = &admission.validated_manifest.manifest;
        let mut staged = owner.registry().clone();
        staged
            .append(ArtifactEvent::Register {
                event_id: id(&format!(
                    "artifact-publication:{}",
                    preview.intent().intent_digest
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
            })
            .fixture();
        let mut signed = SignedCurrentArtifactHeadV1 {
            withdrawal_scope_digest: owner.withdrawal_registry().scope_digest().fixture(),
            binding: self.config.storage_binding,
            witness: RegistryHeadWitnessV1 {
                registry_id: self.config.trust.registry_id.clone(),
                generation: attempt.registry_generation,
                head_digest: staged.snapshot().head_digest,
                predecessor_head_digest: predecessor,
                authority_epoch: 1,
                signer_id: id("owner-authority"),
                signing_key_digest: Digest32::of_bytes(&self.key.verifying_key().to_bytes()),
                issued_at: attempt.now,
                expires_at: 1_000,
            },
            signature: [0; 64],
        };
        signed.signature = self.key.sign(&signed.signing_bytes()).to_bytes();
        LearningArtifactPublishRequestV1 {
            operation_id,
            admission,
            payload,
            signed_current_head: signed,
            expected_registry_predecessor_head: predecessor,
            now: attempt.now,
        }
    }

    pub fn files(
        &self,
        owner: &LearningArtifactOwnerService,
        artifact: &TabularOperatorArtifactV1,
    ) -> (File, File) {
        self.files_for_payload(
            owner,
            &artifact.artifact_id,
            Digest32::of_bytes(&encode_tabular_payload_v1(artifact).fixture()),
        )
    }

    pub fn files_for_payload(
        &self,
        owner: &LearningArtifactOwnerService,
        artifact_id: &StableId,
        payload_digest: Digest32,
    ) -> (File, File) {
        self.files_for_payload_at(owner, artifact_id, payload_digest, /*now*/ 50)
    }

    pub fn files_for_payload_at(
        &self,
        owner: &LearningArtifactOwnerService,
        artifact_id: &StableId,
        payload_digest: Digest32,
        now: u64,
    ) -> (File, File) {
        let view = owner.current_registry_view(now).fixture();
        let receipt = view.receipt();
        let snapshot = self.directory.path().join("registries").join(format!(
            "{}-{}.snapshot",
            receipt.head_digest, receipt.file_digest
        ));
        let payload = self
            .directory
            .path()
            .join("payloads")
            .join(format!("{artifact_id}-{payload_digest}.bin"));
        (
            File::open(snapshot).fixture(),
            File::open(payload).fixture(),
        )
    }
}
