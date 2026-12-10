use super::*;
use pretty_assertions::assert_eq;

fn must<T, E: std::fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(result) => result,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

fn head() -> FrozenAffineHeadV1 {
    FrozenAffineHeadV1 {
        binding: WeightEditBindingV1 {
            checkpoint: Digest32::of_bytes(b"weights"),
            encoder: Digest32::of_bytes(b"encoder"),
            state_schema: Digest32::of_bytes(b"state"),
            decoder: Digest32::of_bytes(b"decoder-temperature-one"),
            objective: Digest32::of_bytes(b"objective"),
        },
        groups: vec![
            WeightOutputGroupV1 {
                target: WeightTargetV1::ContinuationQ,
                decoder: WeightDecoderV1::Affine,
                width: 1,
            },
            WeightOutputGroupV1 {
                target: WeightTargetV1::EndpointSign,
                decoder: WeightDecoderV1::ComplementaryBernoulli,
                width: 1,
            },
        ],
        feature_width: 2,
        parameters: vec![1.0, 0.0, 0.0, 0.0, 1.0, 0.0],
    }
}

fn observation(
    head: &FrozenAffineHeadV1,
    features: Vec<f64>,
    goal: AffineEditGoalV1,
) -> AffineEditConstraintV1 {
    AffineEditConstraintV1 {
        binding: head.binding.clone(),
        features,
        goal,
    }
}

#[test]
fn jointly_edits_belief_and_continuation_preserving_a_second_input() {
    let head = head();
    let unchanged = head.clone();
    let constraints = vec![
        observation(
            &head,
            vec![1.0, 0.0],
            AffineEditGoalV1::ReplaceOutputs(vec![3.0, 2.0]),
        ),
        observation(&head, vec![0.0, 1.0], AffineEditGoalV1::PreserveOutputs),
    ];
    let edit = must(compile_affine_weight_edit_v1(
        &head,
        &constraints,
        /*maximum_delta_l2*/ 4.0,
    ));
    let expected = [
        7.0 / 3.0,
        -2.0 / 3.0,
        2.0 / 3.0,
        4.0 / 3.0,
        1.0 / 3.0,
        2.0 / 3.0,
    ];
    for (actual, expected) in edit.parameters.iter().zip(expected) {
        assert!((actual - expected).abs() < 1e-12);
    }
    assert_eq!(edit.rank, 2);
    assert!((edit.delta_l2.powi(2) - 16.0 / 3.0).abs() < 1e-12);
    assert!(edit.maximum_output_residual < 1e-12);
    assert_eq!(head, unchanged);
    // The joint null vector (1,1,-1) preserves both constraints but adds norm.
    let delta: Vec<_> = edit
        .parameters
        .iter()
        .zip(&head.parameters)
        .map(|(a, b)| a - b)
        .collect();
    let moved: Vec<_> = delta
        .iter()
        .zip([1.0, 1.0, -1.0, 0.0, 0.0, 0.0])
        .map(|(a, b)| a + b)
        .collect();
    assert!((dot(&moved, &moved) - dot(&delta, &delta) - 3.0).abs() < 1e-12);
}

#[test]
fn rank_one_edit_has_the_analytic_minimum_norm_and_duplicate_rows_are_harmless() {
    let mut head = head();
    head.parameters.fill(0.0);
    let row = observation(
        &head,
        vec![1.0, 1.0],
        AffineEditGoalV1::ReplaceOutputs(vec![3.0, 6.0]),
    );
    let edit = must(compile_affine_weight_edit_v1(
        &head,
        &[row.clone(), row],
        /*maximum_delta_l2*/ 4.0,
    ));
    for (actual, expected) in edit.parameters.iter().zip([1.0, 1.0, 1.0, 2.0, 2.0, 2.0]) {
        assert!((actual - expected).abs() < 1e-12);
    }
    assert_eq!(edit.rank, 1);
    assert!((edit.delta_l2.powi(2) - 15.0).abs() < 1e-12);
}

