use super::*;
use pretty_assertions::assert_eq;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn model() -> Result<qvi::Model, qvi::Error> {
    qvi::Model::from_parameters(std::array::from_fn(|i| 0.025 * ((i % 17) as f64 - 8.0)))
}

fn input() -> HcsnQviInitialInputV1 {
    HcsnQviInitialInputV1 {
        source_digest: Digest32::of_bytes(b"initial-state-synthetic-test-input"),
        features: [0.17, -0.31, 0.48, 0.22, -0.63],
    }
}

fn parameters() -> [f64; HCSN_QVI_INITIAL_ENCODER_PARAMETERS_V1] {
    std::array::from_fn(|i| 0.03 * ((i % 13) as f64 - 6.0))
}

fn cotangent() -> HcsnQviStateCotangentV1 {
    HcsnQviStateCotangentV1 {
        boundary: std::array::from_fn(|i| 0.07 * (i as f64 - 3.0)),
        active: std::array::from_fn(|i| std::array::from_fn(|j| ((i * 3 + j) as f64 * 0.13).sin())),
        age: std::array::from_fn(|i| std::array::from_fn(|j| ((i + j * 2) as f64 * 0.27).cos())),
        escape: std::array::from_fn(|i| 0.2 * (i as f64 - 4.0)),
    }
}

fn words(state: &qvi::State) -> Vec<f64> {
    state
        .boundary
        .iter()
        .chain(state.active.iter().flatten())
        .chain(state.age.iter().flatten())
        .chain(state.escape.iter())
        .copied()
        .collect()
}

fn objective(state: &qvi::State, bar: &HcsnQviStateCotangentV1) -> f64 {
    state
        .boundary
        .iter()
        .zip(&bar.boundary)
        .chain(
            state
                .active
                .iter()
                .flatten()
                .zip(bar.active.iter().flatten()),
        )
        .chain(state.age.iter().flatten().zip(bar.age.iter().flatten()))
        .chain(state.escape.iter().zip(&bar.escape))
        .map(|(x, g)| x * g)
        .sum()
}

fn close(actual: f64, expected: f64, tolerance: f64) {
    assert!(
        (actual - expected).abs() <= tolerance,
        "actual={actual:.15}, expected={expected:.15}, tolerance={tolerance}"
    );
}

#[test]
fn identity_initialization_and_forward_preserve_the_original_kernel() -> TestResult {
    let model = model()?;
    let encoder = HcsnQviInitialStateEncoderV1::from_parameters(
        HcsnQviInitialLawV1::ResetDeposit,
        [0.0; HCSN_QVI_INITIAL_ENCODER_PARAMETERS_V1],
    )?;
    let initial = encoder.encode(&model, &input())?;
    assert_eq!(words(initial.state()), words(&model.initial_state()?));
    let inputs = [input().features; 16];
    let original = model.forward(&inputs, qvi::TraceMode::Retain)?;
    let adapted = model.forward_from_state(initial.state(), &inputs, qvi::TraceMode::Retain)?;
    assert_eq!(
        (
            original.features,
            original.logits,
            original.event_count,
            original.maximum_mass_error,
            original.minimum_probability,
            words(&original.state)
        ),
        (
            adapted.features,
            adapted.logits,
            adapted.event_count,
            adapted.maximum_mass_error,
            adapted.minimum_probability,
            words(&adapted.state)
        )
    );
    for (left, right) in original.trace.iter().zip(&adapted.trace) {
        assert_eq!(
            (
                words(&left.state),
                left.observations,
                left.drive,
                left.target,
                left.velocity,
                left.events
            ),
            (
                words(&right.state),
                right.observations,
                right.drive,
                right.target,
                right.velocity,
                right.events
            )
        );
    }
    assert_eq!(initial.identity().authority, AuthorityPosture::DENY_ALL);
    Ok(())
}

#[test]
fn conditioned_laws_are_distinct_and_remain_valid_through_actual_qvi_steps() -> TestResult {
    let model = model()?;
    for law in [
        HcsnQviInitialLawV1::ResetDeposit,
        HcsnQviInitialLawV1::FullSimplex,
    ] {
        let encoder = HcsnQviInitialStateEncoderV1::from_parameters(law, parameters())?;
        let mut other = input();
        other.features[0] += 0.7;
        let left = encoder.encode(&model, &input())?;
        let right = encoder.encode(&model, &other)?;
        assert_ne!(words(left.state()), words(right.state()));
        assert_ne!(
            left.identity().features_digest,
            right.identity().features_digest
        );
        if law == HcsnQviInitialLawV1::FullSimplex {
            assert!(left.state().age.iter().flatten().all(|x| *x > 0.0));
            assert!(left.state().escape.iter().all(|x| *x > 0.0));
        }
        let output = model.forward_from_state(
            left.state(),
            &[input().features; 32],
            qvi::TraceMode::Retain,
        )?;
        for step in &output.trace {
            step.state.validate()?;
            for cell in 0..qvi::CELLS {
                assert!(
                    step.state.active[cell]
                        .iter()
                        .chain(step.state.age[cell].iter())
                        .chain(std::iter::once(&step.state.escape[cell]))
                        .all(|x| *x >= 0.0)
                );
                close(
                    step.state.mass(cell),
                    /*expected*/ 1.0,
                    /*tolerance*/ 2e-13,
                );
            }
        }
    }
    Ok(())
}

