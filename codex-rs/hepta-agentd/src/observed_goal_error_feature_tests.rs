//! Mathematical/source-contract fixtures only; no model execution or training.

use super::inference_tests::observation;
use super::math_tests::original;
use crate::SemanticPredictionResultV1;

#[test]
fn scalar_feature_retains_full_source_and_distinguishes_equal_candidate_scores()
-> SemanticPredictionResultV1<()> {
    let (_, model) = original();
    let source = observation(&model)?;
    let before = source.source_bytes().to_vec();
    let left = model.semantic_goal_error_feature_v1(&source, "program.left")?;
    let right = model.semantic_goal_error_feature_v1(&source, "program.right")?;
    assert!(std::ptr::eq(left.model(), &model));
    assert!(std::ptr::eq(left.observation(), &source));
    assert!(std::ptr::eq(left.activation(), &source.activations()[0]));
    assert_eq!(
        (left.raw_goal_error().to_bits(), left.value_q24()),
        (right.raw_goal_error().to_bits(), right.value_q24())
    );
    assert_eq!(left.descriptor_digest(), right.descriptor_digest());
    assert_ne!(left.feature_digest(), right.feature_digest());
    assert_eq!(source.source_bytes(), before);
    assert!(
        model
            .semantic_goal_error_feature_v1(&source, "program.absent")
            .is_err()
    );
    Ok(())
}

#[test]
fn scalar_feature_encoding_is_bounded_and_model_generation_changes_its_space()
-> SemanticPredictionResultV1<()> {
    let (_, parent) = original();
    let source = observation(&parent)?;
    for bias in [-1_000.0, -40.0, -0.1, 0.0, 0.1, 40.0, 1_000.0] {
        let mut model = parent.clone();
        model.bias = bias;
        let mut next_generation = model.clone();
        next_generation.generation += 1;
        let current = model.semantic_goal_error_feature_v1(&source, "program.left")?;
        let next = next_generation.semantic_goal_error_feature_v1(&source, "program.left")?;
        let scale = (1_u64 << 24) as f64;
        assert!((0..=1_i64 << 24).contains(&current.value_q24()));
        assert!(
            (current.value_q24() as f64 / scale - current.raw_goal_error()).abs() <= 0.5 / scale
        );
        assert_eq!(
            (current.raw_goal_error().to_bits(), current.value_q24()),
            (next.raw_goal_error().to_bits(), next.value_q24())
        );
        assert_ne!(current.descriptor_digest(), next.descriptor_digest());
        assert_ne!(current.feature_digest(), next.feature_digest());
    }
    Ok(())
}
