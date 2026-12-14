//! Real signed owner-store publication, selection, withdrawal and native heads.

use std::collections::BTreeMap;
use std::fs;
use std::path::PathBuf;

use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::*;

const Q: i64 = 1 << 24;

fn must<T, E: fmt::Debug>(value: Result<T, E>) -> T {
    value.unwrap_or_else(|error| panic!("fixture: {error:?}"))
}

fn id(value: &str) -> StableId {
    must(StableId::new(value))
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn key() -> SigningKey {
    SigningKey::from_bytes(&[9; 32])
}
fn selector_key() -> SigningKey {
    SigningKey::from_bytes(&[17; 32])
}

fn composite() -> CellCompositeHeadV1 {
    let generation = must(Generation::new(/*value*/ 1));
    let blocks = [(0, 16), (16, 11)]
        .into_iter()
        .map(|(first, width)| {
            let cell = id(&format!("cell:{first}"));
            let weights = vec![Q / 32; width + 2];
            let bias = (first..first + width)
                .map(|i| -((i % 16 + 1) as i64) * Q / 64)
                .chain([0, 0])
                .collect::<Vec<_>>();
            let head_digest = canonical_cell_head_digest_v1(
                &cell,
                generation,
                digest("encoder"),
                /*input_width*/ 1,
                width,
                &weights,
                &bias,
                /*abstain_threshold_q24*/ Q,
            );
            CellCompositeBlockV1 {
                contract: HeadLearningContractV1 {
                    encoder_digest: digest("encoder"),
                    feature_schema_digest: digest("schema"),
                    normalization_digest: digest("normalization"),
                    target_units_digest: digest("units"),
                    objective_digest: digest("objective"),
                    prior_digest: digest("prior"),
                    generation,
                    feature_width: 1,
                    action_ids: (first..first + width)
                        .map(|i| id(&format!("action:{i}")))
                        .collect(),
                },
                head: must(CellHeadV1::new(
                    cell,
                    generation,
                    digest("encoder"),
                    head_digest,
                    /*input_width*/ 1,
                    width,
                    weights,
                    bias,
                    /*abstain_threshold_q24*/ Q,
                )),
            }
        })
        .collect();
    must(CellCompositeHeadV1::new(
        digest("training-snapshot"),
        blocks,
    ))
}

struct Encoder;
impl SharedEncoderDriver for Encoder {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

fn batch(cells: &[&str]) -> SharedFeatureBatchV1 {
    let generation = must(Generation::new(/*value*/ 1));
    let mut owner = must(SharedEncoderOwnerV1::new(
        digest("encoder"),
        generation,
        Encoder,
    ));
    must(owner.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: id("request"),
            generation,
            encoder_digest: digest("encoder"),
            input_digest: canonical_shared_encoder_input_digest_v1(&[Q / 4]),
            input_features_q24: vec![Q / 4],
        },
        &cells.iter().map(|cell| id(cell)).collect::<Vec<_>>(),
    ))
}

struct Fixture {
    directory: TempDir,
    config: LearningArtifactOwnerServiceConfigV1,
    owner: LearningArtifactOwnerService,
    verifier: ArtifactSelectionVerifierV1,
    manifest: LearningArtifactManifestV2,
    payload: Vec<u8>,
    selection: SignedArtifactSelectionV1,
}

