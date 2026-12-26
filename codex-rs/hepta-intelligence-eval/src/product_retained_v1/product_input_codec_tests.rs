//! Data-only codec checks using the original product fixture; no estimator runs.
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use pretty_assertions::assert_eq;

use crate::ClusterAssignment;
use crate::HeldOutTarget;
use crate::OpeAction;
use crate::OpeRow;
use crate::OutcomeTrainingSample;
use crate::product_input_codec::InputCodecErrorV1;
use crate::product_input_codec::InputCodecLimitsV1;
use crate::product_input_codec::decode;
use crate::product_input_codec::encode;
use crate::product_retained_v1::TemporalComparisonInputsV1;

use super::digest;
use super::fixture;
use super::id;

const DOMAIN: &[u8] = b"hepta.intelligence-eval.temporal-comparison-inputs.v1\0";

fn limits() -> InputCodecLimitsV1 {
    InputCodecLimitsV1 {
        training_rows: 512,
        evaluation_rows: 128,
        actions_per_row: 16,
        action_cells: 2048,
        snapshot_ids: 16,
        future_window_ids: 16,
        encoded_bytes: 2 * 1024 * 1024,
    }
}

fn inputs() -> TemporalComparisonInputsV1 {
    match fixture().provider.inputs {
        Some(inputs) => inputs,
        None => panic!("original product fixture is missing inputs"),
    }
}

fn roundtrip(
    inputs: &TemporalComparisonInputsV1,
    limits: InputCodecLimitsV1,
) -> Result<Vec<u8>, InputCodecErrorV1> {
    let bytes = encode(inputs, limits)?;
    let decoded = decode(&bytes, limits)?;
    // The container lacks Eq; every constituent field already implements it.
    assert_eq!(
        (
            &decoded.training,
            &decoded.targets,
            &decoded.candidate_observations,
            &decoded.baseline_observations,
            &decoded.assignments,
            &decoded.snapshot_ids,
            &decoded.future_window_ids,
        ),
        (
            &inputs.training,
            &inputs.targets,
            &inputs.candidate_observations,
            &inputs.baseline_observations,
            &inputs.assignments,
            &inputs.snapshot_ids,
            &inputs.future_window_ids,
        ),
    );
    assert_eq!(encode(&decoded, limits)?, bytes);
    Ok(bytes)
}

#[test]
fn retains_original_fixture_and_uninterpreted_fields() -> Result<(), InputCodecErrorV1> {
    let mut inputs = inputs();
    roundtrip(&inputs, limits())?;
    inputs.training.reverse();
    inputs.training[0].outcome = FixedQ32::from_raw(i64::MIN);
    inputs.training[0].observed_at = u64::MAX;
    inputs.targets.reverse();
    inputs.targets[0].actions.reverse();
    inputs.targets[0].decision_at = u64::MAX;
    inputs.targets.pop();
    inputs.candidate_observations.reverse();
    let row = &mut inputs.candidate_observations[0];
    row.complete_candidates = false;
    row.finalized_outcome = Some(FixedQ32::from_raw(i64::MAX));
    row.outcome_observed_at = u64::MAX;
    row.actions.reverse();
    row.actions[0].predicted_outcome = FixedQ32::from_raw(i64::MIN);
    row.actions[0].behavior_probability = ProbabilityQ32::ZERO;
    row.actions[0].evaluation_probability = ProbabilityQ32::ONE;
    row.outcome_evidence = Digest32::ZERO;
    row.outcome_model_evidence = Digest32::ZERO;
    inputs.baseline_observations[0].finalized_outcome = None;
    inputs.baseline_observations.pop();
    inputs.assignments.reverse();
    inputs.assignments.pop();
    inputs.snapshot_ids = vec![id("z"), id("a"), id("z")];
    inputs.future_window_ids = vec![id("future-z"), id("future-a"), id("future-z")];
    roundtrip(&inputs, limits())?;
    Ok(())
}

