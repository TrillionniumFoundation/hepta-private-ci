use super::*;

fn hash(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

#[test]
fn training_digest_changes_with_behavioral_fields() {
    let runtime = RuntimeLimitsV1::new(
        /*max_duration_millis*/ 1_000, /*max_operations*/ 10_000,
    )
    .unwrap();
    let first = TrainingProfileV1::new(
        Generation::new(/*value*/ 1).unwrap(),
        hash("objective"),
        hash("sensor"),
        /*dataset_frontier*/ 7,
        /*minimum_samples_per_cell*/ 2,
        FixedQ32::ZERO,
        runtime,
    )
    .unwrap();
    let second = TrainingProfileV1::new(
        Generation::new(/*value*/ 1).unwrap(),
        hash("objective"),
        hash("sensor"),
        /*dataset_frontier*/ 7,
        /*minimum_samples_per_cell*/ 3,
        FixedQ32::ZERO,
        runtime,
    )
    .unwrap();
    assert_ne!(first.digest(), second.digest());
}

#[test]
fn world_profile_rejects_out_of_range_uncertainty() {
    let runtime = RuntimeLimitsV1::new(
        /*max_duration_millis*/ 1_000, /*max_operations*/ 10_000,
    )
    .unwrap();
    assert_eq!(
        WorldModelProfileV1::new(
            Generation::new(/*value*/ 1).unwrap(),
            hash("objective"),
            hash("sensor"),
            /*dataset_frontier*/ 7,
            /*minimum_support_per_state_action*/ 2,
            FixedQ32::from_raw(FixedQ32::ONE.raw() + 1),
            runtime,
        ),
        Err(ProfileError::InvalidUncertaintyBudget)
    );
}
