//! Original input, encoder and successor-head regression assertions.
use pretty_assertions::assert_eq;

use super::*;

#[test]
fn equal_feature_values_do_not_alias_distinct_source_input_digests() {
    let first = fixture_snapshot(
        generation(/*value*/ 1),
        digest("encoder"),
        "source:a",
        vec![7, 7, 7],
    )
    .fixture_value("first source");
    let second = fixture_snapshot(
        generation(/*value*/ 1),
        digest("encoder"),
        "source:b",
        vec![7, 7, 7],
    )
    .fixture_value("second source");
    assert_eq!(first.features(), second.features());
    assert_ne!(first.input_digest(), second.input_digest());
    assert_eq!(
        ImmutableFeatureSnapshotV1::new_for_input(
            generation(/*value*/ 1),
            digest("encoder"),
            Digest32::ZERO,
            vec![7, 7, 7],
        ),
        Err(CellBatchError::ZeroDigest("input"))
    );
}

#[test]
fn same_generation_with_different_encoders_is_not_batch_compatible() {
    let expected = snapshot();
    let incompatible = fixture_snapshot(
        generation(/*value*/ 1),
        digest("different-encoder"),
        "src:123",
        vec![1, 2, 3],
    )
    .fixture_value("snapshot");
    assert_eq!(
        FeatureBatchV1::new(vec![expected, incompatible]),
        Err(CellBatchError::EncoderMismatch)
    );
}

#[test]
fn cell_head_rejects_same_width_features_from_the_wrong_encoder() {
    let head = CellAdapterHeadV1::new(
        id("cell:a"),
        id("organ:a"),
        generation(/*value*/ 1),
        digest("encoder"),
        vec![2, 3, 5],
        /*bias*/ 7,
    )
    .fixture_value("head");
    let incompatible = fixture_snapshot(
        generation(/*value*/ 1),
        digest("different-encoder"),
        "src:123",
        vec![1, 2, 3],
    )
    .fixture_value("snapshot");
    assert_eq!(
        head.activate(&incompatible),
        Err(CellBatchError::EncoderMismatch)
    );
}

#[test]
fn head_refuses_foreign_encoder_at_matching_generation_and_width() {
    let head = CellAdapterHeadV1::new(
        id("cell:a"),
        id("organ:a"),
        generation(/*value*/ 1),
        digest("encoder"),
        vec![1, 1, 1],
        /*bias*/ 0,
    )
    .fixture_value("bound head");
    let foreign = fixture_snapshot(
        generation(/*value*/ 1),
        digest("foreign-encoder"),
        "src:123",
        vec![1, 2, 3],
    )
    .fixture_value("foreign snapshot");
    assert_eq!(
        head.activate(&foreign),
        Err(CellBatchError::EncoderMismatch)
    );
    let batch = FeatureBatchV1::new(vec![foreign.clone()]).fixture_value("foreign batch");
    assert_eq!(
        head.activate_batch(&batch),
        Err(CellBatchError::EncoderMismatch)
    );

    let unchanged = head.with_delta(&[0, 0, 0]).fixture_value("zero-delta");
    assert_eq!(unchanged.encoder_digest(), digest("encoder"));
    assert_eq!(unchanged.activate(&snapshot()), head.activate(&snapshot()));
    assert_eq!(
        unchanged.activate(&foreign),
        Err(CellBatchError::EncoderMismatch)
    );
}

#[test]
fn head_requires_nonzero_encoder_identity() {
    assert_eq!(
        CellAdapterHeadV1::new(
            id("cell:a"),
            id("organ:a"),
            generation(/*value*/ 1),
            Digest32::ZERO,
            vec![1, 1, 1],
            /*bias*/ 0,
        ),
        Err(CellBatchError::ZeroDigest("encoder"))
    );
}

#[test]
fn active_head_rejects_nonzero_same_generation_parameter_changes() {
    let head = CellAdapterHeadV1::new(
        id("cell:a"),
        id("organ:a"),
        generation(/*value*/ 1),
        digest("encoder"),
        vec![2, 3, 5],
        /*bias*/ 7,
    )
    .fixture_value("head");
    let baseline = head.activate(&snapshot()).fixture_value("baseline");
    assert_eq!(
        head.with_delta(&[1, 0, 0]),
        Err(CellBatchError::ParameterUpdateRequiresSuccessor),
        "an altered head must not retain active generation",
    );
    assert_eq!(head.with_delta(&[0, 0]), Err(CellBatchError::DeltaWidth),);
    assert_eq!(
        head.activate(&snapshot())
            .fixture_value("old generation preserved"),
        baseline
    );
}

#[test]
fn candidate_weight_updates_require_an_exact_successor_generation() {
    let head = CellAdapterHeadV1::new(
        id("cell:a"),
        id("organ:a"),
        generation(/*value*/ 1),
        digest("encoder"),
        vec![2, 3, 5],
        /*bias*/ 7,
    )
    .fixture_value("head");
    assert_eq!(
        head.with_successor_delta(generation(/*value*/ 1), &[1, 0, 0]),
        Err(CellBatchError::GenerationNotSuccessor),
    );
    assert_eq!(
        head.with_successor_delta(generation(/*value*/ 3), &[1, 0, 0]),
        Err(CellBatchError::GenerationNotSuccessor),
    );
    assert_eq!(
        head.with_successor_delta(generation(/*value*/ 2), &[1, 0]),
        Err(CellBatchError::DeltaWidth),
    );

    let candidate = head
        .with_successor_delta(generation(/*value*/ 2), &[1, 0, 0])
        .fixture_value("candidate in successor generation");
    assert_eq!(head.generation, generation(/*value*/ 1));
    assert_eq!(candidate.generation, generation(/*value*/ 2));
    assert_eq!(
        candidate.activate(&snapshot()),
        Err(CellBatchError::GenerationMismatch),
        "a candidate must not evaluate an active generation's snapshot",
    );
    let successor_snapshot = fixture_snapshot(
        generation(/*value*/ 2),
        digest("encoder"),
        "src:123",
        vec![1, 2, 3],
    )
    .fixture_value("successor feature");
    assert_eq!(
        candidate
            .activate(&successor_snapshot)
            .fixture_value("successor activation")
            .score,
        head.activate(&snapshot())
            .fixture_value("old activation")
            .score
            + 1
    );
}
