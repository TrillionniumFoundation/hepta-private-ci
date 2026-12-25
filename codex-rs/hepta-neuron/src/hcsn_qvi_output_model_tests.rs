use super::*;
use pretty_assertions::assert_eq;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn parameters(arm: HcsnQviOutputArmV1) -> HcsnQviOutputParametersV1 {
    HcsnQviOutputParametersV1 {
        checkpoint_digest: Digest32::of_bytes(b"synthetic-checkpoint-not-trained"),
        arm,
        observed_fit_mean: std::array::from_fn(|i| if visible(i) { 0.25 } else { 0.0 }),
        encoder_weights: std::array::from_fn(|i| {
            std::array::from_fn(|j| 0.02 * ((i + j) % 9) as f64)
        }),
        encoder_bias: [-0.3, 0.1, 0.0, 0.2, -0.1],
        body: std::array::from_fn(|i| 0.025 * ((i % 17) as f64 - 8.0)),
        initial_boundary: if arm == HcsnQviOutputArmV1::FixedInitial {
            [[0.0; 6]; 8]
        } else {
            std::array::from_fn(|i| std::array::from_fn(|j| 0.03 * ((i + j) as f64 - 6.0)))
        },
        head_weights: std::array::from_fn(|i| {
            std::array::from_fn(|j| 0.04 * ((i * 3 + j) % 11) as f64)
        }),
        head_bias: std::array::from_fn(|i| 0.07 * (i as f64 - 21.0)),
    }
}

fn input() -> HcsnQviObservedImageV1 {
    HcsnQviObservedImageV1 {
        source_digest: Digest32::of_bytes(b"synthetic-observed-image"),
        pixels: std::array::from_fn(|i| {
            if visible(i) {
                (i % 17) as f64 / 16.0
            } else {
                0.0
            }
        }),
    }
}

fn state_words(state: &qvi::State) -> Vec<f64> {
    state
        .boundary
        .iter()
        .chain(state.active.iter().flatten())
        .chain(state.age.iter().flatten())
        .chain(&state.escape)
        .copied()
        .collect()
}

#[test]
fn envelope_preserves_all_float_bits_and_model_identity() -> TestResult {
    for arm in [
        HcsnQviOutputArmV1::FixedInitial,
        HcsnQviOutputArmV1::ConditionedInitial,
    ] {
        let mut values = parameters(arm);
        values.encoder_weights[0][0] = f64::from_bits(/*v*/ 1);
        values.encoder_weights[0][1] = -0.0;
        let model = HcsnQviOutputModelV1::from_parameters(values)?;
        let bytes = model.encode();
        let decoded = HcsnQviOutputModelV1::decode(&bytes)?;
        assert_eq!(decoded.encode(), bytes);
        assert_eq!(decoded.digest(), model.digest());
        assert_eq!(
            decoded
                .parameters()
                .words()
                .map(|v| v.to_bits())
                .collect::<Vec<_>>(),
            model
                .parameters()
                .words()
                .map(|v| v.to_bits())
                .collect::<Vec<_>>()
        );
        let before = model.encode();
        let mut owned_copy = model.parameters().clone();
        owned_copy.body[0] += 0.1;
        let changed = HcsnQviOutputModelV1::from_parameters(owned_copy)?;
        assert_ne!(changed.digest(), model.digest());
        assert_eq!(model.encode(), before);
    }
    Ok(())
}

