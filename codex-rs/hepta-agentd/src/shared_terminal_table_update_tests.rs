//! Real signed owner, resident base, re-freeze and durable publication checks.
use super::*;
use codex_hepta_bellman_operator::WorkControlV1;
use crate::ProcessMemoryRefusalV2;
use crate::SharedTerminalProcessBudgetV2;
use crate::TerminalTableUpdateCandidateV2;
use crate::TerminalTableUpdateErrorV2;
use crate::TerminalTableUpdateRequestV2;

pub(super) async fn exercise(
    fixture: &Fixture, model: &crate::SharedTerminalRuntimeModelV1,
    profile: &TerminalCellProfileV1, bindings: &[SignedDecisionReplayBindingV1],
    parent: &artifacts::LearningArtifactPublishRequestV1,
) -> Option<(Request, artifacts::ArtifactPublicationReceiptV1)> {
    let snapshot = fixture.learning.with_writer(|writer| writer.snapshot()).unwrap().unwrap();
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("native-frozen-dataset"), objective_digest: digest("native-objective"),
        inclusion_policy_digest: digest("native-qualified-terminal-episodes"),
    };
    let evidence = fixture.signing.sign(LearningEvidenceRoleV1::Evaluator,
        &dataset_freeze_signing_payload_v2(&snapshot, &plan).unwrap());
    let mut next = profile.clone();
    next.artifact_id = id("native-owner-update");
    next.generation = Generation::new(2).unwrap();
    let request = |base, role, profile| {
        let evidence = if role == LearningEvidenceRoleV1::Evaluator { evidence.clone() }
            else { fixture.signing.sign(role, &dataset_freeze_signing_payload_v2(&snapshot, &plan).unwrap()) };
        Request::TrainTerminalTableV2(Box::new(TerminalTableUpdateRequestV2 {
            base, dataset_plan: plan.clone(), dataset_evidence: Box::new(evidence),
            profile, source_bindings: bindings.to_vec(),
            control: WorkControlV1::new(60_000, 4).unwrap().0,
            process_budget: SharedTerminalProcessBudgetV2::new(u64::MAX).unwrap(),
        }))
    };
    let Reply::TerminalTableUpdateV2(attempt) = fixture.train(id("table-update-success"),
        request(model.clone(), LearningEvidenceRoleV1::Evaluator, next.clone()),
    ).await.expect("owner update dispatch") else { panic!("update reply") };
    if !cfg!(target_os = "linux") {
        assert!(matches!(attempt.outcome(), Err(TerminalTableUpdateErrorV2::Memory(ProcessMemoryRefusalV2::Unobserved))));
        assert!(attempt.fit_work().is_none());
        return None;
    }
    let proposal = attempt.outcome().expect("actual private owner update");
    assert_eq!(proposal.binding().base_artifact_id(), &profile.artifact_id);
    assert_eq!(proposal.binding().from_generation(), profile.generation);
    assert_eq!(proposal.binding().candidate_generation(), next.generation);
    assert_eq!(proposal.binding().freeze_evidence(), &evidence);
    assert_eq!(proposal.binding().full_mean_mask(),
        &[(profile.sensor_id.clone(), id("abstain")), (profile.sensor_id.clone(), id("read"))]);
    assert!(proposal.binding().changed_means().is_empty(), "same data is not improvement");
    let work = attempt.fit_work().unwrap();
    assert_eq!((work.completed_sample_units(), work.completed_cell_units()), (2, 2));
    assert_eq!(attempt.update_process_work().memory_admission(), Ok(()));
    assert_eq!(attempt.fit_process_work().unwrap().memory_admission(), Ok(()));
    let retained_work = work.clone();
    let retained_process = attempt.update_process_work().clone();
    let candidate = proposal.clone();
    let Error::TerminalTableAdmissionChangedV2(refused) =
        crate::shared_terminal_runtime::SharedTerminalRuntimeOwnerV1::admission_changed_reply(
            Reply::TerminalTableUpdateV2(attempt),
        ) else { panic!("admission refusal preserves work") };
    assert!(matches!(refused.outcome(), Err(TerminalTableUpdateErrorV2::AdmissionChanged)));
    assert_eq!(refused.fit_work(), Some(&retained_work));
    assert_eq!(refused.update_process_work(), &retained_process);
    let now = crate::authbus_ingress::now_ms().unwrap();
    let publish = publication_request(&candidate, parent, now);
    assert!(publish.admission.validated_manifest.manifest.lineage_digests.contains(&candidate.binding().digest()));
    let Reply::Publication(published) = fixture.handle.call(Request::PublishTerminalTableV2 {
        candidate: Box::new(candidate.clone()), request: Box::new(publish.clone()),
    }).await.expect("actual child publication") else { panic!("publication reply") };
    let retry_ack = published.receipt().clone();
    let root = fixture.root.path().join("artifacts");
    let registry_file = std::fs::read_dir(root.join("registries")).unwrap()
        .map(|entry| entry.unwrap().path()).find(|path| path.file_name().unwrap().to_string_lossy()
            .starts_with(&format!("{}-", published.receipt().registry_head_digest))).unwrap();
    let payload = root.join("payloads").join(format!("{}-{}.bin", candidate.artifact().artifact_id,
        Digest32::of_bytes(&encode_tabular_payload_v1(candidate.artifact()).unwrap())));
    let Reply::Loaded(child) = fixture.handle.call(Request::Load {
        publication: published, snapshot: File::open(registry_file).unwrap(), payload: File::open(payload).unwrap(),
    }).await.expect("load exact published child") else { panic!("child load") };
    let Reply::Prediction(value) = fixture.handle.call(Request::Predict {
        model: child.clone(), sensor: profile.sensor_id.clone(), action: id("read"),
    }).await.expect("child current use") else { panic!("prediction") };
    assert_eq!(value.value, FixedQ32::ONE);
    assert_eq!(value.authority, codex_hepta_types::AuthorityPosture::DENY_ALL);
    // Use a valid next-generation profile for this child; only the wrong role is changed.
    next.artifact_id = id("native-owner-update-rejected");
    next.generation = Generation::new(3).unwrap();
    let Reply::TerminalTableUpdateV2(rejected) = fixture.train(id("table-update-wrong-role"), request(
        child, LearningEvidenceRoleV1::Generator, next.clone(),
    )).await.expect("wrong-role attempt retained") else { panic!("attempt") };
    assert!(matches!(rejected.outcome(), Err(TerminalTableUpdateErrorV2::Runtime(error))
        if matches!(error.as_ref(), Error::Ledger(_))));
    assert!(rejected.fit_work().is_none());
    assert_eq!(fixture.learning.with_writer(|writer| writer.snapshot()).unwrap().unwrap(), snapshot);
    Some((Request::PublishTerminalTableV2 {
        candidate: Box::new(candidate), request: Box::new(publish),
    }, retry_ack))
}

