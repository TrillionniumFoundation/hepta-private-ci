use super::fixture::*;
use super::*;
use pretty_assertions::assert_eq;

use codex_hepta_types::ProbabilityQ32;

fn same_fields(left: &TemporalComparisonInputsV1, right: &TemporalComparisonInputsV1) {
    assert_eq!(
        (
            &left.training,
            &left.targets,
            &left.candidate_observations,
            &left.baseline_observations,
            &left.assignments,
            &left.snapshot_ids,
            &left.future_window_ids
        ),
        (
            &right.training,
            &right.targets,
            &right.candidate_observations,
            &right.baseline_observations,
            &right.assignments,
            &right.snapshot_ids,
            &right.future_window_ids
        )
    );
}

#[test]
fn r13_complete_codec_bounds_and_no_replacement() {
    use crate::original_inputs_codec::CodecError;
    use crate::original_inputs_codec::decode;
    use crate::original_inputs_codec::encode;
    let case = Case::new("r13-codec");
    let mut inputs = fixture().provider.inputs.expect("all seven vectors");
    inputs.training.reverse();
    inputs.training[0].outcome = FixedQ32::from_raw(i64::MIN);
    inputs.training[1].outcome = FixedQ32::from_raw(i64::MAX);
    inputs.training[0].observed_at = u64::MAX;
    inputs.targets.reverse();
    inputs.targets[0].actions.reverse();
    inputs.candidate_observations.reverse();
    inputs.baseline_observations.reverse();
    inputs.candidate_observations[0].complete_candidates = false;
    inputs.candidate_observations[0].finalized_outcome = None;
    inputs.candidate_observations[1].finalized_outcome = Some(FixedQ32::from_raw(i64::MAX));
    inputs.candidate_observations[0].actions[0].behavior_probability = ProbabilityQ32::ZERO;
    inputs.candidate_observations[0].actions[0].evaluation_probability = ProbabilityQ32::ONE;
    inputs.candidate_observations[0].actions[0].predicted_outcome = FixedQ32::from_raw(i64::MIN);
    inputs.baseline_observations[0].actions[0].predicted_outcome = FixedQ32::from_raw(i64::MAX);
    inputs.baseline_observations[0].outcome_evidence = Digest32::ZERO;
    inputs.baseline_observations[0].outcome_model_evidence =
        digest("distinct-original-ignored-model");
    inputs.assignments.reverse();
    inputs.snapshot_ids = vec![id("snapshot-z"), id("snapshot-a")];
    inputs.future_window_ids = vec![id("future-z"), id("future-a")];
    let bytes = encode(&inputs).expect("representable values, even semantically invalid");
    let decoded = decode(&bytes).expect("complete original decode");
    same_fields(&inputs, &decoded);
    assert_eq!(encode(&decoded).expect("same original encoding"), bytes);
    write_retained(&case.file("complete-varied-inputs.bin"), &bytes);

    let mut malformed = Vec::new();
    for count in [0, 7, 8, 11, bytes.len() - 1] {
        malformed.push((format!("truncated-{count}"), bytes[..count].to_vec()));
    }
    let mut excessive_count = bytes.clone();
    excessive_count[8..12].copy_from_slice(&u32::MAX.to_be_bytes());
    malformed.push(("excessive-training-count".to_owned(), excessive_count));
    let mut invalid_id = bytes.clone();
    invalid_id[14] = b' ';
    malformed.push(("invalid-stable-id".to_owned(), invalid_id));
    let mut trailing = bytes;
    trailing.push(0);
    malformed.push(("trailing-byte".to_owned(), trailing));
    let mut one = fixture().provider.inputs.expect("minimal source row");
    one.training.clear();
    one.targets.clear();
    one.candidate_observations.truncate(1);
    one.candidate_observations[0].actions.truncate(1);
    one.baseline_observations.clear();
    one.assignments.clear();
    one.snapshot_ids.clear();
    one.future_window_ids.clear();
    let row = &one.candidate_observations[0];
    let flag = 20 + 2 + row.decision_id.as_str().len() + 2 + row.chosen_action.as_str().len();
    let probability = flag + 1 + 4 + 2 + row.actions[0].action_id.as_str().len();
    let minimal = encode(&one).expect("minimal representable row");
    let mut bad_bool = minimal.clone();
    bad_bool[flag] = 2;
    malformed.push(("invalid-bool-tag".to_owned(), bad_bool));
    let mut bad_probability = minimal.clone();
    bad_probability[probability..probability + 8].copy_from_slice(&u64::MAX.to_be_bytes());
    malformed.push(("invalid-probability".to_owned(), bad_probability));
    let mut bad_option = minimal;
    bad_option[probability + 24] = 2;
    malformed.push(("invalid-option-tag".to_owned(), bad_option));
    for (name, mutant) in malformed {
        assert!(decode(&mutant).is_err(), "{name}");
        write_retained(&case.file(&format!("{name}.bin")), &mutant);
    }

    let mut too_many = fixture().provider.inputs.expect("count fixture");
    too_many
        .training
        .resize(/*new_len*/ 100_001, too_many.training[0].clone());
    assert_eq!(encode(&too_many), Err(CodecError::Limit));
    drop(too_many);
    let mut aggregate = fixture().provider.inputs.expect("action budget fixture");
    let mut target = aggregate.targets[0].clone();
    target.actions = vec![id("a"); 128];
    aggregate.targets = vec![target; 2049];
    assert_eq!(encode(&aggregate), Err(CodecError::Limit));
    drop(aggregate);

    // All individual count bounds fit; the joint 32 MiB byte bound does not.
    let mut big = fixture().provider.inputs.expect("joint byte bound fixture");
    let mut sample = big.training[0].clone();
    let long = id(&"x".repeat(128));
    sample.decision_id = long.clone();
    sample.principal_lineage = long.clone();
    sample.episode_lineage = long.clone();
    sample.window_id = long.clone();
    sample.action_id = long;
    big.training = vec![sample; 50_000];
    let capacity = Case::new("r13-provider-byte-capacity");
    let mut session = Session::fresh(&capacity, Mode::Return);
    session.provider.inputs = Some(big);
    let refused = session
        .evaluate()
        .expect_err("real provider response exceeds storage byte budget");
    assert!(matches!(
        refused,
        crate::ProductRecoverableEvaluationErrorV1::Original(
            crate::ProductOriginalResultErrorV1::Capacity
        )
    ));
    session.provider.mode = Mode::Forbidden;
    let pending = session
        .evaluate()
        .expect_err("cannot request a smaller replacement response");
    assert!(matches!(
        pending,
        crate::ProductRecoverableEvaluationErrorV1::Original(
            crate::ProductOriginalResultErrorV1::Pending
        )
    ));
    assert_eq!(session.runner.holdout_anchor().record_count, 1);
    assert_eq!(
        (capacity.entries("manifest"), capacity.entries("release")),
        (1, 1)
    );
    write_retained(
        &capacity.file("bounded-refusals.txt"),
        format!("{refused:?}\n{pending:?}\n").as_bytes(),
    );
}
