use super::*;
use crate::source_fixture::*;
use codex_hepta_head_candidate_research::*;
use codex_hepta_neuron::*;
use pretty_assertions::assert_eq;

fn actual_record(f: &Fixture) -> (FrozenScalarCreditMaterialV1, ScalarCreditCompletionV1) {
    let mut loaded = f.load();
    let material = FrozenScalarCreditMaterialV1::from_current(
        f.owners(),
        &mut loaded,
        f.operation(),
        id("controlled.completion"),
        CellUpdateBudgetV1 {
            maximum_dataset_bytes: 1_048_576,
            maximum_steps: 64,
            maximum_elapsed_micros: 10_000_000,
            maximum_working_bytes: 1_048_576,
        },
        NOW,
    )
    .unwrap();
    let mut port = ScalarCreditUpdatePortV1::new(material.borrowed_inputs()).unwrap();
    let result = port.propose(material.request());
    let completion = ScalarCreditCompletionV1 {
        attempt: port.attempt().unwrap().clone(),
        candidate_payload: port.candidate().map(|c| c.payload().to_vec()),
    };
    assert_eq!(completion.attempt.result, result);
    assert_eq!(completion.attempt.credit_calls_attempted, 1);
    let bytes = completion.to_bytes(&material).unwrap();
    let cold = ScalarCreditCompletionV1::from_bytes(&bytes, &material).unwrap();
    assert_eq!(cold, completion);
    assert_eq!(cold.to_bytes(&material).unwrap(), bytes);
    // The source port still holds exactly one original attempt.
    assert_eq!(port.attempt(), Some(&completion.attempt));
    println!(
        "COMPLETION_ROUND_TRIP bytes={} original_credit_calls={} result={:?}",
        bytes.len(),
        completion.attempt.credit_calls_attempted,
        completion.attempt.result
    );
    (material, cold)
}
#[test]
fn actual_candidate_record_round_trips_without_recomputing_credit() {
    let (material, record) = actual_record(&Fixture::new(None));
    let candidate = match &record.attempt.result {
        Ok(CellUpdateOutcomeV1::Candidate(c)) => c,
        value => panic!("expected actual candidate, got {value:?}"),
    };
    let decoded = decode_head_v1(
        record.candidate_payload.as_ref().unwrap(),
        candidate.candidate_artifact_digest,
    )
    .unwrap();
    assert_eq!(
        decoded.generation(),
        material.request().candidate_generation
    );
    assert_eq!(decoded.weights_q24()[0], Q + Q / 4);
    let mut changed = record.clone();
    changed.attempt.credit_calls_attempted = 0;
    assert!(changed.to_bytes(&material).is_err());
    let mut inconsistent_deadline = record.clone();
    inconsistent_deadline.attempt.result = Err(CellExecutionError::DeadlineExceeded);
    inconsistent_deadline.attempt.elapsed_nanos = 0;
    inconsistent_deadline.candidate_payload = None;
    assert!(inconsistent_deadline.to_bytes(&material).is_err());
}
#[test]
fn actual_no_update_record_retains_zero_delta_and_one_call() {
    let mut f = Fixture::new(None);
    f.rows[0].modulator_q24 = 0;
    let (_, record) = actual_record(&f);
    assert_eq!(record.attempt.result, Ok(CellUpdateOutcomeV1::NoUpdate));
    assert!(record.candidate_payload.is_none());
}
#[test]
fn actual_credit_error_retains_its_original_error_and_one_call() {
    let mut f = Fixture::new(None);
    f.rows[0].available_sequence = 3;
    let (_, record) = actual_record(&f);
    assert_eq!(
        record.attempt.credit_error,
        Some(TemporalCreditError::FutureFeedback)
    );
    assert_eq!(record.attempt.result, Err(CellExecutionError::InvalidInput));
    assert!(record.candidate_payload.is_none());
}
#[test]
fn actual_head_range_error_retains_credit_and_adapter_error() {
    let original = source();
    let mut weights = original.weights_q24().to_vec();
    weights[0] = 8 * Q;
    let digest = canonical_cell_head_digest_v1(
        original.cell_id(),
        original.generation(),
        original.encoder_digest(),
        original.input_width(),
        original.action_width(),
        &weights,
        original.bias_q24(),
        original.abstain_threshold_q24(),
    );
    let head = CellHeadV1::new(
        original.cell_id().clone(),
        original.generation(),
        original.encoder_digest(),
        digest,
        original.input_width(),
        original.action_width(),
        weights,
        original.bias_q24().to_vec(),
        original.abstain_threshold_q24(),
    )
    .unwrap();
    let mut f = Fixture::new(Some(encode_head_v1(&head).unwrap()));
    f.head = head;
    let (_, record) = actual_record(&f);
    assert_eq!(
        record.attempt.head_error,
        Some(HeadAdapterError::ParameterRange)
    );
    assert!(record.attempt.credit_receipt.is_some());
    assert_eq!(record.attempt.result, Err(CellExecutionError::InvalidInput));
}