#[test]
fn malformed_envelopes_and_wrong_observation_profiles_are_rejected() -> TestResult {
    let model =
        HcsnQviOutputModelV1::from_parameters(parameters(HcsnQviOutputArmV1::FixedInitial))?;
    let bytes = model.encode();
    let mut extra = bytes.clone();
    extra.push(0);
    for bad in [&bytes[..bytes.len() - 1], extra.as_slice()] {
        assert_eq!(
            HcsnQviOutputModelV1::decode(bad).err(),
            Some(HcsnQviOutputErrorV1::Envelope)
        );
    }
    for index in [0, 11, 15] {
        let mut changed = bytes.clone();
        changed[index] = 99;
        assert_eq!(
            HcsnQviOutputModelV1::decode(&changed).err(),
            Some(HcsnQviOutputErrorV1::Envelope)
        );
    }
    let mut invalid = model.parameters().clone();
    invalid.head_bias[0] = f64::NAN;
    assert_eq!(
        HcsnQviOutputModelV1::from_parameters(invalid).err(),
        Some(HcsnQviOutputErrorV1::Parameters)
    );
    let mut invalid = model.parameters().clone();
    invalid.observed_fit_mean[1] = 0.1;
    assert_eq!(
        HcsnQviOutputModelV1::from_parameters(invalid).err(),
        Some(HcsnQviOutputErrorV1::Normalization)
    );
    let mut invalid = model.parameters().clone();
    invalid.initial_boundary[0][0] = 0.1;
    assert_eq!(
        HcsnQviOutputModelV1::from_parameters(invalid).err(),
        Some(HcsnQviOutputErrorV1::FixedInitialParameters)
    );
    for (index, value) in [(1, 0.5), (0, f64::INFINITY), (0, -0.1), (0, 1.1)] {
        let mut bad = input();
        bad.pixels[index] = value;
        let snapshot = bad.clone();
        assert_eq!(
            model.infer_at_exit(&bad, /*depth*/ 0).err(),
            Some(HcsnQviOutputErrorV1::Input)
        );
        assert_eq!(bad, snapshot);
    }
    let mut bad = input();
    bad.source_digest = Digest32::ZERO;
    assert_eq!(
        model.infer_at_exit(&bad, /*depth*/ 0).err(),
        Some(HcsnQviOutputErrorV1::Input)
    );
    assert_eq!(
        model.infer_at_exit(&input(), /*depth*/ 1).err(),
        Some(HcsnQviOutputErrorV1::Exit)
    );
    assert_eq!(model.encode(), bytes);
    Ok(())
}

#[test]
fn fixed_and_zero_conditioned_modes_preserve_identity_initialization() -> TestResult {
    let fixed =
        HcsnQviOutputModelV1::from_parameters(parameters(HcsnQviOutputArmV1::FixedInitial))?;
    let mut values = fixed.parameters().clone();
    values.arm = HcsnQviOutputArmV1::ConditionedInitial;
    let conditioned = HcsnQviOutputModelV1::from_parameters(values)?;
    assert_ne!(fixed.digest(), conditioned.digest());
    for depth in HCSN_QVI_OUTPUT_EXITS_V1 {
        let left = fixed.infer_at_exit(&input(), depth)?;
        let right = conditioned.infer_at_exit(&input(), depth)?;
        assert_eq!(
            (
                state_words(&left.state),
                left.features,
                left.logits,
                left.image_u8,
                left.token_probabilities,
                left.initial_identity,
                left.event_count
            ),
            (
                state_words(&right.state),
                right.features,
                right.logits,
                right.image_u8,
                right.token_probabilities,
                right.initial_identity,
                right.event_count
            )
        );
        assert_eq!(
            (left.executed_ticks, left.charged_units, left.authority),
            (depth, 3 + depth, AuthorityPosture::DENY_ALL)
        );
    }
    let zero = fixed.infer_at_exit(&input(), /*depth*/ 0)?;
    assert_eq!(
        state_words(&zero.state),
        state_words(&fixed.model.initial_state()?)
    );
    assert_eq!(
        (&zero.features[..4], zero.readout_sum, zero.event_count),
        (&zero.features[4..], [0.0; 4], [0.0; 8])
    );
    Ok(())
}