#[test]
fn pullback_matches_parameter_input_and_model_finite_differences() -> TestResult {
    let model = model()?;
    let values = parameters();
    let bar = cotangent();
    let delta: [f64; HCSN_QVI_INITIAL_ENCODER_PARAMETERS_V1] =
        std::array::from_fn(|i| (i as f64 * 0.31).cos() * 0.07);
    let delta_model: [f64; qvi::PARAMETERS] =
        std::array::from_fn(|i| (i as f64 * 0.19).sin() * 0.11);
    let delta_input = [0.12, -0.21, 0.16, 0.24, -0.33];
    let h = 1e-6;
    for law in [
        HcsnQviInitialLawV1::ResetDeposit,
        HcsnQviInitialLawV1::FullSimplex,
    ] {
        let encoder = HcsnQviInitialStateEncoderV1::from_parameters(law, values)?;
        let initial = encoder.encode(&model, &input())?;
        let gradient = encoder.pullback(&model, &initial, &bar)?;
        let expected = gradient
            .encoder_parameters
            .iter()
            .zip(&delta)
            .chain(gradient.model_parameters.iter().zip(&delta_model))
            .chain(gradient.input_features.iter().zip(&delta_input))
            .map(|(g, d)| g * d)
            .sum::<f64>();
        let mut endpoints = [0.0; 2];
        for (slot, sign) in [-1.0, 1.0].iter().enumerate() {
            let candidate = HcsnQviInitialStateEncoderV1::from_parameters(
                law,
                std::array::from_fn(|i| values[i] + sign * h * delta[i]),
            )?;
            let changed_model = qvi::Model::from_parameters(std::array::from_fn(|i| {
                model.parameters()[i] + sign * h * delta_model[i]
            }))?;
            let mut changed_input = input();
            changed_input.features =
                std::array::from_fn(|i| changed_input.features[i] + sign * h * delta_input[i]);
            endpoints[slot] = objective(
                candidate.encode(&changed_model, &changed_input)?.state(),
                &bar,
            );
        }
        close(
            (endpoints[1] - endpoints[0]) / (2.0 * h),
            expected,
            /*tolerance*/ 2e-8,
        );
        for index in [0, 5, 47, 48, 48 + 6 * 40 + 5, 48 + 6 * 48 + 2, 2399] {
            for (slot, sign) in [-1.0, 1.0].iter().enumerate() {
                let mut changed = values;
                changed[index] += sign * h;
                let candidate = HcsnQviInitialStateEncoderV1::from_parameters(law, changed)?;
                endpoints[slot] = objective(candidate.encode(&model, &input())?.state(), &bar);
            }
            close(
                (endpoints[1] - endpoints[0]) / (2.0 * h),
                gradient.encoder_parameters[index],
                /*tolerance*/ 2e-8,
            );
        }
        assert_eq!(gradient.identity, *initial.identity());
        assert!(
            gradient.model_parameters[..68]
                .iter()
                .chain(gradient.model_parameters[76..].iter())
                .all(|x| *x == 0.0)
        );
    }
    Ok(())
}

#[test]
fn mass_constant_cotangents_annihilate_and_b3_knot_pullbacks_are_continuous() -> TestResult {
    let model = model()?;
    let bar = HcsnQviStateCotangentV1 {
        boundary: [0.0; qvi::CELLS],
        active: [[1.0; qvi::ACTIVE]; qvi::CELLS],
        age: [[1.0; qvi::AGE]; qvi::CELLS],
        escape: [1.0; qvi::CELLS],
    };
    for law in [
        HcsnQviInitialLawV1::ResetDeposit,
        HcsnQviInitialLawV1::FullSimplex,
    ] {
        let encoder = HcsnQviInitialStateEncoderV1::from_parameters(law, parameters())?;
        let gradient = encoder.pullback(&model, &encoder.encode(&model, &input())?, &bar)?;
        assert!(
            gradient
                .encoder_parameters
                .iter()
                .chain(&gradient.model_parameters)
                .chain(&gradient.input_features)
                .all(|x| x.abs() < 1e-12)
        );
    }
    let zero = [0.0; HCSN_QVI_INITIAL_ENCODER_PARAMETERS_V1];
    let encoder =
        HcsnQviInitialStateEncoderV1::from_parameters(HcsnQviInitialLawV1::ResetDeposit, zero)?;
    let bar = cotangent();
    for boundary in [
        -0.425, -0.375, -0.325, -0.275, -0.225, -0.175, -0.125, -0.075,
    ] {
        let p = (boundary - qvi::LOW) / qvi::SPAN;
        let mut parameters = *model.parameters();
        parameters[68] = (p / (1.0 - p)).ln();
        let at_knot = qvi::Model::from_parameters(parameters)?;
        let gradient = encoder.pullback(&at_knot, &encoder.encode(&at_knot, &input())?, &bar)?;
        let h = 1e-6;
        let mut endpoints = [0.0; 2];
        for (slot, sign) in [-1.0, 1.0].iter().enumerate() {
            let mut values = zero;
            values[5] += sign * h;
            let perturbed = HcsnQviInitialStateEncoderV1::from_parameters(
                HcsnQviInitialLawV1::ResetDeposit,
                values,
            )?;
            endpoints[slot] = objective(perturbed.encode(&at_knot, &input())?.state(), &bar);
        }
        close(
            (endpoints[1] - endpoints[0]) / (2.0 * h),
            gradient.encoder_parameters[5],
            /*tolerance*/ 2e-8,
        );
    }
    Ok(())
}

