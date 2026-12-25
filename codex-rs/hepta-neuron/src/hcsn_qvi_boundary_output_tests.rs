use super::*;
use crate::HcsnQviOutputArmV1;
use crate::HcsnQviOutputErrorV1;
use crate::HcsnQviOutputModelV1;
use crate::HcsnQviOutputParametersV1;
use pretty_assertions::assert_eq;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn parameters() -> HcsnQviBoundaryOutputParametersV2 {
    let mut p = HcsnQviBoundaryOutputParametersV2 {
        checkpoint_digest: Digest32::of_bytes(b"untrained-all-boundary-fixture"),
        source_checkpoint_digest: Digest32::of_bytes(b"untrained-origin"),
        observed_fit_mean: [0.0; 64],
        encoder_weights: [[0.0; 5]; 64],
        encoder_bias: [0.0; 5],
        body: [0.0; 76],
        initial_boundary: [[0.0; 6]; 8],
        head_weights: std::array::from_fn(|i| {
            std::array::from_fn(|j| if i == j { 1.0 } else { 0.0 })
        }),
        head_bias: [0.0; 42],
    };
    p.body[68..76].copy_from_slice(&[-1.0, -0.8, -0.6, -0.4, 0.4, 0.6, 0.8, 1.0]);
    p.encoder_weights[0][0] = 0.5;
    p
}

fn input() -> HcsnQviObservedImageV1 {
    let mut pixels = [0.0; 64];
    pixels[0] = 1.0;
    HcsnQviObservedImageV1 {
        source_digest: Digest32::of_bytes(b"observed-only-boundary-fixture"),
        pixels,
    }
}