impl Fixture {
    fn new() -> Self {
        let directory = must(tempfile::tempdir());
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
            authority_domain_id: id("dataset-owner"),
            registry_id: id("withdrawals"),
            scope_id: id("scope"),
        });
        let scope = withdrawals
            .scope_digest()
            .unwrap_or_else(|| panic!("missing fixture value"));
        let signer = TrustedArtifactSignerV1 {
            signer_id: id("owner"),
            verifying_key: key().verifying_key().to_bytes(),
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 1,
            valid_from: 1,
            expires_at: 1_000,
            revoked_at: Some(60),
        };
        let trust = ArtifactOwnerTrustV1 {
            registry_id: id("artifacts"),
            withdrawal_scope_digest: scope,
            minimum_registry_generation: must(Generation::new(/*value*/ 1)),
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![signer.clone()],
            head_signers: vec![signer],
        };
        let mut lease = SignedArtifactWriterLeaseV1 {
            lease_id: id("lease"),
            producer_id: id("trainer"),
            registry_id: id("artifacts"),
            withdrawal_scope_digest: scope,
            signer_id: id("owner"),
            signing_key_digest: Digest32::of_bytes(&key().verifying_key().to_bytes()),
            authority_epoch: 1,
            lease_generation: 1,
            issued_at: 10,
            expires_at: 1_000,
            signature: [0; 64],
        };
        lease.signature = key().sign(&lease.signing_bytes()).to_bytes();
        let config = LearningArtifactOwnerServiceConfigV1 {
            root: directory.path().to_owned(),
            trust,
            writer_lease: lease,
            required_current_head: None,
            withdrawal_registry: withdrawals,
            storage_binding: digest("storage"),
            now: 20,
        };
        let mut owner = must(LearningArtifactOwnerService::open(config.clone()));
        let model = composite();
        let payload = must(model.to_artifact());
        let manifest = LearningArtifactManifestV2 {
            artifact_id: id("composite"),
            kind: ArtifactKind::Parameters,
            generation: must(Generation::new(/*value*/ 1)),
            provenance_mode: ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: vec![digest("dataset")],
            lineage_digests: vec![model.snapshot_digest()],
            predecessor_ids: vec![],
            rollback_predecessor: None,
            bytes_digest: Digest32::of_bytes(&payload),
            encoded_size_bytes: payload.len() as u64,
            training_code_digest: digest("code"),
            runtime_tuple_digest: model.definition_digest(),
            device_profile_digest: digest("device"),
            objective_class_digest: digest("objective"),
            compatibility_digest: digest("compatibility"),
            schema_profile_digest: digest("schema"),
            normalization_digest: digest("normalization"),
            producer_id: id("trainer"),
            created_at: 10,
            expires_at: 1_000,
        };
        publish(&mut owner, &manifest, &payload, /*generation*/ 1);
        let selection = signed_selection(&owner, &manifest.artifact_id);
        let verifier = selection_verifier(&config.trust, /*revoked_at*/ None);
        Self {
            directory,
            config,
            owner,
            verifier,
            manifest,
            payload,
            selection,
        }
    }

    fn load(&self) -> Result<SelectedCellCompositeV1, CellCompositeCurrentErrorV1> {
        let receipt = must(self.owner.current_registry_view(/*now*/ 20)).receipt();
        let snapshot = self.directory.path().join("registries").join(format!(
            "{}-{}.snapshot",
            receipt.head_digest, receipt.file_digest
        ));
        let payload = self.directory.path().join("payloads").join(format!(
            "{}-{}.bin",
            self.manifest.artifact_id, self.manifest.bytes_digest
        ));
        SelectedCellCompositeV1::load(
            &self.owner,
            &self.verifier,
            CellCompositeLoadRequestV1 {
                manifest: self.manifest.clone(),
                selection: self.selection.clone(),
                registry_file: must(File::open(snapshot)),
                payload_file: must(File::open(payload)),
            },
            /*now*/ 20,
        )
    }

    fn files(&self) -> BTreeMap<PathBuf, Vec<u8>> {
        let mut files = BTreeMap::new();
        for category in [
            "transactions",
            "payloads",
            "registries",
            "witnesses",
            "heads",
        ] {
            for entry in must(fs::read_dir(self.directory.path().join(category))) {
                let path = must(entry).path();
                files.insert(path.clone(), must(fs::read(path)));
            }
        }
        files
    }
}

fn publish(
    owner: &mut LearningArtifactOwnerService,
    manifest: &LearningArtifactManifestV2,
    payload: &[u8],
    generation: u64,
) -> SignedCurrentArtifactHeadV1 {
    let predecessor = owner.registry().snapshot().head_digest;
    let operation = id(&format!("publish:{}", manifest.artifact_id));
    let admission = must(admit_manifest_at_withdrawal_head_v3(
        owner.withdrawal_registry(),
        owner.withdrawal_registry().head_digest(),
        manifest.clone(),
        /*now*/ 20,
    ));
    let preview = must(ArtifactPublicationTransactionV1::begin(
        operation.clone(),
        admission.clone(),
        owner.withdrawal_registry(),
        owner.registry(),
        predecessor,
        /*now*/ 20,
    ));
    let mut staged = owner.registry().clone();
    must(staged.append(ArtifactEvent::Register {
        event_id: id(&format!(
            "artifact-publication:{}",
            preview.intent().intent_digest
        )),
        manifest: ArtifactManifest {
            artifact_id: manifest.artifact_id.clone(),
            kind: manifest.kind,
            generation: manifest.generation,
            predecessor_id: None,
            content_digest: manifest.bytes_digest,
            objective_digest: manifest.objective_class_digest,
            support_digest: admission.validated_manifest.manifest_digest,
            producer_id: manifest.producer_id.clone(),
            compatibility_digest: manifest.compatibility_digest,
            encoded_size_bytes: manifest.encoded_size_bytes,
        },
    }));
    let mut head = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: owner
            .withdrawal_registry()
            .scope_digest()
            .unwrap_or_else(|| panic!("missing fixture value")),
        binding: digest("storage"),
        witness: RegistryHeadWitnessV1 {
            registry_id: id("artifacts"),
            generation: must(Generation::new(generation)),
            head_digest: staged.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: id("owner"),
            signing_key_digest: Digest32::of_bytes(&key().verifying_key().to_bytes()),
            issued_at: 20,
            expires_at: 1_000,
        },
        signature: [0; 64],
    };
    head.signature = key().sign(&head.signing_bytes()).to_bytes();
    must(owner.publish(LearningArtifactPublishRequestV1 {
        operation_id: operation,
        admission,
        payload: payload.to_vec(),
        signed_current_head: head.clone(),
        expected_registry_predecessor_head: predecessor,
        now: 20,
    }));
    head
}