#[test]
fn each_exit_matches_the_real_qvi_prefix_and_never_advances_past_it() -> TestResult {
    let model =
        HcsnQviOutputModelV1::from_parameters(parameters(HcsnQviOutputArmV1::ConditionedInitial))?;
    let observed = input();
    let start = model.infer_at_exit(&observed, /*depth*/ 0)?;
    for depth in [16, 32, 64] {
        let original = model.model.forward_from_state(
            &start.state,
            &vec![start.encoded; depth],
            qvi::TraceMode::Retain,
        )?;
        let output = model.infer_at_exit(&observed, depth)?;
        assert_eq!(
            (
                state_words(&output.state),
                output.features,
                output.event_count
            ),
            (
                state_words(&original.state),
                original.features,
                original.event_count
            )
        );
        assert_eq!(
            (output.executed_ticks, output.exit_depth),
            (original.trace.len(), depth)
        );
        assert!(output.maximum_mass_error < 1e-12);
        assert_eq!(output.initial_identity, start.initial_identity);
        for i in 0..64 {
            if visible(i) {
                assert_eq!(output.image[i].to_bits(), observed.pixels[i].to_bits());
            }
        }
        assert!((output.token_probabilities.iter().sum::<f64>() - 1.0).abs() < 1e-14);
        assert!(output.token_probabilities.iter().all(|p| *p > 0.0));
    }
    Ok(())
}

#[test]
fn quantization_uses_even_ties_and_token_generation_keeps_the_full_law() -> TestResult {
    let mut values = parameters(HcsnQviOutputArmV1::FixedInitial);
    values.head_weights = [[0.0; 42]; 8];
    values.head_bias = [0.0; 42];
    let model = HcsnQviOutputModelV1::from_parameters(values)?;
    let mut observed = input();
    observed.pixels[0] = 0.5 / 255.0;
    observed.pixels[2] = 1.5 / 255.0;
    let output = model.infer_at_exit(&observed, /*depth*/ 0)?;
    assert_eq!(
        (output.image_u8[0], output.image_u8[2], output.image_u8[1]),
        (0, 2, 128)
    );
    assert_eq!(output.token_probabilities, [0.1; 10]);
    for i in 0..10 {
        assert_eq!(output.sample_token((i as f64 + 0.5) / 10.0)?, i as u8);
    }
    for bad in [-0.1, 1.0, f64::NAN] {
        assert_eq!(
            output.sample_token(bad).err(),
            Some(HcsnQviOutputErrorV1::RandomVariate)
        );
    }
    Ok(())
}

#[test]
fn token_sampling_skips_zero_mass_and_uses_half_open_cdf_intervals() -> TestResult {
    let model =
        HcsnQviOutputModelV1::from_parameters(parameters(HcsnQviOutputArmV1::FixedInitial))?;
    let mut output = model.infer_at_exit(&input(), /*depth*/ 0)?;
    output.token_probabilities = [0.0, 0.25, 0.0, 0.25, 0.5, 0.0, 0.0, 0.0, 0.0, 0.0];
    let below_one = f64::from_bits(/*v*/ 1.0_f64.to_bits() - 1);
    let results = [0.0, 0.25, 0.5, below_one].map(|value| output.sample_token(value));
    assert_eq!(results, [Ok(1), Ok(3), Ok(4), Ok(4)]);
    output.token_probabilities = [0.0; 10];
    output.token_probabilities[1] = 0.5;
    output.token_probabilities[3] = f64::from_bits(/*v*/ 0.5_f64.to_bits() - 2);
    assert_eq!(output.token_probabilities.iter().sum::<f64>(), below_one);
    assert_eq!(output.sample_token(below_one), Ok(3));
    Ok(())
}

#[test]
fn token_sampling_rejects_invalid_public_probability_words() -> TestResult {
    let model =
        HcsnQviOutputModelV1::from_parameters(parameters(HcsnQviOutputArmV1::FixedInitial))?;
    let mut output = model.infer_at_exit(&input(), /*depth*/ 0)?;
    for probabilities in [[0.0; 10], [0.2; 10], [f64::NAN; 10], [f64::INFINITY; 10]] {
        output.token_probabilities = probabilities;
        assert_eq!(
            output.sample_token(/*unit_uniform*/ 0.0),
            Err(HcsnQviOutputErrorV1::NumericalFailure)
        );
    }
    output.token_probabilities = [0.1; 10];
    output.token_probabilities[0] = -f64::EPSILON;
    output.token_probabilities[1] += 0.1 + f64::EPSILON;
    assert_eq!(
        output.sample_token(/*unit_uniform*/ 0.0),
        Err(HcsnQviOutputErrorV1::NumericalFailure)
    );
    Ok(())
}
