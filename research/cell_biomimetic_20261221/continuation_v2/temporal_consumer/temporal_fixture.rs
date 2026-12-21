//! Actual temporal updates and original publication; no Memory or ridge receipt.
use super::*;
use authority_fixture::ControlledQualificationAuthority;
use codex_hepta_head_candidate_research::decode_head_v1;
use codex_hepta_head_candidate_research::encode_head_v1;
use source_fixture::NOW;
use source_fixture::Q;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;

pub(super) struct TemporalCase {
    pub root: PathBuf,
    pub fixture: source_fixture::Fixture,
    pub material: FrozenScalarCreditMaterialV1,
    pub journal: TemporalCreditJournalV1<FileAnchorWitnessStore>,
    pub authority: ControlledQualificationAuthority,
    pub parent: RevalidatingCandidate,
    pub owner: LearningArtifactOwnerService,
    pub issued: LearningArtifactPublishRequestV1,
    pub model: PublishedTemporalActionHeadV1,
    pub baseline: FrozenCellActionHeadV1<CellActivationIdentityEncoderV1>,
}

fn action_parent(
    profile: &CalibratedCellActivationProfileV1,
    request: &CalibratedDecisionRequestV1,
    direction: i64,
) -> PipelineResult<(source_fixture::Fixture, CellActionHeadSpecV1)> {
    let mut f = source_fixture::Fixture::new(None);
    let generation = Generation::new(1)?;
    let encoder = profile.encoder_owner(generation)?;
    let weights = vec![0; 56];
    let bias = vec![Q / 2, 5 * Q / 8, Q / 2, Q / 4];
    let head = CellHeadV1::new(
        f.head.cell_id().clone(),
        generation,
        encoder.encoder_digest(),
        canonical_cell_head_digest_v1(
            f.head.cell_id(),
            generation,
            encoder.encoder_digest(),
            14,
            2,
            &weights,
            &bias,
            Q / 2,
        ),
        14,
        2,
        weights,
        bias,
        Q / 2,
    )?;
    let native = CellHeadArtifactV1::from_head(head.clone()).to_bytes()?;
    let spec = CellActionHeadSpecV1 {
        artifact_digest: Digest32::of_bytes(&native),
        source_profile_digest: profile.source_profile_digest(),
        source_input_width: 14,
        candidate_ids: request
            .candidates
            .iter()
            .map(|c| c.candidate_id.clone())
            .collect(),
    };
    let binding = FrozenCellActionHeadV1::from_activation_identity_bytes(&native, spec.clone())?
        .binding()
        .clone();
    let payload = encode_head_v1(&head)?;
    let mut manifest = f.head_manifest.manifest.clone();
    manifest.artifact_id = id("controlled.prebound.task.parent");
    manifest.bytes_digest = Digest32::of_bytes(&payload);
    manifest.encoded_size_bytes = payload.len() as u64;
    manifest.compatibility_digest = binding.binding_digest;
    manifest.normalization_digest = profile.source_profile_digest();
    manifest.objective_class_digest = request.objective_class_digest;
    manifest.provenance_mode = ProvenanceModeV1::DatasetDerived;
    manifest.source_dataset_digests = vec![digest("prebound-task-parent")];
    let issued =
        publication_fixture::request(f.service(), "task.parent", manifest, payload.clone());
    f.service.as_mut().unwrap().publish(issued.clone())?;
    f.head_manifest = issued.admission.validated_manifest.clone();
    f.head_request = issued;
    f.head = head;
    f.payload = payload;
    f.rows[0].modulator_q24 = direction * Q;
    let mut bundle = f.bundles.current().unwrap().clone();
    bundle.bundle_id = id("controlled.prebound.task.bundle");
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
        id("controlled.prebound.task.bundle-manifest"),
        vec![
            bundle.shared_base.clone(),
            bundle.adapter.artifact.clone(),
            reference,
        ],
    )?;
    bundle.bundle_digest = Digest32::ZERO;
    bundle.seal()?;
    f.bundles = CellParameterBundleOwnerV1::new(f.scope.digest())?;
    f.bundles.append(Digest32::ZERO, bundle)?;
    Ok((f, spec))
}

