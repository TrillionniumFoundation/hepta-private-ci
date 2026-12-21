// Adapted only module imports from the existing A3 real Artifact owner fixture.
//! Controlled DatasetIndependent artifacts, published by the actual file owner.
use std::fs::File;
use std::fs::{self};
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_head_candidate_research::*;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use super::*;

pub const Q: i64 = 1 << 24;
pub const NOW: u64 = 20;
static NEXT: AtomicU64 = AtomicU64::new(1);

pub fn d(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
pub fn id(value: &str) -> StableId {
    StableId::new(value).unwrap()
}
pub fn generation(n: u64) -> Generation {
    Generation::new(n).unwrap()
}

pub fn source() -> CellHeadV1 {
    let cell = id("controlled.cell");
    let encoder = d("controlled.identity.encoder.v1");
    let weights = vec![Q, 2 * Q, -Q, 0, Q / 4, Q / 8, 0, 0];
    let bias = vec![0, 0, Q / 2, Q / 4];
    let digest =
        canonical_cell_head_digest_v1(&cell, generation(1), encoder, 2, 2, &weights, &bias, Q / 2);
    CellHeadV1::new(
        cell,
        generation(1),
        encoder,
        digest,
        2,
        2,
        weights,
        bias,
        Q / 2,
    )
    .unwrap()
}

pub struct Fixture {
    pub directory: PathBuf,
    pub service: Option<LearningArtifactOwnerService>,
    pub config: LearningArtifactOwnerServiceConfigV1,
    pub head_request: LearningArtifactPublishRequestV1,
    pub head_manifest: ValidatedArtifactManifestV2,
    pub head: CellHeadV1,
    pub payload: Vec<u8>,
    pub scope: CellScopeV1,
    pub rows: Vec<ScalarCreditRowV1>,
    pub bundles: CellParameterBundleOwnerV1,
}

impl Fixture {
    pub fn new(payload_override: Option<Vec<u8>>) -> Self {
        let directory = std::env::temp_dir().join(format!(
            "hepta-source-admission-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed),
        ));
        fs::create_dir(&directory).unwrap();
        // Public deterministic test identity; never an operator/deployment key.
        let key = SigningKey::from_bytes(&[29; 32]);
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
            authority_domain_id: id("controlled.dataset.authority"),
            registry_id: id("controlled.withdrawals"),
            scope_id: id("controlled.scope"),
        });
        let scope_digest = withdrawals.scope_digest().unwrap();
        let signer = TrustedArtifactSignerV1 {
            signer_id: id("controlled.signer"),
            verifying_key: key.verifying_key().to_bytes(),
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 1,
            valid_from: 1,
            expires_at: 5000,
            revoked_at: None,
        };
        let trust = ArtifactOwnerTrustV1 {
            registry_id: id("controlled.registry"),
            withdrawal_scope_digest: scope_digest,
            minimum_registry_generation: generation(1),
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![signer.clone()],
            head_signers: vec![signer],
        };
        let mut lease = SignedArtifactWriterLeaseV1 {
            lease_id: id("controlled.lease"),
            producer_id: id("controlled.producer"),
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest: scope_digest,
            signer_id: id("controlled.signer"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            authority_epoch: 1,
            lease_generation: 1,
            issued_at: 10,
            expires_at: 1000,
            signature: [0; 64],
        };
        lease.signature = key.sign(&lease.signing_bytes()).to_bytes();
        let config = LearningArtifactOwnerServiceConfigV1 {
            root: directory.clone(),
            trust,
            writer_lease: lease,
            required_current_head: None,
            withdrawal_registry: withdrawals,
            storage_binding: d("controlled.storage"),
            now: NOW,
        };
        let mut service = LearningArtifactOwnerService::open(config.clone()).unwrap();
        let (base, _) = publish(
            &mut service,
            &key,
            "base",
            b"controlled.identity.encoder.v1".to_vec(),
            ArtifactKind::Model,
            d("controlled.base.schema"),
        );
        let (adapter, _) = publish(
            &mut service,
            &key,
            "adapter",
            b"controlled.noop.adapter.v1".to_vec(),
            ArtifactKind::Model,
            d("controlled.adapter.schema"),
        );
        let head = source();
        let payload = payload_override.unwrap_or_else(|| encode_head_v1(&head).unwrap());
        let (head_manifest, head_request) = publish(
            &mut service,
            &key,
            "head",
            payload.clone(),
            ArtifactKind::Policy,
            scalar_credit_head_schema_v1(),
        );
        // Actual immutable file readback precedes bundle composition admission.
        let _readback = load_payload(&directory, &service, &head_manifest, &payload);
        let scope = CellScopeV1 {
            agent_id: id("controlled.agent"),
            cell_id: head.cell_id().clone(),
            run_id: id("controlled.run"),
            principal_digest: d("controlled.principal"),
        };
        let shared_base = reference(&base);
        let adapter = component("adapter", &adapter);
        let head_component = component("head", &head_manifest);
        let mut bundle = CellParameterBundleV1 {
            bundle_id: id("controlled.bundle"),
            identity: CellIdentityV1 {
                cell_id: head.cell_id().clone(),
                child_id: id("controlled.child"),
                generation: generation(1),
                scope_digest: scope.digest(),
                lineage_digest: Digest32::ZERO,
            },
            parent_predecessor: None,
            shared_base: shared_base.clone(),
            adapter: adapter.clone(),
            head: head_component.clone(),
            state_schema_digest: d("controlled.state.schema"),
            optimizer_lineage_digest: d("controlled.optimizer"),
            artifact_manifest: CellArtifactManifestV1::from_entries(
                id("controlled.bundle.manifest"),
                vec![shared_base, adapter.artifact, head_component.artifact],
            )
            .unwrap(),
            rollback_target: None,
            bundle_digest: Digest32::ZERO,
        };
        bundle.seal().unwrap();
        let mut bundles = CellParameterBundleOwnerV1::new(scope.digest()).unwrap();
        let appended = bundles.append(Digest32::ZERO, bundle).unwrap();
        assert!(!appended.authority.grants_any());
        println!("BUNDLE_APPENDED {appended:?}");
        let rows = vec![ScalarCreditRowV1 {
            action_id: id("controlled.action"),
            action_sequence: 1,
            available_sequence: 2,
            source_receipt_digest: d("controlled.row.source"),
            checkpoint_digest: d("controlled.row.checkpoint"),
            feedback_receipt_digest: d("controlled.row.feedback"),
            eligibility_q24: Q,
            modulator_q24: Q,
        }];
        Self {
            directory,
            service: Some(service),
            config,
            head_request,
            head_manifest,
            head,
            payload,
            scope,
            rows,
            bundles,
        }
    }

    pub fn service(&self) -> &LearningArtifactOwnerService {
        self.service.as_ref().unwrap()
    }

    pub fn owners(&self) -> ScalarCreditSourceOwnersV1<'_> {
        ScalarCreditSourceOwnersV1 {
            bundles: &self.bundles,
            artifacts: self.service(),
            head_manifest: &self.head_manifest,
        }
    }

    pub fn operation(&self) -> ScalarCreditOperationV1<'_> {
        ScalarCreditOperationV1 {
            scope: &self.scope,
            source_frontier: d("controlled.frontier"),
            contract: TemporalCreditContractV1 {
                owner_scope_digest: self.scope.digest(),
                model_digest: self.head.head_digest(),
                generation: self.head.generation().get(),
                cutoff_sequence: 2,
                maximum_feedback_lag: 4,
                decay_q24: Q,
                trust_region: PlasticityTrustRegionV1 {
                    learning_rate_q24: Q / 4,
                    maximum_group_delta_q24: Q,
                    maximum_global_l1_q24: Q,
                },
            },
            parameter: ActionWeightV1 {
                action: 0,
                feature: 0,
            },
            rows: &self.rows,
        }
    }

    pub fn load(&self) -> RevalidatingCandidate {
        load_payload(
            &self.directory,
            self.service(),
            &self.head_manifest,
            &self.payload,
        )
    }

    pub fn reopen(&mut self) {
        drop(self.service.take());
        let mut config = self.config.clone();
        config.required_current_head = Some(self.head_request.signed_current_head.clone());
        self.service = Some(LearningArtifactOwnerService::open(config).unwrap());
        assert!(self
            .service()
            .acknowledged_publication_receipt(&self.head_request)
            .unwrap()
            .is_some());
    }

    pub fn request(
        &self,
        association: &AdmittedHeadSourceReceiptV1,
        port: &ScalarCreditUpdatePortV1<'_>,
    ) -> CellUpdateRequestV1 {
        let parameter = self.operation().parameter;
        CellUpdateRequestV1 {
            proposal_id: id("controlled.proposal"),
            scope: self.scope.clone(),
            base_bundle_digest: association.bundle_digest,
            source_frontier: self.operation().source_frontier,
            dataset_digest: port.dataset_digest(),
            dataset_bytes: port.dataset_bytes(),
            credit_profile_digest: port.credit_profile_digest(),
            trainable_mask_digest: action_mask_digest_v1(&[parameter]).unwrap(),
            trainable_parameters: vec![parameter.parameter_id().unwrap()],
            from_generation: association.generation,
            candidate_generation: association.generation.next().unwrap(),
            budget: CellUpdateBudgetV1 {
                maximum_dataset_bytes: port.dataset_bytes(),
                maximum_steps: self.rows.len() as u64,
                maximum_elapsed_micros: 10_000_000,
                maximum_working_bytes: port.working_bytes_bound(),
            },
        }
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        drop(self.service.take());
        fs::remove_dir_all(&self.directory).unwrap();
    }
}

