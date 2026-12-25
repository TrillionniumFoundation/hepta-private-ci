use super::*;
use pretty_assertions::assert_eq;

fn initial(
    owner: &mut Journal,
    model: &mut RecordedModel,
) -> (CellTemporalMemObservationV1, CellStepInputV1) {
    let trace = initialize(owner, model);
    let first = write(owner, "first", CellMemActionV1::Write(-(1 << 23)));
    let seen = checked(pair(owner, &trace, &first));
    let input = observation(owner, &seen);
    (seen, input)
}

const LATEST: CellTemporalMemSlotV1 = CellTemporalMemSlotV1::Latest;
const FIRST: CellTemporalMemSlotV1 = CellTemporalMemSlotV1::First;

#[test]
fn reconstruct_original_use_after_intervening_commit_reset_and_cold_restart() {
    let fixture = Fixture::new();
    let mut owner = bound_owner(&fixture);
    let mut model = RecordedModel::default();
    let (seen, input) = initial(&mut owner, &mut model);
    let inferred = checked(owner.infer_temporal_mem_with_clock(
        &seen,
        LATEST,
        input.clone(),
        &mut model,
        || 20,
    ));
    assert_eq!(
        owner.witnessed_temporal_mem_use(&input, LATEST),
        Err(CellExecutionError::InferencePending)
    );
    write(&mut owner, "overwrite", CellMemActionV1::Write(1 << 24));
    let proposed = checked(decide_cell(inferred, /*now_micros*/ 21));
    let receipt = checked(commit_cell_step(
        &mut owner, proposed, /*now_micros*/ 22,
    ));
    let before = checked(owner.witnessed_temporal_mem_use(&input, LATEST));
    assert_eq!(before.source, seen);
    assert_eq!(
        before.admission_anchor.sequence,
        seen.trace.shared_frame_anchor.sequence + 1
    );
    assert_eq!(
        before.admission.model_request.feature_vector_q24,
        vec![-Q / 2, 4 * Q]
    );
    assert_eq!(before.receipt, receipt);
    write(&mut owner, "reset", CellMemActionV1::Reset);
    checked(owner.reset_at_frontier(&trace_spec().scope, d("next"), /*writer_epoch*/ 2));
    drop(owner);
    let mut owner = bound_owner(&fixture);
    let head = checked(owner.head.ok_or("head"));
    let expected = CellTemporalMemUseV1 {
        observed_at: head,
        ..before
    };
    assert_eq!(
        checked(owner.witnessed_temporal_mem_use(&input, LATEST)),
        expected
    );
    assert_eq!(
        owner.witnessed_temporal_mem_use(&input, FIRST),
        Err(CellExecutionError::OperationConflict)
    );
    for index in 0..input.observation.len() {
        let mut changed = input.clone();
        changed.observation[index] ^= 1;
        assert_eq!(
            owner.witnessed_temporal_mem_use(&changed, LATEST),
            Err(CellExecutionError::OperationConflict)
        );
    }
    let mut changed = input.clone();
    changed.objective_digest = d("another");
    assert_eq!(
        owner.witnessed_temporal_mem_use(&changed, LATEST),
        Err(CellExecutionError::OperationConflict)
    );
    assert_eq!(owner.head, Some(head));
    assert!(owner.healthy);
    assert_eq!((model.calls, model.reads), (2, 0));
}

#[test]
fn a_committed_generic_request_with_an_old_equal_register_has_no_bound_use() {
    let fixture = Fixture::new();
    let mut owner = bound_owner(&fixture);
    let mut model = RecordedModel::default();
    let (seen, input) = initial(&mut owner, &mut model);
    let second = write(&mut owner, "same", CellMemActionV1::Write(-(1 << 23)));
    let current = checked(pair(&owner, &seen.trace.receipt, &second));
    assert_ne!(observation(&owner, &current).observation, input.observation);
    let prepared = checked(prepare_cell_step(
        &bound_spec().definition,
        &owner,
        &CellTemporalMemEncoderV1,
        input.clone(),
        /*now_micros*/ 20,
    ));
    let inferred = checked(infer_cell_with_clock(
        prepared,
        &mut owner,
        &mut model,
        || 20,
    ));
    let proposed = checked(decide_cell(inferred, /*now_micros*/ 21));
    checked(commit_cell_step(
        &mut owner, proposed, /*now_micros*/ 22,
    ));
    assert_eq!(
        owner.witnessed_temporal_mem_use(&input, LATEST),
        Err(CellExecutionError::OperationConflict)
    );
    assert!(owner.healthy);
}