#[test]
fn identities_and_invalid_values_are_checked_without_mutating_the_snapshot() -> TestResult {
    let model = model()?;
    let encoder = HcsnQviInitialStateEncoderV1::from_parameters(
        HcsnQviInitialLawV1::FullSimplex,
        parameters(),
    )?;
    let initial = encoder.encode(&model, &input())?;
    let before = (initial.identity().clone(), words(initial.state()));
    let mut other_source = input();
    other_source.source_digest = Digest32::of_bytes(b"different-source-same-features");
    let other = encoder.encode(&model, &other_source)?;
    assert_eq!(words(other.state()), words(initial.state()));
    assert_ne!(
        other.identity().source_digest,
        initial.identity().source_digest
    );
    let mut invalid_input = input();
    invalid_input.features[2] = f64::NAN;
    assert!(matches!(
        encoder.encode(&model, &invalid_input),
        Err(HcsnQviInitialStateErrorV1::InvalidFeatures)
    ));
    invalid_input = input();
    invalid_input.source_digest = Digest32::ZERO;
    assert!(matches!(
        encoder.encode(&model, &invalid_input),
        Err(HcsnQviInitialStateErrorV1::EmptySourceDigest)
    ));
    let mut invalid_values = parameters();
    invalid_values[100] = f64::INFINITY;
    assert!(matches!(
        HcsnQviInitialStateEncoderV1::from_parameters(
            HcsnQviInitialLawV1::FullSimplex,
            invalid_values
        ),
        Err(HcsnQviInitialStateErrorV1::NonfiniteParameter)
    ));
    let mut changed = parameters();
    changed[2399] += 0.01;
    let changed_encoder =
        HcsnQviInitialStateEncoderV1::from_parameters(HcsnQviInitialLawV1::FullSimplex, changed)?;
    assert!(matches!(
        changed_encoder.pullback(&model, &initial, &cotangent()),
        Err(HcsnQviInitialStateErrorV1::EncoderDrift)
    ));
    let mut changed = *model.parameters();
    changed[165] += 0.01;
    let changed_model = qvi::Model::from_parameters(changed)?;
    assert!(matches!(
        encoder.pullback(&changed_model, &initial, &cotangent()),
        Err(HcsnQviInitialStateErrorV1::ModelDrift)
    ));
    let mut invalid_bar = cotangent();
    invalid_bar.age[3][4] = f64::NEG_INFINITY;
    assert!(matches!(
        encoder.pullback(&model, &initial, &invalid_bar),
        Err(HcsnQviInitialStateErrorV1::InvalidCotangent)
    ));
    let mut invalid_state = initial.state().clone();
    invalid_state.escape[0] = -0.1;
    assert!(matches!(
        model.forward_from_state(&invalid_state, &[input().features], qvi::TraceMode::Omit),
        Err(qvi::Error::InvalidState)
    ));
    assert_eq!(before, (initial.identity().clone(), words(initial.state())));
    Ok(())
}

#[test]
fn finite_extreme_logits_are_normalized_and_affine_overflow_is_rejected() -> TestResult {
    let model = model()?;
    let mut values = [0.0; HCSN_QVI_INITIAL_ENCODER_PARAMETERS_V1];
    for cell in 0..qvi::CELLS {
        values[cell * AFFINE_WIDTH + 5] = if cell % 2 == 0 { 1e300 } else { -1e300 };
        values[BOUNDARY_PARAMETERS + cell * HCSN_QVI_INITIAL_MASSES_V1 * AFFINE_WIDTH + 5] = 1e300;
    }
    let encoder =
        HcsnQviInitialStateEncoderV1::from_parameters(HcsnQviInitialLawV1::FullSimplex, values)?;
    let initial = encoder.encode(&model, &input())?;
    initial.state().validate()?;
    let gradient = encoder.pullback(&model, &initial, &cotangent())?;
    assert!(gradient.encoder_parameters.iter().all(|x| x.is_finite()));
    values[0] = f64::MAX;
    let encoder =
        HcsnQviInitialStateEncoderV1::from_parameters(HcsnQviInitialLawV1::ResetDeposit, values)?;
    let mut large_input = input();
    large_input.features[0] = 4.0;
    assert!(matches!(
        encoder.encode(&model, &large_input),
        Err(HcsnQviInitialStateErrorV1::NumericalFailure)
    ));
    Ok(())
}