fn reference(v: &ValidatedArtifactManifestV2) -> CasArtifactRefV1 {
    CasArtifactRefV1 {
        artifact_id: v.manifest.artifact_id.clone(),
        content_digest: v.manifest.bytes_digest,
        manifest_digest: v.manifest_digest,
        compatibility_digest: v.manifest.compatibility_digest,
        encoded_size_bytes: v.manifest.encoded_size_bytes,
    }
}
fn component(name: &str, v: &ValidatedArtifactManifestV2) -> CellComponentRefV1 {
    CellComponentRefV1 {
        component_id: id(name),
        mode: CellComponentModeV1::Reinitialized,
        artifact: reference(v),
        source_artifact_digest: None,
        compatibility_digest: v.manifest.compatibility_digest,
    }
}

fn publish(
    service: &mut LearningArtifactOwnerService,
    key: &SigningKey,
    name: &str,
    payload: Vec<u8>,
    kind: ArtifactKind,
    schema: Digest32,
) -> (
    ValidatedArtifactManifestV2,
    LearningArtifactPublishRequestV1,
) {
    let predecessor = service.registry().snapshot().head_digest;
    let admission = admit_manifest_at_withdrawal_head_v3(
        service.withdrawal_registry(),
        service.withdrawal_registry().head_digest(),
        LearningArtifactManifestV2 {
            artifact_id: id(name),
            kind,
            generation: generation(1),
            provenance_mode: ProvenanceModeV1::DatasetIndependent,
            source_dataset_digests: vec![],
            lineage_digests: vec![d("controlled.handwritten.fixture")],
            predecessor_ids: vec![],
            rollback_predecessor: None,
            bytes_digest: Digest32::of_bytes(&payload),
            encoded_size_bytes: payload.len() as u64,
            training_code_digest: d("controlled.source_fixture.rs"),
            runtime_tuple_digest: d("controlled.runtime"),
            device_profile_digest: d("controlled.cpu"),
            objective_class_digest: d("controlled.functional.test"),
            compatibility_digest: schema,
            schema_profile_digest: schema,
            normalization_digest: d("controlled.q24"),
            producer_id: id("controlled.producer"),
            created_at: 10,
            expires_at: 2000,
        },
        NOW,
    )
    .unwrap();
    let operation_id = id(&format!("publish.{name}"));
    let preview = ArtifactPublicationTransactionV1::begin(
        operation_id.clone(),
        admission.clone(),
        service.withdrawal_registry(),
        service.registry(),
        predecessor,
        NOW,
    )
    .unwrap();
    let mut staged = service.registry().clone();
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
        withdrawal_scope_digest: service.withdrawal_registry().scope_digest().unwrap(),
        binding: d("controlled.storage"),
        witness: RegistryHeadWitnessV1 {
            registry_id: id("controlled.registry"),
            generation: generation(staged.records().len() as u64),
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
    let request = LearningArtifactPublishRequestV1 {
        operation_id,
        admission,
        payload,
        signed_current_head: signed,
        expected_registry_predecessor_head: predecessor,
        now: NOW,
    };
    let receipt = service.publish(request.clone()).unwrap();
    assert!(!receipt.authority.grants_any());
    println!("ARTIFACT_PUBLISHED {name} {receipt:?}");
    assert_eq!(
        service.registry().snapshot().head_digest,
        receipt.registry_head_digest
    );
    (request.admission.validated_manifest.clone(), request)
}

struct Identity;
impl SharedEncoderDriver for Identity {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: r.request_id.clone(),
            generation: r.generation,
            encoder_digest: r.encoder_digest,
            input_digest: r.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&r.input_features_q24),
            feature_vector_q24: r.input_features_q24.clone(),
        })
    }
}
pub fn forward(head: &CellHeadV1) -> CellHeadOutputV1 {
    let features = vec![Q / 2, Q / 4];
    let r = SharedEncoderRequestV1 {
        request_id: id("controlled.forward"),
        generation: head.generation(),
        encoder_digest: head.encoder_digest(),
        input_digest: canonical_shared_encoder_input_digest_v1(&features),
        input_features_q24: features,
    };
    let batch = SharedEncoderOwnerV1::new(head.encoder_digest(), head.generation(), Identity)
        .unwrap()
        .encode_for_cells(&r, &[head.cell_id().clone()])
        .unwrap();
    head.evaluate(&batch).unwrap()
}

fn load_payload(
    directory: &std::path::Path,
    service: &LearningArtifactOwnerService,
    head_manifest: &ValidatedArtifactManifestV2,
    expected: &[u8],
) -> RevalidatingCandidate {
    let view = service.current_registry_view(NOW).unwrap();
    let receipt = view.receipt();
    let manifest = service
        .registry()
        .manifest(&head_manifest.manifest.artifact_id)
        .unwrap()
        .clone();
    let snapshot = directory.join("registries").join(format!(
        "{}-{}.snapshot",
        receipt.head_digest, receipt.file_digest
    ));
    let payload = directory.join("payloads").join(format!(
        "{}-{}.bin",
        manifest.artifact_id, manifest.content_digest
    ));
    let loaded = load_pinned_candidate(
        File::open(snapshot).unwrap(),
        File::open(payload).unwrap(),
        PinnedCandidateSpec {
            registry_receipt: receipt,
            manifest,
        },
    )
    .unwrap();
    assert_eq!(loaded.bytes(), expected);
    println!("PAYLOAD_READ_BACK {:?}", loaded.spec());
    RevalidatingCandidate::new(loaded)
}