#[test]
fn original_first_slot_survives_later_pending_work_but_not_an_incomplete_tail() {
    use std::io::Write;
    let fixture = Fixture::new();
    let mut owner = bound_owner(&fixture);
    let mut model = RecordedModel::default();
    let (seen, mut input) = initial(&mut owner, &mut model);
    let second = write(&mut owner, "new", CellMemActionV1::Write(2 << 24));
    let current = checked(pair(&owner, &seen.trace.receipt, &second));
    input.observation = checked(owner.temporal_mem_observation(&current, FIRST));
    let inferred = checked(owner.infer_temporal_mem_with_clock(
        &current,
        FIRST,
        input.clone(),
        &mut model,
        || 20,
    ));
    let proposed = checked(decide_cell(inferred, /*now_micros*/ 21));
    let receipt = checked(commit_cell_step(
        &mut owner, proposed, /*now_micros*/ 22,
    ));
    let after = checked(pair(&owner, &receipt, &second));
    let mut later = observation(&owner, &after);
    later.monotonic_micros = 30;
    later.operation_id = id("pending-next");
    drop(checked(owner.infer_temporal_mem_with_clock(
        &after,
        LATEST,
        later,
        &mut model,
        || 30,
    )));
    let result = checked(owner.witnessed_temporal_mem_use(&input, FIRST));
    assert_eq!(result.source, current);
    assert_eq!(result.receipt, receipt);
    assert_eq!(
        result.admission.model_request.feature_vector_q24,
        vec![-Q / 2, 4 * Q]
    );
    let previous = owner.length;
    checked(owner.file.write_all(&[0]));
    assert_eq!(
        owner.witnessed_temporal_mem_use(&input, FIRST),
        Err(CellExecutionError::CommitUncertain)
    );
    assert!(!owner.healthy);
    assert_eq!(checked(owner.file.metadata()).len(), previous + 1);
    checked(owner.recover());
    assert_eq!(
        checked(owner.witnessed_temporal_mem_use(&input, FIRST)),
        result
    );
}

#[test]
fn unrelated_journal_profiles_are_refused() {
    let fixture = Fixture::new();
    let mut owner = checked(reopen(&fixture, /*capacity*/ 64));
    let input = request("unknown", /*time*/ 20, /*observation*/ 0);
    assert_eq!(
        owner.witnessed_temporal_mem_use(&input, FIRST),
        Err(CellExecutionError::IncompatibleBundle)
    );
    assert!(owner.healthy);
}

struct OtherFeatures;

impl CellInputEncoderV1<TemporalTraceConfigV1> for OtherFeatures {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_, TemporalTraceConfigV1>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        let mut encoded = CellTemporalMemEncoderV1.encode(request)?;
        encoded.feature_vector_q24[0] += 1;
        Ok(encoded)
    }
}

#[test]
fn matching_observation_with_a_different_actual_feature_never_qualifies() {
    let fixture = Fixture::new();
    let mut owner = bound_owner(&fixture);
    let mut model = RecordedModel::default();
    let (_, input) = initial(&mut owner, &mut model);
    let prepared = checked(prepare_cell_step(
        &bound_spec().definition,
        &owner,
        &OtherFeatures,
        input.clone(),
        /*now_micros*/ 20,
    ));
    let inferred = checked(infer_cell_with_clock(
        prepared,
        &mut owner,
        &mut model,
        || 20,
    ));
    let proposed = checked(decide_cell(inferred, /*now_micros*/ 21));
    checked(commit_cell_step(
        &mut owner, proposed, /*now_micros*/ 22,
    ));
    assert_eq!(model.features[1], vec![-Q / 2 + 1, 4 * Q]);
    assert_eq!(
        owner.witnessed_temporal_mem_use(&input, LATEST),
        Err(CellExecutionError::OperationConflict)
    );
    assert!(owner.healthy);
}