fn selection_verifier(
    trust: &ArtifactOwnerTrustV1,
    revoked_at: Option<u64>,
) -> ArtifactSelectionVerifierV1 {
    must(ArtifactSelectionVerifierV1::new(
        ArtifactSelectionTrustV1 {
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest: trust.withdrawal_scope_digest,
            minimum_authority_epoch: 1,
            selectors: vec![TrustedArtifactSelectorV1 {
                selector_id: id("selector"),
                verifying_key: selector_key().verifying_key().to_bytes(),
                minimum_authority_epoch: 1,
                maximum_authority_epoch: 1,
                valid_from: 1,
                expires_at: 1_000,
                revoked_at,
            }],
        },
        trust,
    ))
}

fn signed_selection(
    owner: &LearningArtifactOwnerService,
    artifact: &StableId,
) -> SignedArtifactSelectionV1 {
    let view = must(owner.current_registry_view(/*now*/ 20));
    let manifest = owner
        .registry()
        .manifest(artifact)
        .unwrap_or_else(|| panic!("published manifest"));
    let mut selected = SignedArtifactSelectionV1 {
        selection_id: id(&format!("selection:{artifact}")),
        artifact_id: artifact.clone(),
        registry_id: id("artifacts"),
        withdrawal_scope_digest: owner
            .withdrawal_registry()
            .scope_digest()
            .unwrap_or_else(|| panic!("missing fixture value")),
        registry_head_digest: view.receipt().head_digest,
        current_witness_digest: view.witness_digest(),
        current_trust_digest: view.trust_digest(),
        artifact_kind: manifest.kind,
        artifact_generation: manifest.generation,
        predecessor_id: manifest.predecessor_id.clone(),
        content_digest: manifest.content_digest,
        objective_digest: manifest.objective_digest,
        support_digest: manifest.support_digest,
        compatibility_digest: manifest.compatibility_digest,
        encoded_size_bytes: manifest.encoded_size_bytes,
        selector_id: id("selector"),
        selector_credential_digest: digest("selector-credential"),
        signing_key_digest: Digest32::of_bytes(&selector_key().verifying_key().to_bytes()),
        authority_epoch: 1,
        issued_at: 20,
        expires_at: 80,
        signature: [0; 64],
    };
    selected.signature = selector_key().sign(&selected.signing_bytes()).to_bytes();
    selected
}

#[test]
fn real_owner_selected_27_actions_replay_exactly_without_mutating_storage() {
    let fixture = Fixture::new();
    let mut consumer = must(fixture.load());
    let before = fixture.files();
    let input = batch(&["cell:0", "cell:16"]);
    let first = must(consumer.evaluate_current(&fixture.owner, &fixture.verifier, &input, || 25));
    let second = must(consumer.evaluate_current(&fixture.owner, &fixture.verifier, &input, || 25));
    assert_eq!(first, second);
    assert_eq!(first.output(), &must(composite().evaluate(&input)));
    assert_eq!(
        (
            first.output().action_logits_q24().len(),
            first.winner_action_id()
        ),
        (27, &id("action:0"))
    );
    assert_eq!(fixture.files(), before);
}

#[test]
fn later_block_failure_or_substituted_provenance_returns_no_receipt() {
    let mut fixture = Fixture::new();
    let mut consumer = must(fixture.load());
    let before = fixture.files();
    assert!(matches!(
        consumer.evaluate_current(
            &fixture.owner,
            &fixture.verifier,
            &batch(&["cell:0"]),
            || 25
        ),
        Err(CellCompositeCurrentErrorV1::Composite(
            CellCompositeErrorV1::Head { block: 1, .. }
        ))
    ));
    assert!(matches!(
        consumer.evaluate_current(
            &fixture.owner,
            &fixture.verifier,
            &batch(&["cell:0", "cell:16"]),
            || 25
        ),
        Err(CellCompositeCurrentErrorV1::Unavailable)
    ));
    fixture.manifest.source_dataset_digests = vec![digest("substituted-dataset")];
    assert!(matches!(
        fixture.load(),
        Err(CellCompositeCurrentErrorV1::Binding)
    ));
    assert_eq!(fixture.files(), before);
}

