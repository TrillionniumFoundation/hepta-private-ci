use super::*;
use crate::source_fixture::Fixture;
use crate::source_fixture::NOW;
use crate::source_fixture::Q;
use crate::source_fixture::d;
use crate::source_fixture::id;
use crate::training_authority_fixture::ControlledQualificationAuthority;
use crate::training_authority_fixture::revoke;
use crate::training_fixture::Case;
use pretty_assertions::assert_eq;
use std::fs;

#[path = "publication_fixture.rs"]
mod fixture;

fn train(
    name: &str,
    fixture: Fixture,
) -> (
    Case,
    ControlledQualificationAuthority,
    TemporalCreditJournalV1<FileAnchorWitnessStore>,
) {
    let case = Case::new(name, fixture);
    let mut journal = case.create();
    let mut authority = case.authority();
    authority.issue(&journal.preview(case.material.clone()).unwrap());
    let permit = journal
        .admit(case.material.clone(), &mut authority)
        .unwrap();
    let mut loaded = case.fixture.load();
    permit.run(case.fixture.owners(), &mut loaded, NOW).unwrap();
    case.snapshot("completed");
    (case, authority, journal)
}

fn pins(case: &Case, spec: CellActionHeadSpecV1) -> TemporalActionPublicationPinsV1 {
    TemporalActionPublicationPinsV1 {
        artifact_id: id("controlled.temporal.native.candidate"),
        parent_action_spec: spec,
        predecessor_closure: vec![case.fixture.head_manifest.clone()],
        training_code_digest: d("controlled.temporal.original.training"),
        runtime_tuple_digest: d("controlled.temporal.runtime"),
        device_profile_digest: d("controlled.cpu"),
    }
}

fn prepare(
    case: &Case,
    journal: &mut TemporalCreditJournalV1<FileAnchorWitnessStore>,
    pins: TemporalActionPublicationPinsV1,
) -> Result<PreparedTemporalActionHeadPublicationV1, Error> {
    let TemporalCreditStatusV1::Completed { completion, .. } = journal.readback().unwrap() else {
        panic!("completed");
    };
    let payload = completion.candidate_payload.as_ref().unwrap();
    let candidate = decode_head_v1(payload, Digest32::of_bytes(payload)).unwrap();
    let samples = fixture::samples(
        &case.fixture.head,
        &candidate,
        pins.parent_action_spec.source_profile_digest,
    );
    let binding = ScalarCreditHandoffBindingV1 {
        attempt_id: case.owners.attempt_id.clone(),
        material_canonical_digest: Digest32::of_bytes(&case.material.to_bytes().unwrap()),
        candidate_payload_digest: Digest32::of_bytes(payload),
        baseline_head_digest: case.fixture.head.head_digest(),
        declared_evaluator_id: id("controlled.descriptive.evaluator"),
        evaluation_digest: scalar_credit_evaluation_digest_v1(&samples).unwrap(),
        metric_digest: Digest32::of_bytes(SCALAR_CREDIT_EVALUATION_PROFILE_V1.as_bytes()),
    };
    journal.prepare_action_publication(&binding, &samples, pins)
}