#[test]
fn conflicting_identical_features_are_unreachable() {
    let head = head();
    let rows = [
        observation(
            &head,
            vec![0.0, -0.0],
            AffineEditGoalV1::ReplaceOutputs(vec![1.0, 0.0]),
        ),
        observation(&head, vec![-0.0, 0.0], AffineEditGoalV1::PreserveOutputs),
    ];
    assert_eq!(
        compile_affine_weight_edit_v1(&head, &rows, /*maximum_delta_l2*/ 10.0),
        Err(WeightEditErrorV1::ConflictingTargets)
    );
}

#[test]
fn first_hit_and_ever_hit_require_a_compatible_declared_decoder() {
    let mut head = head();
    for target in [WeightTargetV1::FirstHitSide, WeightTargetV1::EverHit] {
        head.groups[1].target = target;
        let rows = [observation(
            &head,
            vec![1.0, 0.0],
            AffineEditGoalV1::PreserveOutputs,
        )];
        assert_eq!(
            compile_affine_weight_edit_v1(&head, &rows, /*maximum_delta_l2*/ 0.0),
            Err(WeightEditErrorV1::Semantics)
        );
    }
    head.groups = vec![WeightOutputGroupV1 {
        target: WeightTargetV1::EverHit,
        decoder: WeightDecoderV1::JointEverHit,
        width: 4,
    }];
    head.parameters = vec![0.0; 12];
    let rows = [observation(
        &head,
        vec![1.0, 0.0],
        AffineEditGoalV1::ReplaceOutputs(vec![0.0, 1.0, -1.0, 2.0]),
    )];
    assert!(compile_affine_weight_edit_v1(&head, &rows, /*maximum_delta_l2*/ 3.0).is_ok());
}

#[test]
fn source_binding_includes_decoder_temperature_and_encoder_state() {
    let head = head();
    let row = observation(&head, vec![0.0, 0.0], AffineEditGoalV1::PreserveOutputs);
    for field in 0..5 {
        let mut changed = row.clone();
        let pins = [
            &mut changed.binding.checkpoint,
            &mut changed.binding.encoder,
            &mut changed.binding.state_schema,
            &mut changed.binding.decoder,
            &mut changed.binding.objective,
        ];
        *pins[field] = Digest32::of_bytes(b"changed");
        assert_eq!(
            compile_affine_weight_edit_v1(&head, &[changed], /*maximum_delta_l2*/ 0.0),
            Err(WeightEditErrorV1::Binding)
        );
    }
    let first = must(compile_affine_weight_edit_v1(
        &head,
        &[row],
        /*maximum_delta_l2*/ 0.0,
    ));
    let mut temperature_two = head;
    temperature_two.binding.decoder = Digest32::of_bytes(b"decoder-temperature-two");
    let second_row = observation(
        &temperature_two,
        vec![0.0, 0.0],
        AffineEditGoalV1::PreserveOutputs,
    );
    let second = must(compile_affine_weight_edit_v1(
        &temperature_two,
        &[second_row],
        /*maximum_delta_l2*/ 0.0,
    ));
    assert_ne!(first.source_head_digest, second.source_head_digest);
    assert_ne!(first.candidate_digest, second.candidate_digest);
}

#[test]
fn near_rank_failure_is_not_reported_as_a_mathematical_impossibility() {
    let head = head();
    let rows = [
        observation(&head, vec![0.0, 0.0], AffineEditGoalV1::PreserveOutputs),
        observation(
            &head,
            vec![1e-14, 0.0],
            AffineEditGoalV1::ReplaceOutputs(vec![1.0, 0.0]),
        ),
    ];
    assert_eq!(
        compile_affine_weight_edit_v1(&head, &rows, /*maximum_delta_l2*/ 1e15),
        Err(WeightEditErrorV1::NumericallyUnresolved)
    );
}