fn publication_request(
    candidate: &TerminalTableUpdateCandidateV2,
    previous: &artifacts::LearningArtifactPublishRequestV1, now: u64,
) -> artifacts::LearningArtifactPublishRequestV1 {
    let withdrawals = artifacts::DatasetWithdrawalRegistry::new_scoped(artifacts::DatasetWithdrawalScopeV1 {
        authority_domain_id: id("native-dataset-authority"), registry_id: id("native-withdrawals"),
        scope_id: id("native-scope"),
    });
    let mut registry = artifacts::ArtifactRegistry::new();
    let register = |registry: &mut artifacts::ArtifactRegistry, operation: &codex_hepta_types::StableId,
        admission: &artifacts::WithdrawalBoundArtifactAdmissionV3| {
        let preview = artifacts::ArtifactPublicationTransactionV1::begin(
            operation.clone(), admission.clone(), &withdrawals, registry, registry.snapshot().head_digest, now,
        ).unwrap();
        let value = &admission.validated_manifest.manifest;
        registry.append(artifacts::ArtifactEvent::Register {
            event_id: id(&format!("artifact-publication:{}", preview.intent().intent_digest)),
            manifest: artifacts::ArtifactManifest {
                artifact_id: value.artifact_id.clone(), kind: value.kind, generation: value.generation,
                predecessor_id: value.predecessor_ids.first().cloned(), content_digest: value.bytes_digest,
                objective_digest: value.objective_class_digest, support_digest: admission.validated_manifest.manifest_digest,
                producer_id: value.producer_id.clone(), compatibility_digest: value.compatibility_digest,
                encoded_size_bytes: value.encoded_size_bytes,
            },
        }).unwrap();
    };
    register(&mut registry, &previous.operation_id, &previous.admission);
    assert_eq!(registry.snapshot().head_digest, previous.signed_current_head.witness.head_digest);
    let predecessor = registry.snapshot().head_digest;
    let artifact = candidate.artifact();
    let payload = encode_tabular_payload_v1(artifact).unwrap();
    let mut value = previous.admission.validated_manifest.manifest.clone();
    value.artifact_id = artifact.artifact_id.clone();
    value.generation = artifact.generation;
    value.source_dataset_digests = vec![artifact.dataset_digest];
    value.lineage_digests = vec![artifact.artifact_digest, artifact.sensor_core_digest,
        artifact.training_profile_digest, candidate.source_use_digest(), candidate.binding().digest(),
        candidate.binding().base_manifest_digest()];
    value.predecessor_ids = vec![candidate.binding().base_artifact_id().clone()];
    value.rollback_predecessor = Some(candidate.binding().base_artifact_id().clone());
    value.bytes_digest = Digest32::of_bytes(&payload);
    value.encoded_size_bytes = payload.len() as u64;
    value.created_at = now;
    value.expires_at = now + 10_000;
    let admission = artifacts::admit_manifest_at_withdrawal_head_v3(
        &withdrawals, withdrawals.head_digest(), value, now,
    ).unwrap();
    let operation_id = id("native-publish-terminal-update");
    register(&mut registry, &operation_id, &admission);
    let key = SigningKey::from_bytes(&[9; 32]);
    let mut head = previous.signed_current_head.clone();
    head.witness.generation = Generation::new(2).unwrap();
    head.witness.head_digest = registry.snapshot().head_digest;
    head.witness.predecessor_head_digest = predecessor;
    head.witness.issued_at = now;
    head.witness.expires_at = now + 10_000;
    head.signature = key.sign(&head.signing_bytes()).to_bytes();
    artifacts::LearningArtifactPublishRequestV1 {
        operation_id, admission, payload, signed_current_head: head,
        expected_registry_predecessor_head: predecessor, now,
    }
}