#[test]
fn ignored_fields_each_change_raw_digest() -> Result<(), InputCodecErrorV1> {
    let original = inputs();
    let original_digest = Digest32::of_bytes(&roundtrip(&original, limits())?);
    let mut prediction = original.clone();
    prediction.candidate_observations[0].actions[0].predicted_outcome =
        FixedQ32::from_raw(i64::MAX);
    let mut model = original;
    model.baseline_observations[0].outcome_model_evidence = digest("different-unused-model");
    for changed in [prediction, model] {
        assert_ne!(
            Digest32::of_bytes(&roundtrip(&changed, limits())?),
            original_digest,
        );
    }
    Ok(())
}

#[test]
fn actual_maximum_format_fills_the_declared_profile() -> Result<(), InputCodecErrorV1> {
    let limits = limits();
    let long = id(&"x".repeat(/*n*/ 128));
    let evidence = Digest32::from_array([255; 32]);
    // Deliberate duplicate IDs and extreme labels are data, not admitted evidence.
    let inputs = TemporalComparisonInputsV1 {
        training: vec![
            OutcomeTrainingSample {
                decision_id: long.clone(),
                principal_lineage: long.clone(),
                episode_lineage: long.clone(),
                window_id: long.clone(),
                action_id: long.clone(),
                outcome: FixedQ32::from_raw(i64::MIN),
                observed_at: u64::MAX,
                evidence_digest: evidence,
            };
            limits.training_rows
        ],
        targets: vec![
            HeldOutTarget {
                decision_id: long.clone(),
                principal_lineage: long.clone(),
                episode_lineage: long.clone(),
                window_id: long.clone(),
                decision_at: u64::MAX,
                actions: vec![long.clone(); limits.actions_per_row],
            };
            limits.evaluation_rows
        ],
        candidate_observations: vec![
            OpeRow {
                decision_id: long.clone(),
                chosen_action: long.clone(),
                complete_candidates: true,
                actions: vec![
                    OpeAction {
                        action_id: long.clone(),
                        behavior_probability: ProbabilityQ32::ONE,
                        evaluation_probability: ProbabilityQ32::ONE,
                        predicted_outcome: FixedQ32::from_raw(i64::MAX),
                    };
                    limits.actions_per_row
                ],
                finalized_outcome: Some(FixedQ32::from_raw(i64::MIN)),
                outcome_observed_at: u64::MAX,
                outcome_evidence: evidence,
                outcome_model_evidence: evidence,
            };
            limits.evaluation_rows
        ],
        baseline_observations: Vec::new(),
        assignments: vec![
            ClusterAssignment {
                decision_id: long.clone(),
                cluster_id: long.clone(),
            };
            limits.evaluation_rows
        ],
        snapshot_ids: vec![long.clone(); limits.snapshot_ids],
        future_window_ids: vec![long; limits.future_window_ids],
    };
    let inputs = TemporalComparisonInputsV1 {
        baseline_observations: inputs.candidate_observations.clone(),
        ..inputs
    };
    let bytes = roundtrip(&inputs, limits)?;
    let expected = DOMAIN.len() + 28 + 698 * 512 + 1484 * 128 + 438 * 2048 + 130 * 32;
    assert_eq!(bytes.len(), expected);
    assert_eq!(limits.maximum_encoded_len()?, expected);
    let exact = InputCodecLimitsV1 {
        encoded_bytes: bytes.len(),
        ..limits
    };
    assert_eq!(encode(&inputs, exact)?, bytes);
    let short = InputCodecLimitsV1 {
        encoded_bytes: bytes.len() - 1,
        ..limits
    };
    assert_eq!(encode(&inputs, short), Err(InputCodecErrorV1::Capacity));
    assert!(matches!(
        decode(&bytes, short),
        Err(InputCodecErrorV1::Capacity)
    ));
    Ok(())
}

