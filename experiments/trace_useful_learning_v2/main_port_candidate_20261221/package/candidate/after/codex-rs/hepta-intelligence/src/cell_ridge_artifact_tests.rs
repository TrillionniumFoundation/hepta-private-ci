use super::*;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;
fn checked<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    result.unwrap_or_else(|error| panic!("fixture: {error:?}"))
}
fn id(value: &str) -> StableId {
    checked(StableId::new(value))
}
fn d(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn fitted_artifact(generation: u64) -> (CellHeadV1, CellRidgeArtifactV1) {
    fitted_artifact_with_parent_sources(generation, vec![])
}

fn fitted_artifact_with_parent_sources(
    generation: u64,
    parent_sources: Vec<Digest32>,
) -> (CellHeadV1, CellRidgeArtifactV1) {
    fitted_candidate(generation, parent_sources, |learner, update, parent| {
        checked(CellRidgeArtifactV1::from_learner(learner, update, parent))
    })
}

fn fitted_candidate<T>(
    generation: u64,
    parent_sources: Vec<Digest32>,
    build: impl FnOnce(
        &CellHeadRidgeLearnerV1<'_>,
        &CellUpdateRequestV1,
        ValidatedArtifactManifestV2,
    ) -> T,
) -> (CellHeadV1, T) {
    let mut native = crate::neuron_runtime::tests::native();
    native.generation = checked(Generation::new(generation));
    let mut runtime = crate::neuron_runtime::tests::config(&native);
    let weights = vec![0; 12];
    let bias = vec![0, 0, 0, Q / 8];
    native.model_digest = canonical_cell_head_digest_v1(
        &id("cell"),
        native.generation,
        runtime.encoder_digest,
        /*input_width*/ 3,
        /*action_width*/ 2,
        &weights,
        &bias,
        /*abstain_threshold_q24*/ Q,
    );
    runtime.head_digest = native.model_digest;
    runtime.native_config_digest = checked(native.digest());
    let prior = checked(CellHeadV1::new(
        id("cell"),
        native.generation,
        runtime.encoder_digest,
        native.model_digest,
        /*input_width*/ 3,
        /*action_width*/ 2,
        weights,
        bias,
        /*abstain_threshold_q24*/ Q,
    ));
    let contract = HeadLearningContractV1 {
        encoder_digest: prior.encoder_digest(),
        feature_schema_digest: d("features"),
        normalization_digest: runtime.normalization_digest,
        target_units_digest: d("units"),
        objective_digest: checked(ridge_objective_digest_v1(Q as u64)),
        prior_digest: checked(ridge_prior_digest_v1(&prior, &[id("a"), id("b")])),
        generation: prior.generation(),
        feature_width: 3,
        action_ids: vec![id("a"), id("b")],
    };
    let statistics = checked(HeadStatisticsV1::from_rows(
        contract,
        &[
            HeadTrainingRowV1 {
                sample_id: d("row1"),
                features_q24: vec![-Q, 0, 0],
                targets_q24: vec![0, Q],
            },
            HeadTrainingRowV1 {
                sample_id: d("row2"),
                features_q24: vec![Q, 0, 0],
                targets_q24: vec![2 * Q, 0],
            },
        ],
    ));
    let definition = CellDefinitionV1 {
        cell_id: id("cell"),
        bundle_digest: d("base bundle"),
        state_schema_digest: d("state schema"),
        runtime,
        native,
        candidates: vec![
            CellCandidateV1 {
                candidate_id: id("a"),
                activation_index: 0,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: id("b"),
                activation_index: 1,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: id("abstain"),
                activation_index: 4,
                kind: CellCandidateKindV1::Abstain,
            },
        ],
        max_input_bytes: 4096,
        max_queue_age_micros: 1000,
        max_resident_bytes: 1 << 20,
    };
    let mut learner = checked(CellHeadRidgeLearnerV1::new(
        &definition,
        &prior,
        &statistics,
        Q as u64,
    ));
    let input = learner.input_binding();
    let update = CellUpdateRequestV1 {
        proposal_id: id("successor"),
        scope: CellScopeV1 {
            agent_id: id("agent"),
            cell_id: id("cell"),
            run_id: id("run"),
            principal_digest: d("principal"),
        },
        base_bundle_digest: definition.bundle_digest,
        source_frontier: d("source frontier"),
        dataset_digest: input.dataset_digest,
        dataset_bytes: input.dataset_bytes,
        credit_profile_digest: input.credit_profile_digest,
        trainable_mask_digest: input.trainable_mask_digest,
        trainable_parameters: input.trainable_parameters.clone(),
        from_generation: prior.generation(),
        candidate_generation: checked(prior.generation().next()),
        budget: CellUpdateBudgetV1 {
            maximum_dataset_bytes: input.dataset_bytes,
            maximum_steps: 1,
            maximum_elapsed_micros: 10_000_000,
            maximum_working_bytes: input.reserved_working_bytes,
        },
    };
    let mut state = checked(CellPartitionOwnerV1::new(
        /*max_partitions*/ 1, /*max_receipts_per_partition*/ 1,
    ));
    checked(state.admit(
        update.scope.clone(),
        &definition,
        update.source_frontier,
        /*writer_epoch*/ 1,
    ));
    assert!(matches!(
        checked(propose_cell_update(
            &definition,
            &state,
            &mut learner,
            &update
        )),
        CellUpdateOutcomeV1::Candidate(_)
    ));
    let mut parent = parent_manifest(&prior);
    if !parent_sources.is_empty() {
        parent.provenance_mode = ProvenanceModeV1::DatasetDerived;
        parent.source_dataset_digests = parent_sources;
    }
    let artifact = build(
        &learner,
        &update,
        checked(validate_artifact_manifest_v2(parent, /*now*/ 20)),
    );
    (prior, artifact)
}

fn configuration(root: &std::path::Path, key: &SigningKey) -> LearningArtifactOwnerServiceConfigV1 {
    let scope = DatasetWithdrawalScopeV1 {
        authority_domain_id: id("authority"),
        registry_id: id("withdrawals"),
        scope_id: id("scope"),
    };
    let signer = TrustedArtifactSignerV1 {
        signer_id: id("signer"),
        verifying_key: key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 1,
        valid_from: 1,
        expires_at: 1000,
        revoked_at: None,
    };
    let trust = ArtifactOwnerTrustV1 {
        registry_id: id("registry"),
        withdrawal_scope_digest: scope.digest(),
        minimum_registry_generation: checked(Generation::new(/*value*/ 1)),
        genesis_predecessor_head_digest: Digest32::ZERO,
        minimum_authority_epoch: 1,
        writer_signers: vec![signer.clone()],
        head_signers: vec![signer],
    };
    let mut writer_lease = SignedArtifactWriterLeaseV1 {
        lease_id: id("lease"),
        producer_id: id("trainer"),
        registry_id: trust.registry_id.clone(),
        withdrawal_scope_digest: scope.digest(),
        signer_id: id("signer"),
        signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
        authority_epoch: 1,
        lease_generation: 1,
        issued_at: 1,
        expires_at: 1000,
        signature: [0; 64],
    };
    writer_lease.signature = key.sign(&writer_lease.signing_bytes()).to_bytes();
    LearningArtifactOwnerServiceConfigV1 {
        root: root.join("owner"),
        trust,
        writer_lease,
        required_current_head: None,
        withdrawal_registry: DatasetWithdrawalRegistry::new_scoped(scope),
        storage_binding: d("storage"),
        now: 20,
    }
}

fn parent_manifest(prior: &CellHeadV1) -> LearningArtifactManifestV2 {
    LearningArtifactManifestV2 {
        artifact_id: id("parent"),
        kind: ArtifactKind::Parameters,
        generation: prior.generation(),
        provenance_mode: ProvenanceModeV1::DatasetIndependent,
        source_dataset_digests: vec![],
        lineage_digests: vec![prior.head_digest()],
        predecessor_ids: vec![],
        rollback_predecessor: None,
        bytes_digest: prior.head_digest(),
        encoded_size_bytes: encode_cell_head_payload_v1(prior).len() as u64,
        training_code_digest: d("code"),
        runtime_tuple_digest: d("runtime"),
        device_profile_digest: d("device"),
        objective_class_digest: d("objective"),
        compatibility_digest: d("seed compatibility"),
        schema_profile_digest: d("hepta.neuron.cell-head.v1"),
        normalization_digest: d("normalization"),
        producer_id: id("trainer"),
        created_at: 1,
        expires_at: 1000,
    }
}

fn child_manifest(
    prior: &CellHeadV1,
    artifact: &CellRidgeArtifactV1,
) -> LearningArtifactManifestV2 {
    let pin = artifact.pin();
    LearningArtifactManifestV2 {
        artifact_id: pin.update.proposal_id.clone(),
        generation: pin.update.candidate_generation,
        provenance_mode: ProvenanceModeV1::DatasetDerived,
        source_dataset_digests: pin.source_dataset_digests(),
        lineage_digests: pin.lineage_digests(),
        predecessor_ids: vec![pin.parent_artifact_id.clone()],
        rollback_predecessor: Some(pin.parent_artifact_id.clone()),
        bytes_digest: pin.head_digest,
        encoded_size_bytes: artifact.payload().len() as u64,
        objective_class_digest: pin.parent_manifest.manifest.objective_class_digest,
        compatibility_digest: pin.compatibility_digest(),
        schema_profile_digest: pin.schema_profile_digest(),
        normalization_digest: pin.normalization_digest,
        ..parent_manifest(prior)
    }
}

fn request(
    owner: &LearningArtifactOwnerService,
    config: &LearningArtifactOwnerServiceConfigV1,
    key: &SigningKey,
    manifest: LearningArtifactManifestV2,
    payload: Vec<u8>,
    sequence: u64,
) -> LearningArtifactPublishRequestV1 {
    let operation_id = manifest.artifact_id.clone();
    let predecessor = owner.registry().snapshot().head_digest;
    let admission = checked(admit_manifest_at_withdrawal_head_v3(
        owner.withdrawal_registry(),
        owner.withdrawal_registry().head_digest(),
        manifest,
        /*now*/ 20,
    ));
    let preview = checked(ArtifactPublicationTransactionV1::begin(
        operation_id.clone(),
        admission.clone(),
        owner.withdrawal_registry(),
        owner.registry(),
        predecessor,
        /*now*/ 20,
    ));
    let host = checked(LearningArtifactOwnerHost::open(
        config.root.with_file_name(format!("preview-{sequence}")),
        config.trust.clone(),
        config.writer_lease.clone(),
        /*now*/ 20,
    ));
    let mut staged = owner.registry().clone();
    checked(host.stage_compatibility_registration(&preview, &mut staged, /*now*/ 20));
    let mut signed = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: config.trust.withdrawal_scope_digest,
        binding: config.storage_binding,
        witness: RegistryHeadWitnessV1 {
            registry_id: config.trust.registry_id.clone(),
            generation: checked(Generation::new(sequence)),
            head_digest: staged.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: id("signer"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: 20,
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
        now: 20,
    }
}

fn files(
    config: &LearningArtifactOwnerServiceConfigV1,
    owner: &LearningArtifactOwnerService,
    request: &LearningArtifactPublishRequestV1,
) -> (File, File) {
    let receipt = checked(owner.current_registry_view(/*now*/ 20)).receipt();
    let m = &request.admission.validated_manifest.manifest;
    (
        checked(File::open(config.root.join("registries").join(format!(
            "{}-{}.snapshot",
            receipt.head_digest, receipt.file_digest
        )))),
        checked(File::open(
            config
                .root
                .join("payloads")
                .join(format!("{}-{}.bin", m.artifact_id, m.bytes_digest)),
        )),
    )
}

#[test]
fn fitted_candidate_uses_real_owner_retry_and_cold_payload_readback() {
    assert_cold_readback_preserves_sources(vec![]);
    assert_cold_readback_preserves_sources(vec![d("ancestor dataset")]);
}

fn assert_cold_readback_preserves_sources(parent_sources: Vec<Digest32>) {
    let (prior, artifact) =
        fitted_artifact_with_parent_sources(/*generation*/ 1, parent_sources.clone());
    let directory = checked(tempfile::tempdir());
    let key = SigningKey::from_bytes(&[37; 32]);
    let mut config = configuration(directory.path(), &key);
    let mut owner = checked(LearningArtifactOwnerService::open(config.clone()));
    let parent = request(
        &owner,
        &config,
        &key,
        artifact.pin().parent_manifest.manifest.clone(),
        encode_cell_head_payload_v1(&prior),
        /*sequence*/ 1,
    );
    checked(owner.publish(parent));
    let request = request(
        &owner,
        &config,
        &key,
        child_manifest(&prior, &artifact),
        artifact.payload().to_vec(),
        /*sequence*/ 2,
    );
    let pin = artifact.pin().clone();
    let mut expected_sources = parent_sources.clone();
    expected_sources.push(pin.update.dataset_digest);
    expected_sources.sort_unstable();
    expected_sources.dedup();
    assert_eq!(
        request
            .admission
            .validated_manifest
            .manifest
            .source_dataset_digests,
        expected_sources
    );
    let expected = checked(decode_cell_head_payload_v1(
        artifact.payload(),
        pin.head_digest,
    ));
    let receipt = checked(publish_cell_ridge_artifact_v1(
        &artifact,
        &mut owner,
        request.clone(),
    ));
    assert!(!receipt.authority.grants_any());
    assert_eq!(
        checked(publish_cell_ridge_artifact_v1(
            &artifact,
            &mut owner,
            request.clone()
        )),
        receipt
    );
    // Retain immutable publication bytes for ACK retry. The new owner/consumer
    // below decodes parameters from opened files, without receiving this object.
    drop(owner);
    config.required_current_head = Some(request.signed_current_head.clone());
    let mut owner = checked(LearningArtifactOwnerService::open(config.clone()));
    let (snapshot, payload) = files(&config, &owner, &request);
    let mut loaded = checked(load_cell_ridge_artifact_v1(
        &pin, &owner, &request, snapshot, payload, /*now*/ 20,
    ));
    assert_eq!(
        checked(loaded.with_head(&owner, /*now*/ 20, Clone::clone)),
        expected
    );
    let (snapshot, payload) = files(&config, &owner, &request);
    let mut withdrawal_consumer = checked(load_cell_ridge_artifact_v1(
        &pin, &owner, &request, snapshot, payload, /*now*/ 20,
    ));
    assert!(
        loaded
            .with_head(
                &owner,
                /*now*/ 1001,
                |_| panic!("expired artifact must not run")
            )
            .is_err()
    );
    assert!(
        loaded
            .with_head(
                &owner,
                /*now*/ 20,
                |_| panic!("closed consumer must not reopen")
            )
            .is_err()
    );
    let mut wrong_pin = pin.clone();
    wrong_pin.definition_digest = d("different definition");
    let (snapshot, payload) = files(&config, &owner, &request);
    assert!(
        load_cell_ridge_artifact_v1(
            &wrong_pin, &owner, &request, snapshot, payload, /*now*/ 20
        )
        .is_err()
    );
    let mut withdrawals = owner.withdrawal_registry().clone();
    checked(
        withdrawals.append(DatasetWithdrawalNoticeV1 {
            notice_id: id("withdraw-numeric-snapshot"),
            dataset_digest: parent_sources
                .first()
                .copied()
                .unwrap_or(pin.update.dataset_digest),
            source_tombstone_digest: d("tombstone"),
            authority_id: id("authority"),
            credential_chain_digest: d("credential"),
            signing_key_digest: d("withdrawal key"),
            authority_epoch: 1,
            issued_at: 21,
        }),
    );
    // Authenticated distribution of this frontier is an embedding-host duty.
    checked(owner.install_withdrawal_frontier(withdrawals));
    assert!(matches!(
        withdrawal_consumer.with_head(&owner, /*now*/ 21, |_| {
            panic!("withdrawn snapshot must not run")
        }),
        Err(CellRidgeArtifactErrorV1::Manifest(
            ArtifactClosureError::WithdrawnDataset
        ))
    ));
    let (snapshot, payload) = files(&config, &owner, &request);
    assert!(matches!(
        load_cell_ridge_artifact_v1(&pin, &owner, &request, snapshot, payload, /*now*/ 21),
        Err(CellRidgeArtifactErrorV1::Manifest(
            ArtifactClosureError::WithdrawnDataset
        ))
    ));
    assert_eq!(
        checked(publish_cell_ridge_artifact_v1(
            &artifact,
            &mut owner,
            request.clone()
        )),
        receipt
    );
    assert_eq!(
        checked(owner.acknowledged_publication_receipt(&request)),
        Some(receipt)
    );
}

#[test]
fn prepared_owner_transaction_resumes_exact_candidate_after_restart() {
    let (prior, artifact) = fitted_artifact(/*generation*/ 1);
    let directory = checked(tempfile::tempdir());
    let key = SigningKey::from_bytes(&[40; 32]);
    let mut config = configuration(directory.path(), &key);
    let mut owner = checked(LearningArtifactOwnerService::open(config.clone()));
    let parent = request(
        &owner,
        &config,
        &key,
        parent_manifest(&prior),
        encode_cell_head_payload_v1(&prior),
        /*sequence*/ 1,
    );
    config.required_current_head = Some(parent.signed_current_head.clone());
    checked(owner.publish(parent));
    let request = request(
        &owner,
        &config,
        &key,
        child_manifest(&prior, &artifact),
        artifact.payload().to_vec(),
        /*sequence*/ 2,
    );
    let registry = owner.registry().clone();
    let withdrawals = owner.withdrawal_registry().clone();
    drop(owner);
    let host = checked(LearningArtifactOwnerHost::open(
        &config.root,
        config.trust.clone(),
        config.writer_lease.clone(),
        /*now*/ 20,
    ));
    checked(host.begin_publication(
        request.operation_id.clone(),
        request.admission.clone(),
        &withdrawals,
        &registry,
        request.expected_registry_predecessor_head,
        /*now*/ 20,
    ));
    drop(host);
    let mut owner = checked(LearningArtifactOwnerService::open(config));
    assert_eq!(owner.recovery_required(), Some(&request.operation_id));
    assert!(owner.current_registry_view(/*now*/ 20).is_err());
    assert!(checked(owner.acknowledged_publication_receipt(&request)).is_none());
    let mut changed = request.clone();
    changed.payload[0] ^= 1;
    assert!(publish_cell_ridge_artifact_v1(&artifact, &mut owner, changed).is_err());
    assert_eq!(owner.recovery_required(), Some(&request.operation_id));
    let receipt = checked(publish_cell_ridge_artifact_v1(
        &artifact,
        &mut owner,
        request.clone(),
    ));
    assert!(owner.recovery_required().is_none());
    assert_eq!(
        checked(publish_cell_ridge_artifact_v1(
            &artifact, &mut owner, request
        )),
        receipt
    );
}

#[test]
fn parent_generation_bytes_and_provenance_must_match_actual_registered_parent() {
    enum Mismatch {
        Generation,
        Payload,
        Manifest,
    }
    for mismatch in [Mismatch::Generation, Mismatch::Payload, Mismatch::Manifest] {
        let (prior, artifact) = fitted_artifact(if matches!(mismatch, Mismatch::Generation) {
            2
        } else {
            1
        });
        let directory = checked(tempfile::tempdir());
        let key = SigningKey::from_bytes(&[38; 32]);
        let config = configuration(directory.path(), &key);
        let mut owner = checked(LearningArtifactOwnerService::open(config.clone()));
        let mut manifest = parent_manifest(&prior);
        let mut payload = encode_cell_head_payload_v1(&prior);
        let expected_error = match mismatch {
            Mismatch::Generation => {
                manifest.generation = checked(Generation::new(/*value*/ 1));
                "parent bytes or generation"
            }
            Mismatch::Payload => {
                payload[0] ^= 1;
                manifest.bytes_digest = Digest32::of_bytes(&payload);
                "parent bytes or generation"
            }
            Mismatch::Manifest => {
                // The actual registered parent is data-derived. A canonical
                // but different DatasetIndependent claim cannot replace it.
                manifest.provenance_mode = ProvenanceModeV1::DatasetDerived;
                manifest.source_dataset_digests = vec![d("actual ancestor dataset")];
                "parent V2 manifest"
            }
        };
        let parent = request(
            &owner, &config, &key, manifest, payload, /*sequence*/ 1,
        );
        checked(owner.publish(parent));
        let candidate = request(
            &owner,
            &config,
            &key,
            child_manifest(&prior, &artifact),
            artifact.payload().to_vec(),
            /*sequence*/ 2,
        );
        let before = owner.registry().snapshot();
        let Err(CellRidgeArtifactErrorV1::Binding(actual)) =
            publish_cell_ridge_artifact_v1(&artifact, &mut owner, candidate)
        else {
            panic!("parent mismatch must reject without publication");
        };
        assert_eq!(actual, expected_error);
        assert_eq!(owner.registry().snapshot(), before);
    }
}

#[test]
fn successor_generation_is_checked_even_with_consistent_payload_and_manifest_hashes() {
    let (_, artifact) = fitted_artifact(/*generation*/ 1);
    let mut pin = artifact.pin().clone();
    let old = checked(decode_cell_head_payload_v1(
        artifact.payload(),
        pin.head_digest,
    ));
    let generation = checked(old.generation().next());
    let digest = canonical_cell_head_digest_v1(
        old.cell_id(),
        generation,
        old.encoder_digest(),
        old.input_width(),
        old.action_width(),
        old.weights_q24(),
        old.bias_q24(),
        old.abstain_threshold_q24(),
    );
    let changed = checked(CellHeadV1::new(
        old.cell_id().clone(),
        generation,
        old.encoder_digest(),
        digest,
        old.input_width(),
        old.action_width(),
        old.weights_q24().to_vec(),
        old.bias_q24().to_vec(),
        old.abstain_threshold_q24(),
    ));
    pin.head_digest = digest;
    let changed = CellRidgeArtifactV1 {
        pin,
        payload: encode_cell_head_payload_v1(&changed),
    };
    let (prior, _) = fitted_artifact(/*generation*/ 1);
    let directory = checked(tempfile::tempdir());
    let key = SigningKey::from_bytes(&[39; 32]);
    let config = configuration(directory.path(), &key);
    let mut owner = checked(LearningArtifactOwnerService::open(config.clone()));
    let parent = request(
        &owner,
        &config,
        &key,
        parent_manifest(&prior),
        encode_cell_head_payload_v1(&prior),
        /*sequence*/ 1,
    );
    checked(owner.publish(parent));
    let candidate = request(
        &owner,
        &config,
        &key,
        child_manifest(&prior, &changed),
        changed.payload().to_vec(),
        /*sequence*/ 2,
    );
    assert!(matches!(
        publish_cell_ridge_artifact_v1(&changed, &mut owner, candidate),
        Err(CellRidgeArtifactErrorV1::Binding(
            "candidate manifest binding"
        ))
    ));
}

#[path = "cell_ridge_artifact_v2_tests.rs"]
mod v2;
