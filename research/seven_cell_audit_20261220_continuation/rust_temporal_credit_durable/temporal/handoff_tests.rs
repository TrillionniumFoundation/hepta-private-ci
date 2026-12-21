use std::fs;

use codex_hepta_head_candidate_research::decode_head_v1;
use codex_hepta_neuron::CellHeadTrainingErrorV1 as E;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

use crate::source_fixture::Fixture;
use crate::source_fixture::NOW;
use crate::source_fixture::Q;
use crate::source_fixture::d;
use crate::source_fixture::id;
use crate::training_fixture::Case;
use crate::*;

struct IdentityEncoder;
impl SharedEncoderDriver for IdentityEncoder {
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

fn batch(head: &CellHeadV1, features: &[i64]) -> SharedFeatureBatchV1 {
    SharedEncoderOwnerV1::new(head.encoder_digest(), head.generation(), IdentityEncoder)
        .unwrap()
        .encode_for_cells(
            &SharedEncoderRequestV1 {
                request_id: id("declared.evaluation.request"),
                generation: head.generation(),
                encoder_digest: head.encoder_digest(),
                input_digest: canonical_shared_encoder_input_digest_v1(features),
                input_features_q24: features.to_vec(),
            },
            std::slice::from_ref(head.cell_id()),
        )
        .unwrap()
}

fn samples(source: &CellHeadV1, candidate: &CellHeadV1) -> Vec<ScalarCreditEvaluationSampleV1> {
    [[Q / 2, Q / 4], [-Q / 4, Q / 2]]
        .into_iter()
        .enumerate()
        .map(|(index, values)| ScalarCreditEvaluationSampleV1 {
            row_id: d(&format!("declared.evaluation.row.{index}")),
            source_receipt_digest: d(&format!("declared.evaluation.source.{index}")),
            baseline_features: batch(source, &values),
            candidate_features: batch(candidate, &values),
            targets_q24: vec![0, 0, 0],
        })
        .collect()
}

fn binding(
    material: &FrozenScalarCreditMaterialV1,
    completion: &ScalarCreditCompletionV1,
    samples: &[ScalarCreditEvaluationSampleV1],
) -> ScalarCreditHandoffBindingV1 {
    ScalarCreditHandoffBindingV1 {
        attempt_id: material.request().proposal_id.clone(),
        material_canonical_digest: Digest32::of_bytes(&material.to_bytes().unwrap()),
        candidate_payload_digest: completion
            .candidate_payload
            .as_ref()
            .map_or(d("no-candidate"), |bytes| Digest32::of_bytes(bytes)),
        baseline_head_digest: material.source_receipt().source_head_digest,
        declared_evaluator_id: id("declared.controlled.evaluator"),
        evaluation_digest: scalar_credit_evaluation_digest_v1(samples).unwrap(),
        metric_digest: Digest32::of_bytes(SCALAR_CREDIT_EVALUATION_PROFILE_V1.as_bytes()),
    }
}

fn complete(name: &str, fixture: Fixture) -> (Case, ScalarCreditCompletionV1) {
    let case = Case::new(name, fixture);
    let mut journal = case.create();
    let mut authority = case.authority();
    authority.issue(&journal.preview(case.material.clone()).unwrap());
    let permit = journal
        .admit(case.material.clone(), &mut authority)
        .unwrap();
    let mut loaded = case.fixture.load();
    let completion = permit.run(case.fixture.owners(), &mut loaded, NOW).unwrap();
    assert_eq!(
        (
            completion.attempt.credit_calls_attempted,
            authority.consumer_entries
        ),
        (1, 1)
    );
    (case, completion)
}

#[test]
fn original_completed_candidate_converts_cold_with_exact_native_evaluation() {
    let (case, completion) = complete("handoff-candidate", Fixture::new(/*payload_override*/ None));
    case.snapshot("completed");
    let payload = completion.candidate_payload.as_ref().unwrap();
    let candidate = decode_head_v1(payload, Digest32::of_bytes(payload)).unwrap();
    let samples = samples(&case.fixture.head, &candidate);
    let binding = binding(&case.material, &completion, &samples);
    let before = (
        fs::read(case.directory.join("training")).unwrap(),
        fs::read(case.directory.join("training-witness")).unwrap(),
        fs::read(case.policy_path()).unwrap(),
    );
    let mut cold = case.cold();
    let original_status = cold.readback().unwrap();
    let handoff = cold.read_candidate_handoff(&binding, &samples).unwrap();
    fs::write(
        case.directory.join("native-head.json"),
        &handoff.native_payload,
    )
    .unwrap();
    fs::write(case.directory.join("HANDOFF_EVALUATION.json"), serde_json::to_vec_pretty(&serde_json::json!({
        "schema": "hepta.scalar-credit.handoff.qualification.v1",
        "attempt_id": handoff.owners.attempt_id.as_str(),
        "training_use_digest": handoff.training_use_digest.to_string(),
        "material_canonical_digest": handoff.material_canonical_digest.to_string(),
        "completion_canonical_digest": handoff.completion_canonical_digest.to_string(),
        "source_payload_digest": handoff.source_payload_digest.to_string(),
        "source_head_digest": handoff.source_head_digest.to_string(),
        "candidate_payload_digest": handoff.candidate_payload_digest.to_string(),
        "native_payload_digest": handoff.native_payload_digest.to_string(),
        "semantic_head_digest": handoff.semantic_head_digest.to_string(),
        "evaluation_digest": binding.evaluation_digest.to_string(),
        "declared_evaluator_id": binding.declared_evaluator_id.as_str(),
        "metric": SCALAR_CREDIT_EVALUATION_PROFILE_V1,
        "metric_digest": binding.metric_digest.to_string(),
        "baseline_squared_error_q48": handoff.evaluation.baseline_squared_error_q48,
        "candidate_squared_error_q48": handoff.evaluation.candidate_squared_error_q48,
        "baseline_maximum_absolute_error_q24": handoff.evaluation.baseline_maximum_absolute_error_q24,
        "candidate_maximum_absolute_error_q24": handoff.evaluation.candidate_maximum_absolute_error_q24,
        "rows": samples.iter().map(|sample| serde_json::json!({
            "row_id": sample.row_id.to_string(),
            "source_receipt_digest": sample.source_receipt_digest.to_string(),
            "targets_q24": &sample.targets_q24,
            "rust_outputs_baseline_then_candidate": ([(&case.fixture.head, &sample.baseline_features), (&candidate, &sample.candidate_features)].map(|(head, features)| {
                let output = head.evaluate(features).unwrap();
                serde_json::json!({
                    "action_logits_q24": output.action_logits_q24.as_ref(),
                    "value_q24": output.value_q24,
                    "uncertainty_q24": output.uncertainty_q24,
                    "abstain": output.abstain
                })
            })),
            "batches_baseline_then_candidate": ([&sample.baseline_features, &sample.candidate_features].map(|batch| serde_json::json!({
                "request_id": batch.request_id().as_str(),
                "generation": batch.generation().get(),
                "encoder_digest": batch.encoder_digest().to_string(),
                "input_digest": batch.input_digest().to_string(),
                "feature_digest": batch.feature_digest().to_string(),
                "features_q24": batch.feature_vector_q24()
            })))
        })).collect::<Vec<_>>(),
        "baseline_generation": case.fixture.head.generation().get(),
        "candidate_generation": candidate.generation().get(),
        "qualification_extra_rust_head_evaluations": 4,
        "statistical_independence_authenticated": false,
        "grants_authority": false,
        "descriptive_only": true
    })).unwrap()).unwrap();
    assert_eq!(
        cold.read_candidate_handoff(&binding, &samples).unwrap(),
        handoff
    );
    assert_eq!(cold.readback().unwrap(), original_status);
    let native = CellHeadArtifactV1::from_bytes(&handoff.native_payload).unwrap();
    assert_eq!(native.head(), &candidate);
    assert_eq!(
        native
            .head()
            .evaluate(&samples[0].candidate_features)
            .unwrap(),
        candidate.evaluate(&samples[0].candidate_features).unwrap()
    );
    assert_eq!(
        handoff.evaluation,
        ScalarCreditPairedEvaluationV1 {
            binding,
            rows: 2,
            target_values: 6,
            baseline_squared_error_q48: 2617 * (1_u128 << 38),
            candidate_squared_error_q48: 2797 * (1_u128 << 38),
            baseline_maximum_absolute_error_q24: Q as u64,
            candidate_maximum_absolute_error_q24: (9 * Q / 8) as u64,
            authority: AuthorityPosture::DENY_ALL,
        }
    );
    assert_eq!(
        (
            handoff.owners,
            handoff.candidate_payload_digest,
            handoff.semantic_head_digest
        ),
        (
            case.owners.clone(),
            Digest32::of_bytes(payload),
            candidate.head_digest()
        )
    );
    assert_eq!(
        handoff.native_payload_digest,
        Digest32::of_bytes(&handoff.native_payload)
    );
    assert_ne!(handoff.native_payload_digest, Digest32::of_bytes(payload));
    assert_eq!(
        handoff.completion_canonical_digest,
        Digest32::of_bytes(&completion.to_bytes(&case.material).unwrap())
    );
    assert_eq!(
        before,
        (
            fs::read(case.directory.join("training")).unwrap(),
            fs::read(case.directory.join("training-witness")).unwrap(),
            fs::read(case.policy_path()).unwrap(),
        )
    );
    println!(
        "HANDOFF_NATIVE_PARITY rows=2 source_sse={} candidate_sse={} original_credit_calls=1 new_credit_calls=0",
        2617 * (1_u128 << 38),
        2797 * (1_u128 << 38)
    );
}

#[test]
fn no_candidate_empty_and_admitted_history_cannot_produce_a_handoff() {
    let mut fixture = Fixture::new(/*payload_override*/ None);
    fixture.rows[0].modulator_q24 = 0;
    let (case, completion) = complete("handoff-no-update", fixture);
    let samples = samples(&case.fixture.head, &case.fixture.head);
    let binding = binding(&case.material, &completion, &samples);
    assert_eq!(completion.attempt.result, Ok(CellUpdateOutcomeV1::NoUpdate));
    assert_eq!(
        case.cold().read_candidate_handoff(&binding, &samples),
        Err(E::ContextMismatch)
    );
    let empty = Case::new("handoff-empty", Fixture::new(/*payload_override*/ None));
    let mut journal = empty.create();
    assert_eq!(
        journal.read_candidate_handoff(&binding, &samples),
        Err(E::ContextMismatch)
    );
    let mut authority = empty.authority();
    authority.issue(&journal.preview(empty.material.clone()).unwrap());
    {
        let _permit = journal.admit(empty.material, &mut authority).unwrap();
    }
    assert_eq!(
        journal.read_candidate_handoff(&binding, &samples),
        Err(E::ContextMismatch)
    );
    assert_eq!(authority.consumer_entries, 0);
}

#[test]
fn wrong_provenance_baseline_metric_and_input_pins_are_rejected() {
    let (case, completion) = complete("handoff-pins", Fixture::new(/*payload_override*/ None));
    let payload = completion.candidate_payload.as_ref().unwrap();
    let candidate = decode_head_v1(payload, Digest32::of_bytes(payload)).unwrap();
    let samples = samples(&case.fixture.head, &candidate);
    let correct = binding(&case.material, &completion, &samples);
    let mut cold = case.cold();
    let mut wrong = correct.clone();
    wrong.attempt_id = id("another.attempt");
    assert_eq!(
        cold.read_candidate_handoff(&wrong, &samples),
        Err(E::ContextMismatch)
    );
    for field in 0..5 {
        let mut wrong = correct.clone();
        *match field {
            0 => &mut wrong.material_canonical_digest,
            1 => &mut wrong.candidate_payload_digest,
            2 => &mut wrong.baseline_head_digest,
            3 => &mut wrong.evaluation_digest,
            4 => &mut wrong.metric_digest,
            _ => unreachable!(),
        } = d("wrong.binding");
        assert_eq!(
            cold.read_candidate_handoff(&wrong, &samples),
            Err(E::ContextMismatch)
        );
    }
    let mut changed = samples.clone();
    changed[0].targets_q24[0] += 1;
    assert_eq!(
        cold.read_candidate_handoff(&correct, &changed),
        Err(E::ContextMismatch)
    );
    changed = samples.clone();
    changed.reverse();
    assert_eq!(
        cold.read_candidate_handoff(&correct, &changed),
        Err(E::ContextMismatch)
    );
    assert_eq!(
        cold.read_candidate_handoff(&correct, &samples)
            .unwrap()
            .candidate_payload_digest,
        Digest32::of_bytes(payload)
    );
}

#[test]
fn real_generation_feature_and_known_source_constraints_survive_repinning() {
    let (case, completion) = complete(
        "handoff-eval-binding",
        Fixture::new(/*payload_override*/ None),
    );
    let payload = completion.candidate_payload.as_ref().unwrap();
    let candidate = decode_head_v1(payload, Digest32::of_bytes(payload)).unwrap();
    let original = samples(&case.fixture.head, &candidate);
    let mut cold = case.cold();
    let mut wrong = original.clone();
    wrong[0].candidate_features = wrong[0].baseline_features.clone();
    assert_eq!(
        cold.read_candidate_handoff(&binding(&case.material, &completion, &wrong), &wrong),
        Err(E::ContextMismatch)
    );
    wrong = original.clone();
    wrong[0].baseline_features = wrong[0].candidate_features.clone();
    assert_eq!(
        cold.read_candidate_handoff(&binding(&case.material, &completion, &wrong), &wrong),
        Err(E::ContextMismatch)
    );
    wrong = original.clone();
    wrong[0].source_receipt_digest = case.material.borrowed_inputs().rows[0].source_receipt_digest;
    assert_eq!(
        cold.read_candidate_handoff(&binding(&case.material, &completion, &wrong), &wrong),
        Err(E::ContextMismatch)
    );
    wrong = original.clone();
    wrong[0].candidate_features = batch(&candidate, &[Q / 4, Q / 4]);
    assert_eq!(
        scalar_credit_evaluation_digest_v1(&wrong),
        Err(E::InvalidInput)
    );
    wrong = original.clone();
    wrong[1].row_id = wrong[0].row_id;
    assert_eq!(
        scalar_credit_evaluation_digest_v1(&wrong),
        Err(E::InvalidInput)
    );
    wrong = original;
    wrong[0].targets_q24[0] = MAX_CELL_HEAD_Q24_V1 + 1;
    assert_eq!(
        scalar_credit_evaluation_digest_v1(&wrong),
        Err(E::InvalidInput)
    );
    assert_eq!(
        scalar_credit_evaluation_digest_v1(&[]),
        Err(E::CapacityExceeded)
    );
    assert!(
        matches!(cold.readback().unwrap(), TemporalCreditStatusV1::Completed { completion: c, .. } if *c == completion)
    );
}

#[test]
#[ignore = "requires the original retained candidate journal from the live qualification process"]
fn retained_candidate_handoff_without_training_or_authority_owners() {
    use codex_hepta_types::Generation;
    use std::fs::OpenOptions;
    use std::path::PathBuf;

    let directory = PathBuf::from(
        std::env::var_os("HEPTA_TEMPORAL_COLD_ROOT").expect("retained original root"),
    )
    .join("candidate");
    let material = FrozenScalarCreditMaterialV1::from_bytes(
        &fs::read(directory.join("frozen-material.json")).unwrap(),
    )
    .unwrap();
    let owners = TemporalCreditOwnerBindingV1 {
        training_owner_id: id("controlled.training.owner"),
        attempt_id: material.request().proposal_id.clone(),
        source_owner_id: id("controlled.rows.owner"),
        source_authorization_id: id("controlled.rows.permission"),
        update_owner_id: id("controlled.model.owner"),
        update_authorization_id: id("controlled.model.permission"),
        scope_digest: material.request().scope.digest(),
        budget: material.request().budget.clone(),
    };
    let before = (
        fs::read(directory.join("training")).unwrap(),
        fs::read(directory.join("training-witness")).unwrap(),
    );
    let file = |name: &str| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(directory.join(name))
            .unwrap()
    };
    let witness = FileAnchorWitnessStore::open(
        file("training-witness"),
        JournalScope {
            scope_digest: TemporalCreditJournalV1::<FileAnchorWitnessStore>::binding_digest(
                &owners,
            )
            .unwrap(),
            objective_digest: d("controlled.scalar-credit.durable.qualification"),
        },
        Generation::new(1).unwrap(),
        /*max_records*/ 2,
    )
    .unwrap();
    let mut cold = TemporalCreditJournalV1::open(file("training"), witness, owners).unwrap();
    let TemporalCreditStatusV1::Completed { completion, .. } = cold.readback().unwrap() else {
        panic!("original completed candidate required")
    };
    let payload = completion.candidate_payload.as_ref().unwrap();
    assert_eq!(
        payload,
        &fs::read(directory.join("completed/candidate.bin")).unwrap()
    );
    let candidate = decode_head_v1(payload, Digest32::of_bytes(payload)).unwrap();
    let input = material.borrowed_inputs();
    let source = decode_head_v1(input.source_payload, input.source_pin).unwrap();
    let samples = samples(&source, &candidate);
    let handoff = cold
        .read_candidate_handoff(&binding(&material, &completion, &samples), &samples)
        .unwrap();
    assert_eq!(
        CellHeadArtifactV1::from_bytes(&handoff.native_payload)
            .unwrap()
            .into_head(),
        candidate
    );
    assert_eq!(
        handoff.evaluation.candidate_squared_error_q48,
        2797 * (1_u128 << 38)
    );
    assert_eq!(
        before,
        (
            fs::read(directory.join("training")).unwrap(),
            fs::read(directory.join("training-witness")).unwrap(),
        )
    );
    println!(
        "COLD_ORIGINAL_HANDOFF original_candidate_bytes_preserved=true new_credit_calls=0 candidate_head_evaluations=2 baseline_head_evaluations=2"
    );
}