#[test]
fn rejects_every_truncated_prefix_new_domain_and_trailing_bytes() -> Result<(), InputCodecErrorV1> {
    let mut inputs = inputs();
    inputs.training.truncate(/*len*/ 1);
    inputs.targets.truncate(/*len*/ 1);
    inputs.candidate_observations.truncate(/*len*/ 1);
    inputs.baseline_observations.truncate(/*len*/ 1);
    inputs.assignments.truncate(/*len*/ 1);
    let bytes = roundtrip(&inputs, limits())?;
    for end in 0..bytes.len() {
        assert!(
            decode(&bytes[..end], limits()).is_err(),
            "accepted prefix {end}",
        );
    }
    let mut future = bytes.clone();
    future[DOMAIN.len() - 2] = b'2';
    assert!(matches!(
        decode(&future, limits()),
        Err(InputCodecErrorV1::Encoding)
    ));
    let mut trailing = bytes;
    trailing.push(/*value*/ 0);
    assert!(matches!(
        decode(&trailing, limits()),
        Err(InputCodecErrorV1::Encoding)
    ));
    Ok(())
}

#[test]
fn enforces_explicit_counts_action_totals_and_invalid_limits() -> Result<(), InputCodecErrorV1> {
    let inputs = inputs();
    let limits = limits();
    let bytes = encode(&inputs, limits)?;
    for smaller in [
        InputCodecLimitsV1 {
            training_rows: 3,
            ..limits
        },
        InputCodecLimitsV1 {
            evaluation_rows: 127,
            ..limits
        },
        InputCodecLimitsV1 {
            actions_per_row: 1,
            ..limits
        },
        InputCodecLimitsV1 {
            action_cells: 255,
            ..limits
        },
        InputCodecLimitsV1 {
            snapshot_ids: 0,
            ..limits
        },
        InputCodecLimitsV1 {
            future_window_ids: 0,
            ..limits
        },
    ] {
        assert_eq!(encode(&inputs, smaller), Err(InputCodecErrorV1::Capacity));
        assert!(matches!(
            decode(&bytes, smaller),
            Err(InputCodecErrorV1::Capacity)
        ));
    }
    for invalid in [
        InputCodecLimitsV1 {
            encoded_bytes: 0,
            ..limits
        },
        InputCodecLimitsV1 {
            training_rows: usize::MAX,
            ..limits
        },
    ] {
        assert_eq!(
            encode(&inputs, invalid),
            Err(InputCodecErrorV1::InvalidLimits)
        );
        assert!(matches!(
            decode(&bytes, invalid),
            Err(InputCodecErrorV1::InvalidLimits)
        ));
    }
    Ok(())
}

#[test]
fn rejects_noncanonical_tags_and_unrepresentable_probability() -> Result<(), InputCodecErrorV1> {
    let mut inputs = inputs();
    inputs.training.clear();
    inputs.targets.clear();
    inputs.candidate_observations.truncate(/*len*/ 1);
    let row = &inputs.candidate_observations[0];
    let complete = DOMAIN.len()
        + 12
        + 2
        + row.decision_id.as_str().len()
        + 2
        + row.chosen_action.as_str().len();
    let probability = complete + 1 + 4 + 2 + row.actions[0].action_id.as_str().len();
    let optional = complete
        + 1
        + 4
        + row
            .actions
            .iter()
            .map(|action| 2 + action.action_id.as_str().len() + 24)
            .sum::<usize>();
    let bytes = encode(&inputs, limits())?;
    for offset in [complete, optional] {
        let mut invalid = bytes.clone();
        invalid[offset] = 2;
        assert!(matches!(
            decode(&invalid, limits()),
            Err(InputCodecErrorV1::Encoding)
        ));
    }
    let mut invalid = bytes;
    invalid[probability..probability + 8].copy_from_slice(&u64::MAX.to_be_bytes());
    assert!(matches!(
        decode(&invalid, limits()),
        Err(InputCodecErrorV1::Encoding)
    ));
    Ok(())
}