fn legacy(
    p: &HcsnQviBoundaryOutputParametersV2,
) -> Result<HcsnQviOutputModelV1, HcsnQviOutputErrorV1> {
    HcsnQviOutputModelV1::from_parameters(HcsnQviOutputParametersV1 {
        checkpoint_digest: p.checkpoint_digest,
        arm: HcsnQviOutputArmV1::ConditionedInitial,
        observed_fit_mean: p.observed_fit_mean,
        encoder_weights: p.encoder_weights,
        encoder_bias: p.encoder_bias,
        body: p.body,
        initial_boundary: p.initial_boundary,
        head_weights: p.head_weights,
        head_bias: p.head_bias,
    })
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
fn exact_codec_preserves_original_words_and_rejects_version_alias_and_bad_origins() -> TestResult {
    let mut p = parameters();
    p.head_bias[41] = -0.0;
    p.head_bias[40] = f64::from_bits(/*v*/ 1);
    let model = HcsnQviBoundaryOutputModelV2::from_parameters(p.clone())?;
    let bytes = model.encode();
    let loaded = HcsnQviBoundaryOutputModelV2::decode(&bytes)?;
    assert_eq!(
        (loaded.encode(), loaded.digest(), loaded.parameters()),
        (bytes.clone(), model.digest(), &p)
    );
    let old = legacy(&p)?;
    assert_eq!(
        HcsnQviOutputModelV1::decode(&bytes).err(),
        Some(HcsnQviOutputErrorV1::Envelope)
    );
    assert_eq!(
        HcsnQviBoundaryOutputModelV2::decode(&old.encode()).err(),
        Some(HcsnQviBoundaryOutputErrorV2::Envelope)
    );
    for offset in [0, 11, 15] {
        let mut bad = bytes.clone();
        bad[offset] = 255;
        assert_eq!(
            HcsnQviBoundaryOutputModelV2::decode(&bad).err(),
            Some(HcsnQviBoundaryOutputErrorV2::Envelope)
        );
    }
    for start in [16, 48] {
        let mut bad = bytes.clone();
        bad[start..start + 32].fill(/*value*/ 0);
        assert_eq!(
            HcsnQviBoundaryOutputModelV2::decode(&bad).err(),
            Some(HcsnQviBoundaryOutputErrorV2::Parameters)
        );
    }
    let mut extra = bytes.clone();
    extra.push(/*value*/ 0);
    assert!(HcsnQviBoundaryOutputModelV2::decode(&extra).is_err());
    assert!(HcsnQviBoundaryOutputModelV2::decode(&bytes[..bytes.len() - 1]).is_err());
    for bad in [f64::NAN, f64::INFINITY, 16.01] {
        let mut changed = p.clone();
        changed.initial_boundary[0][0] = bad;
        assert_eq!(
            HcsnQviBoundaryOutputModelV2::from_parameters(changed).err(),
            Some(HcsnQviBoundaryOutputErrorV2::Parameters)
        );
    }
    Ok(())
}

#[test]
fn zero_exit_realizes_all_eight_direct_features_without_reusing_upper_duplicates() -> TestResult {
    let mut p = parameters();
    let weights: [f64; 8] = std::array::from_fn(|i| 0.3 + 0.01 * i as f64);
    let bias: [f64; 8] = std::array::from_fn(|i| 0.1 * (i as f64 - 3.5));
    for i in 0..8 {
        p.initial_boundary[i][0] = 2.0 * weights[i];
        p.initial_boundary[i][5] = 2.0 * bias[i] - p.body[68 + i];
    }
    let model = HcsnQviBoundaryOutputModelV2::from_parameters(p.clone())?;
    let output = model.infer_at_exit(&input(), /*depth*/ 0)?;
    let expected: [f64; 8] =
        std::array::from_fn(|i| (output.encoded[0] * weights[i] + bias[i]).tanh());
    assert!(
        output
            .boundary_features
            .iter()
            .zip(expected)
            .all(|(a, b)| (a - b).abs() < 2e-14)
    );
    assert_eq!(&output.logits[..8], output.boundary_features.as_slice());
    assert_eq!(
        (
            output.executed_ticks,
            output.charged_units,
            output.authority
        ),
        (0, 3, AuthorityPosture::DENY_ALL)
    );
    let old = legacy(&p)?.infer_at_exit(&input(), /*depth*/ 0)?;
    assert_eq!(old.initial_identity, output.initial_identity);
    assert_eq!(&old.features[..4], &output.boundary_features[4..]);
    assert_eq!(&old.features[4..], &output.boundary_features[4..]);
    assert!((old.features[0] - output.boundary_features[0]).abs() > 0.1);
    assert!(output.maximum_mass_error < 1e-12);
    Ok(())
}

#[test]
fn positive_prefix_retains_the_actual_physical_law_but_reads_all_current_boundaries() -> TestResult
{
    let p = parameters();
    let model = HcsnQviBoundaryOutputModelV2::from_parameters(p.clone())?;
    let old = legacy(&p)?;
    let input = input();
    let original = model.encode();
    let initial = model.infer_at_exit(&input, /*depth*/ 0)?;
    for depth in [16, 32, 64] {
        let output = model.infer_at_exit(&input, depth)?;
        let previous = old.infer_at_exit(&input, depth)?;
        assert_eq!(
            (
                state_words(&output.state),
                output.event_count,
                output.maximum_mass_error
            ),
            (
                state_words(&previous.state),
                previous.event_count,
                previous.maximum_mass_error
            )
        );
        assert_eq!(
            output.boundary_features,
            output
                .state
                .boundary
                .map(|b| 2.0 * (b - qvi::LOW) / qvi::SPAN - 1.0)
        );
        assert_eq!(
            (
                output.exit_depth,
                output.executed_ticks,
                output.charged_units
            ),
            (depth, depth, 3 + depth)
        );
        assert_ne!(state_words(&output.state), state_words(&initial.state));
        assert!((output.token_probabilities.iter().sum::<f64>() - 1.0).abs() < 1e-13);
    }
    assert_eq!((model.encode(), model.parameters()), (original, &p));
    Ok(())
}

#[test]
fn rejected_inputs_and_quantized_sampling_keep_the_independent_profile_contract() -> TestResult {
    let p = parameters();
    let model = HcsnQviBoundaryOutputModelV2::from_parameters(p.clone())?;
    let mut observed = input();
    observed.pixels[0] = 0.5 / 255.0;
    observed.pixels[2] = 1.5 / 255.0;
    let output = model.infer_at_exit(&observed, /*depth*/ 0)?;
    assert_eq!(
        (output.image_u8[0], output.image_u8[2], output.image_u8[1]),
        (0, 2, 128)
    );
    assert_eq!(
        (
            output.sample_token(/*unit_uniform*/ 0.0)?,
            output.sample_token(f64::from_bits(1.0_f64.to_bits() - 1))?
        ),
        (0, 9)
    );
    for u in [-0.1, 1.0, f64::NAN] {
        assert!(output.sample_token(u).is_err());
    }
    let original = model.encode();
    assert_eq!(
        model.infer_at_exit(&observed, /*depth*/ 1).err(),
        Some(HcsnQviBoundaryOutputErrorV2::Exit)
    );
    observed.pixels[1] = 0.5;
    assert_eq!(
        model.infer_at_exit(&observed, /*depth*/ 0).err(),
        Some(HcsnQviBoundaryOutputErrorV2::Input)
    );
    let mut bad_mean = p;
    bad_mean.observed_fit_mean[1] = 0.5;
    assert_eq!(
        HcsnQviBoundaryOutputModelV2::from_parameters(bad_mean).err(),
        Some(HcsnQviBoundaryOutputErrorV2::Normalization)
    );
    assert_eq!(model.encode(), original);
    Ok(())
}

#[test]
fn explicit_two_driver_cursor_retains_complete_carry_and_initial_identity() -> TestResult {
    let mut p = parameters();
    p.body[..20].fill(/*value*/ 0.7);
    let model = HcsnQviBoundaryOutputModelV2::from_parameters(p)?;
    let observed = input();
    let mut cursor = model.start_cursor(&observed)?;
    let initial = cursor.clone().finish()?;
    let driver_a = [0.65, -0.3, 0.2, 0.1, -0.1];
    let driver_b = [-0.55, 0.2, -0.1, -0.2, 0.3];
    let mut expected = initial.state.clone();
    let mut events = [0.0; 8];
    for driver in [driver_a, driver_b] {
        for _ in 0..16 {
            let tick = model.model.step(&expected, driver)?;
            expected = tick.state;
            for (total, value) in events.iter_mut().zip(tick.events) {
                *total += value;
            }
        }
    }
    cursor.advance_to(/*depth*/ 16, driver_a)?;
    let mid_state = state_words(cursor.state());
    cursor.advance_to(/*depth*/ 32, driver_b)?;
    assert_ne!(mid_state, state_words(cursor.state()));
    assert_eq!(cursor.depth(), 32);
    let readout = cursor.readout();
    let output = cursor.finish()?;
    assert_eq!(
        (
            state_words(&output.state),
            output.event_count,
            output.initial_identity,
            output.encoded,
            output.boundary_features,
            output.executed_ticks,
            output.charged_units,
        ),
        (
            state_words(&expected),
            events,
            initial.initial_identity,
            initial.encoded,
            readout,
            32,
            35,
        )
    );
    let mut reset = model.start_cursor(&observed)?;
    reset.advance_to(/*depth*/ 16, driver_b)?;
    assert_ne!(state_words(reset.state()), state_words(&output.state));
    let held = model.infer_at_exit(&observed, /*depth*/ 32)?;
    assert_ne!(state_words(&held.state), state_words(&output.state));
    Ok(())
}

#[test]
fn invalid_cursor_advance_leaves_the_entire_terminal_output_unchanged() -> TestResult {
    let model = HcsnQviBoundaryOutputModelV2::from_parameters(parameters())?;
    let mut cursor = model.start_cursor(&input())?;
    cursor.advance_to(/*depth*/ 32, cursor.encoded())?;
    let before = cursor.clone().finish()?;
    for depth in [1, 16, 65] {
        assert_eq!(
            cursor.advance_to(depth, cursor.encoded()).err(),
            Some(HcsnQviBoundaryOutputErrorV2::Exit)
        );
    }
    let mut invalid = cursor.encoded();
    invalid[4] = f64::NAN;
    assert_eq!(
        cursor.advance_to(/*depth*/ 64, invalid).err(),
        Some(HcsnQviBoundaryOutputErrorV2::Input)
    );
    let after = cursor.finish()?;
    assert_eq!(
        (
            state_words(&after.state),
            after.event_count,
            after.maximum_mass_error,
            after.initial_identity,
            after.input_digest,
            after.logits,
            after.image_u8,
            after.executed_ticks,
            after.charged_units,
        ),
        (
            state_words(&before.state),
            before.event_count,
            before.maximum_mass_error,
            before.initial_identity,
            before.input_digest,
            before.logits,
            before.image_u8,
            before.executed_ticks,
            before.charged_units,
        )
    );
    Ok(())
}