#[test]
fn empty_evidence_nonfinite_values_and_excessive_edits_are_rejected() {
    let head = head();
    assert_eq!(
        compile_affine_weight_edit_v1(&head, &[], /*maximum_delta_l2*/ 0.0),
        Err(WeightEditErrorV1::Shape)
    );
    let rows = [observation(
        &head,
        vec![1.0, 0.0],
        AffineEditGoalV1::ReplaceOutputs(vec![3.0, 2.0]),
    )];
    assert_eq!(
        compile_affine_weight_edit_v1(&head, &rows, /*maximum_delta_l2*/ 0.5),
        Err(WeightEditErrorV1::TrustRegion)
    );
    let mut invalid = rows[0].clone();
    invalid.features[0] = f64::NAN;
    assert_eq!(
        compile_affine_weight_edit_v1(&head, &[invalid], /*maximum_delta_l2*/ 5.0),
        Err(WeightEditErrorV1::NonFinite)
    );
    let mut intercept_only = head;
    intercept_only.feature_width = 0;
    intercept_only.parameters = vec![0.0, 0.0];
    let row = observation(
        &intercept_only,
        vec![],
        AffineEditGoalV1::ReplaceOutputs(vec![1.0, 2.0]),
    );
    let edit = must(compile_affine_weight_edit_v1(
        &intercept_only,
        &[row],
        /*maximum_delta_l2*/ 3.0,
    ));
    assert_eq!(edit.parameters, vec![1.0, 2.0]);
}

#[test]
fn a_tiny_nonzero_edit_cannot_pass_a_zero_radius() {
    let mut head = head();
    head.feature_width = 0;
    head.parameters = vec![0.0, 0.0];
    let row = observation(
        &head,
        vec![],
        AffineEditGoalV1::ReplaceOutputs(vec![1e-200, 0.0]),
    );
    assert_eq!(
        compile_affine_weight_edit_v1(&head, &[row], /*maximum_delta_l2*/ 0.0),
        Err(WeightEditErrorV1::TrustRegion)
    );
}

#[test]
fn large_finite_features_use_a_scaled_norm() {
    let mut head = head();
    head.parameters.fill(0.0);
    let row = observation(
        &head,
        vec![1e200, 0.0],
        AffineEditGoalV1::ReplaceOutputs(vec![1e200, 2e200]),
    );
    let edit = must(compile_affine_weight_edit_v1(
        &head,
        &[row],
        /*maximum_delta_l2*/ 3.0,
    ));
    assert!((edit.delta_l2 - 5.0_f64.sqrt()).abs() < 1e-12);
    assert_eq!(edit.maximum_output_residual, 0.0);
}

#[test]
fn a_zero_edit_retains_negative_zero_parameter_words() {
    let mut head = head();
    head.parameters = vec![-0.0, 0.0, -0.0, 0.0, -0.0, -0.0];
    let row = observation(&head, vec![0.0, 0.0], AffineEditGoalV1::PreserveOutputs);
    let edit = must(compile_affine_weight_edit_v1(
        &head,
        &[row],
        /*maximum_delta_l2*/ 0.0,
    ));
    let words = |values: &[f64]| {
        values
            .iter()
            .map(|value| value.to_bits())
            .collect::<Vec<_>>()
    };
    assert_eq!(words(&edit.parameters), words(&head.parameters));
}

#[test]
fn an_absolute_native_output_does_not_trigger_an_fma_rounding_edit() {
    let mut head = head();
    let epsilon = std::hint::black_box(2.0_f64.powi(-27));
    head.parameters = vec![-1.0, 1.0 + epsilon, 0.0, 0.0, 0.0, 0.0];
    // The native profile rounds (1+e)*(1-e) to 1 before adding -1.
    // FMA instead retains -e^2 and would invent a nonzero correction.
    let native_output = -1.0 + (1.0 + epsilon) * (1.0 - epsilon);
    assert_eq!(native_output, 0.0);
    assert_ne!((1.0 + epsilon).mul_add(1.0 - epsilon, -1.0), native_output);
    let row = observation(
        &head,
        vec![1.0, 1.0 - epsilon],
        AffineEditGoalV1::ReplaceOutputs(vec![native_output, 0.0]),
    );
    let edit = must(compile_affine_weight_edit_v1(
        &head,
        &[row],
        /*maximum_delta_l2*/ 0.0,
    ));
    assert_eq!(edit.parameters, head.parameters);
    assert_eq!(edit.delta_l2, 0.0);
}