#[test]
fn original_temporal_candidate_is_published_and_cold_loaded_without_retraining() {
    let (f, spec) = fixture::action_fixture();
    let (mut case, mut authority, mut journal) = train("publication-candidate", f);
    let prepared = prepare(&case, &mut journal, pins(&case, spec)).unwrap();
    assert_eq!(prepared.manifest(NOW, 900).source_dataset_digests.len(), 2);
    let original = (
        fs::read(case.directory.join("training")).unwrap(),
        fs::read(case.directory.join("training-witness")).unwrap(),
    );
    let calls = authority.consumer_entries;
    fixture::training_publisher(&mut case.fixture, &case.owners.training_owner_id);
    let mut loaded = case.fixture.load();
    let mut owner = case.fixture.service.take().unwrap();
    let issued = fixture::request(
        &owner,
        "publication.candidate",
        prepared.manifest(NOW, 900),
        prepared.payload().to_vec(),
    );
    let result = prepared
        .publish(
            &mut journal,
            &mut TemporalActionPublicationSourceV1 {
                bundles: &case.fixture.bundles,
                loaded_parent: &mut loaded,
                authorization: &mut authority,
            },
            &mut owner,
            issued.clone(),
            || Ok(NOW),
        )
        .unwrap();
    assert!(result.publication_attempted);
    let receipt = result.publication.unwrap();
    assert_eq!(result.historical_ack.unwrap(), Some(receipt.clone()));
    assert!(result.source_postcheck.unwrap().is_ok());
    assert!(result.artifact_postcheck.unwrap().is_ok());
    assert_eq!(result.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(authority.consumer_entries, calls);
    drop(journal);
    drop(owner);
    let mut config = case.fixture.config.clone();
    config.required_current_head = Some(issued.signed_current_head.clone());
    let cold_owner = LearningArtifactOwnerService::open(config).unwrap();
    assert_eq!(
        cold_owner
            .acknowledged_publication_receipt(&issued)
            .unwrap(),
        Some(receipt.clone())
    );
    let current = cold_owner.current_registry_view(NOW).unwrap();
    let snapshot = fs::File::open(case.fixture.directory.join("registries").join(format!(
        "{}-{}.snapshot",
        current.receipt().head_digest,
        current.receipt().file_digest
    )))
    .unwrap();
    let payload = fs::File::open(case.fixture.directory.join("payloads").join(format!(
        "{}-{}.bin",
        issued.admission.validated_manifest.manifest.artifact_id,
        prepared.binding().spec.artifact_digest
    )))
    .unwrap();
    let loaded = load_pinned_candidate(
        snapshot,
        payload,
        PinnedCandidateSpec {
            registry_receipt: current.receipt(),
            manifest: lineage::projection(&issued.admission.validated_manifest),
        },
    )
    .unwrap();
    assert_eq!(loaded.bytes(), prepared.payload());
    let mut model = FrozenCellActionHeadV1::from_activation_identity_bytes(
        loaded.bytes(),
        prepared.binding().spec.clone(),
    )
    .unwrap();
    assert_eq!(model.binding(), prepared.binding());
    let values = vec![Q / 2, Q / 4, Q / 8, 0, 0];
    let numerical = model.execute(&CellActionHeadRequestV1 {
        request_id: id("controlled.publication.cold-readout"),
        binding_digest: prepared.binding().binding_digest,
        source_cell_id: prepared.binding().head_cell_id.clone(),
        source_evidence_digest: d("controlled.cold.input"),
        source_profile_digest: prepared.binding().spec.source_profile_digest,
        input_digest: canonical_shared_encoder_input_digest_v1(&values),
        input_q24: values,
    });
    let actual_logits = numerical.outcome.unwrap().action_logits_q24;
    assert_eq!(actual_logits.as_ref(), &[9 * Q / 8, -Q / 2]);
    assert_eq!(numerical.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        original,
        (
            fs::read(case.directory.join("training")).unwrap(),
            fs::read(case.directory.join("training-witness")).unwrap()
        )
    );
    drop(cold_owner);
    fixture::archive_owner(
        &case.fixture,
        &case.directory.join("published-artifact-owner"),
    );
    fs::write(case.directory.join("PUBLICATION_RESULT.json"), serde_json::to_vec_pretty(&serde_json::json!({
        "schema":"hepta.temporal-action-publication.qualification.v1",
        "operation_id":receipt.operation_id.as_str(), "admission_digest":receipt.admission_digest.to_string(),
        "registry_head_digest":receipt.registry_head_digest.to_string(), "witness_digest":receipt.witness_digest.to_string(),
        "state_digest":receipt.state_digest.to_string(), "acknowledged_at":receipt.acknowledged_at,
        "native_payload_digest":prepared.binding().spec.artifact_digest.to_string(),
        "head_digest":prepared.binding().head_digest.to_string(), "head_generation":prepared.binding().head_generation.get(),
        "source_input_width":prepared.binding().spec.source_input_width,
        "candidate_ids":prepared.binding().spec.candidate_ids.iter().map(codex_hepta_types::StableId::as_str).collect::<Vec<_>>(),
        "cold_action_logits_q24":actual_logits.as_ref(), "new_credit_calls":0,
        "source_postcheck":true, "artifact_postcheck":true, "selection":false, "activation":false,
        "independent_quality_qualification":false, "RSI_claim":false
    })).unwrap()).unwrap();
    println!(
        "TEMPORAL_PUBLICATION actual_writer_ack=true cold_native_bytes_equal=true new_credit_calls=0 selection=false activation=false"
    );
}

#[test]
fn source_rejection_prevents_publication_but_postcheck_failure_retains_ack() {
    let (f, spec) = fixture::action_fixture();
    let (mut case, mut authority, mut journal) = train("publication-postcheck", f);
    let prepared = prepare(&case, &mut journal, pins(&case, spec)).unwrap();
    fixture::training_publisher(&mut case.fixture, &case.owners.training_owner_id);
    let mut loaded = case.fixture.load();
    let mut owner = case.fixture.service.take().unwrap();
    let issued = fixture::request(
        &owner,
        "publication.postcheck",
        prepared.manifest(NOW, 900),
        prepared.payload().to_vec(),
    );
    let mut clocks = 0;
    let result = prepared
        .publish(
            &mut journal,
            &mut TemporalActionPublicationSourceV1 {
                bundles: &case.fixture.bundles,
                loaded_parent: &mut loaded,
                authorization: &mut authority,
            },
            &mut owner,
            issued.clone(),
            || {
                clocks += 1;
                if clocks == 3 {
                    revoke(&case.policy_path(), /*source*/ true);
                }
                Ok(NOW)
            },
        )
        .unwrap();
    assert!(result.publication_attempted);
    let ack = result.publication.unwrap();
    assert_eq!(result.historical_ack.unwrap(), Some(ack.clone()));
    let source_error = result.source_postcheck.unwrap().unwrap_err();
    assert!(result.artifact_postcheck.unwrap().is_ok());
    let records = owner.registry().records().len();
    let retry = prepared
        .publish(
            &mut journal,
            &mut TemporalActionPublicationSourceV1 {
                bundles: &case.fixture.bundles,
                loaded_parent: &mut loaded,
                authorization: &mut authority,
            },
            &mut owner,
            issued,
            || Ok(NOW),
        )
        .unwrap();
    assert!(!retry.publication_attempted);
    assert!(retry.publication.is_err());
    assert_eq!(retry.historical_ack.unwrap(), Some(ack.clone()));
    assert_eq!(owner.registry().records().len(), records);
    assert_eq!(authority.consumer_entries, 1);
    drop(owner);
    fixture::archive_owner(
        &case.fixture,
        &case.directory.join("published-artifact-owner"),
    );
    fs::write(case.directory.join("POSTCHECK_RESULT.json"), serde_json::to_vec_pretty(&serde_json::json!({
        "schema":"hepta.temporal-action-publication.postcheck.v1",
        "operation_id":ack.operation_id.as_str(), "admission_digest":ack.admission_digest.to_string(),
        "registry_head_digest":ack.registry_head_digest.to_string(), "witness_digest":ack.witness_digest.to_string(),
        "state_digest":ack.state_digest.to_string(), "acknowledged_at":ack.acknowledged_at,
        "source_postcheck_error":source_error.to_string(), "artifact_postcheck":true,
        "retry_publication_attempted":false, "historical_ack_retained":true,
        "registry_records_after_retry":records, "consumer_entries":authority.consumer_entries,
        "selection":false, "activation":false, "RSI_claim":false
    })).unwrap()).unwrap();
}

#[test]
fn original_action_contract_cannot_be_relabelled_at_publication() {
    let (f, spec) = fixture::action_fixture();
    let (case, _authority, mut journal) = train("publication-action-binding", f);
    let correct = pins(&case, spec);
    let mut changed = correct.clone();
    changed.parent_action_spec.candidate_ids.reverse();
    assert!(matches!(
        prepare(&case, &mut journal, changed),
        Err(Error::Binding(
            "prebound original HEPTACH1 action interpretation"
        ))
    ));
    let mut changed = correct.clone();
    changed.parent_action_spec.artifact_digest = d("not-original-native-parent");
    assert!(matches!(
        prepare(&case, &mut journal, changed),
        Err(Error::Head(_))
    ));
    assert!(prepare(&case, &mut journal, correct).is_ok());
}

#[test]
fn original_registry_prefix_rejects_other_storage_and_history() {
    let (f, _) = fixture::action_fixture();
    let (case, _authority, mut journal) = train("publication-original-registry", f);
    let original_material = case.material.to_bytes().unwrap();
    let original = case.material.source.registry_receipt;
    let current = case.fixture.service().current_registry_view(NOW).unwrap();
    assert!(require_original_registry_prefix(original, &current).is_ok());
    let mut other_storage = original;
    other_storage.binding = d("different.controlled.storage");
    let mut other_history = original;
    other_history.head_digest = d("different.controlled.history");
    let mut future = original;
    future.records = current.receipt().records + 1;
    let mut empty = original;
    empty.records = 0;
    for receipt in [other_storage, other_history, future, empty] {
        assert!(matches!(
            require_original_registry_prefix(receipt, &current),
            Err(Error::Binding("original registry prefix"))
        ));
    }
    // Validation never changes the original journal or its pinned receipt.
    let TemporalCreditStatusV1::Completed { admission, .. } = journal.readback().unwrap() else {
        panic!("completed");
    };
    assert_eq!(admission.material.to_bytes().unwrap(), original_material);
    assert_eq!(admission.material.source.registry_receipt, original);
}

#[test]
fn legacy_two_coordinate_completion_is_not_padded_into_action_abi() {
    let (case, _authority, mut journal) = train(
        "publication-legacy-two",
        Fixture::new(/*payload_override*/ None),
    );
    let binding = ScalarCreditHandoffBindingV1 {
        attempt_id: case.owners.attempt_id.clone(),
        material_canonical_digest: d("unused"),
        candidate_payload_digest: d("unused"),
        baseline_head_digest: d("unused"),
        declared_evaluator_id: id("controlled.evaluator"),
        evaluation_digest: d("unused"),
        metric_digest: d("unused"),
    };
    let spec = CellActionHeadSpecV1 {
        artifact_digest: d("unused"),
        source_profile_digest: d("controlled.legacy"),
        source_input_width: 2,
        candidate_ids: vec![id("action.read"), id("action.write")],
    };
    assert!(matches!(
        journal.prepare_action_publication(&binding, &[], pins(&case, spec)),
        Err(Error::Binding("action publication profile"))
    ));
}