#[test]
fn current_withdrawal_frontier_blocks_a_still_registry_eligible_artifact() {
    let mut fixture = Fixture::new();
    let mut consumer = must(fixture.load());
    let mut next = fixture.owner.withdrawal_registry().clone();
    must(next.append(DatasetWithdrawalNoticeV1 {
        notice_id: id("withdrawal"),
        dataset_digest: digest("dataset"),
        source_tombstone_digest: digest("tombstone"),
        authority_id: id("dataset-owner"),
        credential_chain_digest: digest("credential"),
        signing_key_digest: digest("withdrawal-key"),
        authority_epoch: 1,
        issued_at: 21,
    }));
    must(fixture.owner.install_withdrawal_frontier(next));
    assert!(
        fixture
            .owner
            .registry()
            .is_eligible(&fixture.manifest.artifact_id)
    );
    assert!(matches!(
        consumer.evaluate_current(
            &fixture.owner,
            &fixture.verifier,
            &batch(&["cell:0", "cell:16"]),
            || 25
        ),
        Err(CellCompositeCurrentErrorV1::Manifest(
            ArtifactClosureError::WithdrawnDataset
        ))
    ));
}

#[test]
fn revocation_expiry_after_io_and_clock_rollback_close_the_cache() {
    let input = batch(&["cell:0", "cell:16"]);
    let fixture = Fixture::new();
    let mut consumer = must(fixture.load());
    let revoked = selection_verifier(&fixture.config.trust, /*revoked_at*/ Some(30));
    assert!(matches!(
        consumer.evaluate_current(&fixture.owner, &revoked, &input, || 30),
        Err(CellCompositeCurrentErrorV1::Selection(
            ArtifactSelectionError::SelectorRevoked
        ))
    ));
    let mut consumer = must(fixture.load());
    let mut times = [25, 25, 60].into_iter();
    assert!(matches!(
        consumer.evaluate_current(&fixture.owner, &fixture.verifier, &input, || times
            .next()
            .unwrap_or_else(|| panic!("missing fixture value"))),
        Err(CellCompositeCurrentErrorV1::Owner(
            LearningArtifactOwnerServiceError::Host(ArtifactOwnerHostError::SignerRevoked)
        ))
    ));
    let mut consumer = must(fixture.load());
    let mut times = [25, 24].into_iter();
    assert!(matches!(
        consumer.evaluate_current(&fixture.owner, &fixture.verifier, &input, || times
            .next()
            .unwrap_or_else(|| panic!("missing fixture value"))),
        Err(CellCompositeCurrentErrorV1::ClockRollback)
    ));
    let mut expiring = Fixture::new();
    expiring.selection.expires_at = 30;
    expiring.selection.signature = selector_key()
        .sign(&expiring.selection.signing_bytes())
        .to_bytes();
    let mut consumer = must(expiring.load());
    let mut times = [25, 25, 31].into_iter();
    assert!(matches!(
        consumer.evaluate_current(&expiring.owner, &expiring.verifier, &input, || times
            .next()
            .unwrap_or_else(|| panic!("missing fixture value"))),
        Err(CellCompositeCurrentErrorV1::Selection(
            ArtifactSelectionError::SelectionContext
        ))
    ));
}

#[test]
fn advanced_current_and_removed_signed_head_never_revive_a_cached_selection() {
    let mut fixture = Fixture::new();
    let input = batch(&["cell:0", "cell:16"]);
    let mut old = must(fixture.load());
    fixture.manifest.artifact_id = id("composite-next");
    let head = publish(
        &mut fixture.owner,
        &fixture.manifest,
        &fixture.payload,
        /*generation*/ 2,
    );
    assert!(matches!(
        old.evaluate_current(&fixture.owner, &fixture.verifier, &input, || 25),
        Err(CellCompositeCurrentErrorV1::Selection(
            ArtifactSelectionError::CurrentHeadMismatch
        ))
    ));
    fixture.selection = signed_selection(&fixture.owner, &fixture.manifest.artifact_id);
    let mut current = must(fixture.load());
    let head_path = fixture.directory.path().join("heads").join(format!(
        "{}-{}.head",
        head.witness.generation.get(),
        Digest32::of_bytes(&head.signing_bytes())
    ));
    must(fs::remove_file(head_path));
    assert!(matches!(
        current.evaluate_current(&fixture.owner, &fixture.verifier, &input, || 25),
        Err(CellCompositeCurrentErrorV1::Owner(
            LearningArtifactOwnerServiceError::Host(ArtifactOwnerHostError::CurrentHeadConflict)
        ))
    ));
    assert!(matches!(
        ArtifactOwnerCurrentReaderV1::open_existing(
            fixture.directory.path(),
            fixture.config.trust.clone(),
            head,
            /*now*/ 25
        ),
        Err(ArtifactOwnerHostError::CurrentHeadRollback)
    ));
    assert!(matches!(
        old.evaluate_current(&fixture.owner, &fixture.verifier, &input, || 25),
        Err(CellCompositeCurrentErrorV1::Unavailable)
    ));
}
