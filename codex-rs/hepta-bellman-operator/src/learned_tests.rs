use super::*;

fn id(value: &str) -> StableId {
    match StableId::new(value.to_owned()) {
        Ok(value) => value,
        Err(error) => panic!("invalid test id {value}: {error}"),
    }
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn generation(value: u64) -> Generation {
    match Generation::new(value) {
        Ok(value) => value,
        Err(error) => panic!("invalid test generation {value}: {error}"),
    }
}

fn sample(name: &str, sensor: &str, action: &str, target: i64) -> TabularOperatorSampleV1 {
    TabularOperatorSampleV1 {
        sample_id: id(name),
        sensor_id: id(sensor),
        action_id: id(action),
        target: FixedQ32::from_raw(target),
        evidence_digest: digest(&format!("evidence-{name}")),
    }
}

fn plan(samples: Vec<TabularOperatorSampleV1>) -> TabularOperatorPlanV1 {
    TabularOperatorPlanV1 {
        artifact_id: id("operator-artifact"),
        producer_id: id("operator-trainer"),
        generation: generation(/*value*/ 2),
        objective_digest: digest("objective"),
        dataset_digest: digest("dataset"),
        sensor_core_digest: digest("sensor-core"),
        training_profile_digest: digest("tabular-mean-ties-even"),
        minimum_samples_per_cell: 2,
        sensor_ids: vec![id("sensor-b"), id("sensor-a")],
        action_ids: vec![id("action-b"), id("action-a")],
        samples,
    }
}

#[test]
fn op_05_tabular_operator_fits_complete_grid_deterministically() {
    let samples = vec![
        sample("s8", "sensor-b", "action-b", /*target*/ 41),
        sample("s1", "sensor-a", "action-a", /*target*/ 10),
        sample("s4", "sensor-a", "action-b", /*target*/ 21),
        sample("s6", "sensor-b", "action-a", /*target*/ 31),
        sample("s2", "sensor-a", "action-a", /*target*/ 20),
        sample("s3", "sensor-a", "action-b", /*target*/ 19),
        sample("s5", "sensor-b", "action-a", /*target*/ 29),
        sample("s7", "sensor-b", "action-b", /*target*/ 39),
    ];
    let artifact = match fit_tabular_operator(plan(samples.clone())) {
        Ok(artifact) => artifact,
        Err(error) => panic!("valid tabular operator fit failed: {error}"),
    };
    assert_eq!(artifact.cells.len(), 4);
    assert_eq!(artifact.cells[0].sensor_id, id("sensor-a"));
    assert_eq!(artifact.cells[0].action_id, id("action-a"));
    assert_eq!(
        artifact.cells[0].mean_target,
        FixedQ32::from_raw(/*raw*/ 15)
    );
    assert_eq!(
        artifact.cells[3].mean_target,
        FixedQ32::from_raw(/*raw*/ 40)
    );
    assert!(!artifact.artifact_digest.is_zero());
    assert!(!artifact.authority.grants_any());

    let mut reordered = samples;
    reordered.reverse();
    let reordered = match fit_tabular_operator(plan(reordered)) {
        Ok(artifact) => artifact,
        Err(error) => panic!("reordered tabular operator fit failed: {error}"),
    };
    assert_eq!(reordered, artifact);
}

#[test]
fn op_05_tabular_operator_rejects_missing_or_underfilled_cells() {
    let missing = vec![
        sample("s1", "sensor-a", "action-a", /*target*/ 10),
        sample("s2", "sensor-a", "action-a", /*target*/ 20),
        sample("s3", "sensor-a", "action-b", /*target*/ 10),
        sample("s4", "sensor-a", "action-b", /*target*/ 20),
        sample("s5", "sensor-b", "action-a", /*target*/ 10),
        sample("s6", "sensor-b", "action-a", /*target*/ 20),
    ];
    assert_eq!(
        fit_tabular_operator(plan(missing)),
        Err(LearnedOperatorError::MissingCell {
            sensor: "sensor-b".to_owned(),
            action: "action-b".to_owned(),
        })
    );

    let underfilled = vec![
        sample("s1", "sensor-a", "action-a", /*target*/ 10),
        sample("s2", "sensor-a", "action-a", /*target*/ 20),
        sample("s3", "sensor-a", "action-b", /*target*/ 10),
        sample("s4", "sensor-a", "action-b", /*target*/ 20),
        sample("s5", "sensor-b", "action-a", /*target*/ 10),
        sample("s6", "sensor-b", "action-a", /*target*/ 20),
        sample("s7", "sensor-b", "action-b", /*target*/ 10),
    ];
    assert_eq!(
        fit_tabular_operator(plan(underfilled)),
        Err(LearnedOperatorError::InsufficientCellSamples {
            sensor: "sensor-b".to_owned(),
            action: "action-b".to_owned(),
        })
    );
}

#[test]
fn op_05_default_fit_rejects_relabelled_duplicate_evidence() {
    let mut samples = vec![
        sample("s1", "sensor-a", "action-a", /*target*/ 10),
        sample("s2", "sensor-a", "action-a", /*target*/ 20),
        sample("s3", "sensor-a", "action-b", /*target*/ 10),
        sample("s4", "sensor-a", "action-b", /*target*/ 20),
        sample("s5", "sensor-b", "action-a", /*target*/ 10),
        sample("s6", "sensor-b", "action-a", /*target*/ 20),
        sample("s7", "sensor-b", "action-b", /*target*/ 10),
        sample("s8", "sensor-b", "action-b", /*target*/ 20),
    ];
    samples[1].evidence_digest = samples[0].evidence_digest;
    assert_eq!(
        fit_tabular_operator(plan(samples)),
        Err(LearnedOperatorError::DuplicateEvidence)
    );
}

#[test]
fn op_05_tabular_prediction_is_synthetic_and_domain_bounded() {
    let samples = vec![
        sample("s1", "sensor-a", "action-a", /*target*/ 10),
        sample("s2", "sensor-a", "action-a", /*target*/ 20),
        sample("s3", "sensor-a", "action-b", /*target*/ 10),
        sample("s4", "sensor-a", "action-b", /*target*/ 20),
        sample("s5", "sensor-b", "action-a", /*target*/ 10),
        sample("s6", "sensor-b", "action-a", /*target*/ 20),
        sample("s7", "sensor-b", "action-b", /*target*/ 10),
        sample("s8", "sensor-b", "action-b", /*target*/ 20),
    ];
    let artifact = match fit_tabular_operator(plan(samples)) {
        Ok(artifact) => artifact,
        Err(error) => panic!("valid tabular operator fit failed: {error}"),
    };
    let prediction = match predict_tabular_operator(&artifact, &id("sensor-a"), &id("action-a")) {
        Ok(prediction) => prediction,
        Err(error) => panic!("supported tabular prediction failed: {error}"),
    };
    assert_eq!(prediction.value, FixedQ32::from_raw(/*raw*/ 15));
    assert!(prediction.learned);
    assert!(prediction.synthetic);
    assert!(!prediction.authority.grants_any());
    assert_eq!(
        predict_tabular_operator(&artifact, &id("sensor-unknown"), &id("action-a")),
        Err(LearnedOperatorError::UnsupportedCell)
    );
}

#[test]
fn direct_predictions_reject_malformed_and_impossible_statistics() {
    let mut input = plan(vec![
        sample("minimum", "sensor-a", "action-a", /*target*/ 0),
        sample("maximum", "sensor-a", "action-a", /*target*/ 10),
    ]);
    input.sensor_ids = vec![id("sensor-a")];
    input.action_ids = vec![id("action-a")];
    let valid = fit_tabular_operator(input).expect("valid two-observation fit");
    let mut zero_count = valid.clone();
    zero_count.cells[0].sample_count = 0;
    let mut impossible_mean = valid.clone();
    impossible_mean.cells[0].mean_target = FixedQ32::ZERO;
    let mut impossible_singleton = valid.clone();
    impossible_singleton.cells[0].sample_count = 1;
    let mut missing_evidence = valid.clone();
    missing_evidence.cells[0].evidence_digest = Digest32::ZERO;
    let mut missing_identity = valid;
    missing_identity.artifact_digest = Digest32::ZERO;
    for (malformed, payload_error) in [
        (zero_count, crate::TabularPayloadError::Grid),
        (impossible_mean, crate::TabularPayloadError::Grid),
        (impossible_singleton, crate::TabularPayloadError::Grid),
        (missing_evidence, crate::TabularPayloadError::Grid),
        (missing_identity, crate::TabularPayloadError::Binding),
    ] {
        assert_eq!(
            predict_tabular_operator(&malformed, &id("sensor-a"), &id("action-a")),
            Err(LearnedOperatorError::InvalidArtifact)
        );
        assert_eq!(
            crate::predict_tabular_operator_indexed_v2(
                &malformed,
                &id("sensor-a"),
                &id("action-a"),
            ),
            Err(crate::StrictLearnedOperatorError::NonCanonicalArtifact)
        );
        assert_eq!(
            crate::encode_tabular_payload_v1(&malformed),
            Err(payload_error)
        );
    }
}

#[test]
fn direct_prediction_preserves_full_range_and_ties_even_fits() {
    for (minimum, maximum, mean) in [(i64::MIN, i64::MAX, 0), (1, 2, 2), (-2, -1, -2)] {
        let mut input = plan(vec![
            sample("minimum", "sensor-a", "action-a", minimum),
            sample("maximum", "sensor-a", "action-a", maximum),
        ]);
        input.sensor_ids = vec![id("sensor-a")];
        input.action_ids = vec![id("action-a")];
        let artifact = fit_tabular_operator(input).expect("fit representable extrema");
        let expected = TabularOperatorPredictionV1 {
            artifact_id: artifact.artifact_id.clone(),
            sensor_id: id("sensor-a"),
            action_id: id("action-a"),
            value: FixedQ32::from_raw(mean),
            cell_evidence_digest: artifact.cells[0].evidence_digest,
            learned: true,
            synthetic: true,
            authority: AuthorityPosture::DENY_ALL,
        };
        assert_eq!(
            predict_tabular_operator(&artifact, &id("sensor-a"), &id("action-a")),
            Ok(expected.clone())
        );
        assert_eq!(
            crate::predict_tabular_operator_indexed_v2(&artifact, &id("sensor-a"), &id("action-a"),),
            Ok(expected)
        );
    }
}

#[test]
fn training_identity_commits_executed_sample_threshold() {
    let mut input = plan(vec![
        sample("minimum", "sensor-a", "action-a", /*target*/ 0),
        sample("maximum", "sensor-a", "action-a", /*target*/ 10),
    ]);
    input.sensor_ids = vec![id("sensor-a")];
    input.action_ids = vec![id("action-a")];
    let two = fit_tabular_operator(input.clone()).expect("two-sample threshold fits");
    input.minimum_samples_per_cell = 1;
    let one = fit_tabular_operator(input).expect("one-sample threshold fits");
    assert_eq!(one.cells, two.cells);
    assert_ne!(one.artifact_digest, two.artifact_digest);
}