fn open_journal(
    root: &Path,
    owners: &TemporalCreditOwnerBindingV1,
    create: bool,
) -> PipelineResult<TemporalCreditJournalV1<FileAnchorWitnessStore>> {
    let witness = FileAnchorWitnessStore::open(
        file(root, "training-witness"),
        JournalScope {
            scope_digest: TemporalCreditJournalV1::<FileAnchorWitnessStore>::binding_digest(
                owners,
            )?,
            objective_digest: digest("controlled-temporal-consumer-qualification"),
        },
        Generation::new(1)?,
        2,
    )?;
    let original = file(root, "training");
    File::open(root)?.sync_all()?;
    Ok(if create {
        TemporalCreditJournalV1::create(original, witness, owners.clone())?
    } else {
        TemporalCreditJournalV1::open(original, witness, owners.clone())?
    })
}

impl TemporalCase {
    pub fn new(
        root: &Path,
        profile: &CalibratedCellActivationProfileV1,
        request: &CalibratedDecisionRequestV1,
        direction: i64,
    ) -> PipelineResult<Self> {
        private_dir(root)?;
        let (mut fixture, spec) = action_parent(profile, request, direction)?;
        let mut parent = fixture.load();
        let budget = CellUpdateBudgetV1 {
            maximum_dataset_bytes: 1_048_576,
            maximum_steps: 64,
            maximum_elapsed_micros: 10_000_000,
            maximum_working_bytes: 1_048_576,
        };
        let material = FrozenScalarCreditMaterialV1::from_current(
            fixture.owners(),
            &mut parent,
            fixture.operation(),
            id("controlled.task.update"),
            budget.clone(),
            NOW,
        )?;
        let owners = TemporalCreditOwnerBindingV1 {
            training_owner_id: id("controlled.training.owner"),
            attempt_id: material.request().proposal_id.clone(),
            source_owner_id: id("controlled.rows.owner"),
            source_authorization_id: id("controlled.rows.permission"),
            update_owner_id: id("controlled.model.owner"),
            update_authorization_id: id("controlled.model.permission"),
            scope_digest: fixture.scope.digest(),
            budget,
        };
        write_bytes(root, "material.json", &material.to_bytes()?)?;
        let mut journal = open_journal(root, &owners, true)?;
        let mut authority = ControlledQualificationAuthority::unissued(
            root.join("source-policy.json"),
            Arc::new(AtomicU64::new(NOW)),
            &owners,
            &material,
            &fixture,
        );
        authority.issue(&journal.preview(material.clone())?);
        let permit = journal.admit(material.clone(), &mut authority)?;
        permit.run(fixture.owners(), &mut parent, NOW)?;
        let TemporalCreditStatusV1::Completed { completion, .. } = journal.readback()? else {
            return Err("original temporal attempt did not complete".into());
        };
        let candidate_payload = completion
            .candidate_payload
            .as_ref()
            .ok_or("no candidate")?;
        let candidate = decode_head_v1(candidate_payload, Digest32::of_bytes(candidate_payload))?;
        write_bytes(root, "original-candidate.heptach1", candidate_payload)?;
        write_bytes(
            root,
            "original-completion.json",
            &completion.to_bytes(&material)?,
        )?;
        let values = profile.encode(request)?;
        let batch = |head: &CellHeadV1| -> PipelineResult<SharedFeatureBatchV1> {
            Ok(profile.encoder_owner(head.generation())?.encode_for_cells(
                &SharedEncoderRequestV1 {
                    request_id: id("descriptive-handoff-before-holdout"),
                    generation: head.generation(),
                    encoder_digest: head.encoder_digest(),
                    input_digest: values.input_digest(),
                    input_features_q24: values.values_q24().to_vec(),
                },
                std::slice::from_ref(head.cell_id()),
            )?)
        };
        let samples = vec![ScalarCreditEvaluationSampleV1 {
            row_id: digest("descriptive-handoff-row"),
            source_receipt_digest: digest("descriptive-handoff-source"),
            baseline_features: batch(&fixture.head)?,
            candidate_features: batch(&candidate)?,
            targets_q24: vec![0; 3],
        }];
        let handoff = ScalarCreditHandoffBindingV1 {
            attempt_id: owners.attempt_id.clone(),
            material_canonical_digest: Digest32::of_bytes(&material.to_bytes()?),
            candidate_payload_digest: Digest32::of_bytes(candidate_payload),
            baseline_head_digest: fixture.head.head_digest(),
            declared_evaluator_id: id("controlled-descriptive-handoff"),
            evaluation_digest: scalar_credit_evaluation_digest_v1(&samples)?,
            metric_digest: Digest32::of_bytes(SCALAR_CREDIT_EVALUATION_PROFILE_V1.as_bytes()),
        };
        let pins = TemporalActionPublicationPinsV1 {
            artifact_id: id("controlled.temporal.task.candidate"),
            parent_action_spec: spec.clone(),
            predecessor_closure: vec![fixture.head_manifest.clone()],
            training_code_digest: digest("actual-temporal-credit-v1"),
            runtime_tuple_digest: digest("isolated-real-agentd-qualification"),
            device_profile_digest: digest("controlled-cpu"),
        };
        let prepared = journal.prepare_action_publication(&handoff, &samples, pins.clone())?;
        publication_fixture::training_publisher(&mut fixture, &owners.training_owner_id);
        let mut owner = fixture.service.take().unwrap();
        let issued = publication_fixture::request(
            &owner,
            "temporal.task.publication",
            prepared.manifest(NOW, 900),
            prepared.payload().to_vec(),
        );
        let published = prepared.publish(
            &mut journal,
            &mut TemporalActionPublicationSourceV1 {
                bundles: &fixture.bundles,
                loaded_parent: &mut parent,
                authorization: &mut authority,
            },
            &mut owner,
            issued.clone(),
            || Ok(NOW),
        )?;
        let ack = published.publication?;
        assert_eq!(published.historical_ack?, Some(ack.clone()));
        published.source_postcheck.unwrap()?;
        published.artifact_postcheck.unwrap()?;
        drop(prepared);
        drop(journal);
        drop(owner);
        let mut config = fixture.config.clone();
        config.required_current_head = Some(issued.signed_current_head.clone());
        let owner = LearningArtifactOwnerService::open(config)?;
        assert_eq!(owner.acknowledged_publication_receipt(&issued)?, Some(ack));
        let mut journal = open_journal(root, &owners, false)?;
        let prepared = journal.prepare_action_publication(&handoff, &samples, pins)?;
        let current = owner.current_registry_view(NOW)?;
        let snapshot = File::open(fixture.directory.join("registries").join(format!(
            "{}-{}.snapshot",
            current.receipt().head_digest,
            current.receipt().file_digest
        )))?;
        let payload = File::open(fixture.directory.join("payloads").join(format!(
            "{}-{}.bin",
            issued.admission.validated_manifest.manifest.artifact_id,
            prepared.binding().spec.artifact_digest
        )))?;
        let model = prepared.load_published(
            &mut journal,
            &mut TemporalActionPublicationSourceV1 {
                bundles: &fixture.bundles,
                loaded_parent: &mut parent,
                authorization: &mut authority,
            },
            &owner,
            &issued,
            snapshot,
            payload,
            || Ok(NOW),
        )?;
        let baseline = FrozenCellActionHeadV1::from_activation_identity_bytes(
            &CellHeadArtifactV1::from_head(fixture.head.clone()).to_bytes()?,
            spec,
        )?;
        Ok(Self {
            root: root.to_path_buf(),
            fixture,
            material,
            journal,
            authority,
            parent,
            owner,
            issued,
            model,
            baseline,
        })
    }
}
