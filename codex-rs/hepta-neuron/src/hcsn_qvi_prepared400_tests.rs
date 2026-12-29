use super::*;
use crate::HcsnQviAllBoundaryControlParametersV2;
use crate::HcsnQviAllBoundaryRouteV2;
use crate::HcsnQviAllBoundarySelectionV2;
use crate::HcsnQviBoundaryOutputModelV2;
use crate::HcsnQviBoundaryOutputParametersV2;
use crate::hcsn_qvi_execution_spy as spy;
use pretty_assertions::assert_eq;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn fixture() -> Result<HcsnQviAllBoundaryControlModelV2, Box<dyn std::error::Error>> {
    let output =
        HcsnQviBoundaryOutputModelV2::from_parameters(HcsnQviBoundaryOutputParametersV2 {
            checkpoint_digest: Digest32::of_bytes(b"prepared400-synthetic-checkpoint"),
            source_checkpoint_digest: Digest32::of_bytes(b"prepared400-synthetic-parent"),
            observed_fit_mean: [0.0; 64],
            encoder_weights: std::array::from_fn(|i| {
                std::array::from_fn(|j| (i + j + 1) as f64 / 1024.0)
            }),
            encoder_bias: [0.1, -0.1, 0.2, -0.2, 0.05],
            body: std::array::from_fn(|i| if i < 20 { 0.7 } else { 0.0 }),
            initial_boundary: std::array::from_fn(|i| {
                std::array::from_fn(|j| (i + j + 1) as f64 / 128.0)
            }),
            head_weights: std::array::from_fn(|i| {
                std::array::from_fn(|j| (i + j + 1) as f64 / 64.0)
            }),
            head_bias: [0.0; 42],
        })?;
    let binding = HcsnQviAllBoundaryControlBindingV2 {
        checkpoint_digest: output.parameters().checkpoint_digest,
        previous_checkpoint_digest: output.parameters().source_checkpoint_digest,
        run_identity_digest: Digest32::of_bytes(b"prepared400-synthetic-run"),
        output_model_digest: output.digest(),
    };
    let parameters = HcsnQviAllBoundaryControlParametersV2 {
        binding,
        driver_raw: [[0.7, -0.3, 0.2, 0.1, -0.2], [-0.6, 0.2, -0.1, 0.3, 0.1]],
        actor_weights: [[0.0; 3]; 15],
        actor_bias: [0.0, 1.0, 0.0],
    };
    Ok(HcsnQviAllBoundaryControlModelV2::from_parameters(
        output, parameters, binding,
    )?)
}

fn observed() -> HcsnQviObservedImageV1 {
    let mut pixels = [0.0; 64];
    pixels[0] = 0.75;
    pixels[2] = 0.25;
    HcsnQviObservedImageV1 {
        source_digest: Digest32::of_bytes(b"prepared400-observed-input"),
        pixels,
    }
}

fn flat_words(state: &hcsn_qvi::State) -> Vec<u64> {
    state
        .boundary
        .iter()
        .chain(state.active.iter().flatten())
        .chain(state.age.iter().flatten())
        .chain(&state.escape)
        .map(|value| value.to_bits())
        .collect()
}

fn request(owner: &HcsnQviPrepared400V1<'_>) -> HcsnQviPrepared400RequestV1 {
    HcsnQviPrepared400RequestV1 {
        expected: owner.binding(),
        route_codes: vec![1, 2],
        caller_declared_root_tests: 4,
        token_uniform: 0.6,
    }
}

#[test]
fn prepared400_all_routes_and_declared_costs_reuse_one_full_carry_and_one_head() -> TestResult {
    use HcsnQviAllBoundaryRouteV2::A;
    use HcsnQviAllBoundaryRouteV2::AA;
    use HcsnQviAllBoundaryRouteV2::AB;
    use HcsnQviAllBoundaryRouteV2::B;
    use HcsnQviAllBoundaryRouteV2::BA;
    use HcsnQviAllBoundaryRouteV2::BB;
    use HcsnQviAllBoundaryRouteV2::Emit;
    let model = fixture()?;
    let before = (model.encode(), model.output_model().encode());
    let routes: [(HcsnQviAllBoundaryRouteV2, &[u8]); 7] = [
        (Emit, &[]),
        (A, &[1]),
        (B, &[2]),
        (AA, &[1, 1]),
        (AB, &[1, 2]),
        (BA, &[2, 1]),
        (BB, &[2, 2]),
    ];
    for (route, codes) in routes {
        let baseline = model.infer_static(&observed(), route, /*token_uniform*/ 0.6)?;
        let initial = model
            .output_model()
            .infer_at_exit(&observed(), /*depth*/ 0)?;
        for tests in 0..=4 {
            spy::take();
            let owner = model.prepare_observed(&observed())?;
            let mut expected_features = [0.0; 15];
            expected_features[..8].copy_from_slice(&initial.boundary_features);
            expected_features[8..13].copy_from_slice(&initial.encoded);
            expected_features[14] = 37.0 / 38.0;
            assert_eq!(
                (*owner.root_features(), flat_words(owner.cursor.state())),
                (expected_features, flat_words(&initial.state))
            );
            assert_eq!(spy::take(), [1, 0, 0, 0]);
            let mut plan = request(&owner);
            plan.route_codes = codes.to_vec();
            plan.caller_declared_root_tests = tests;
            let actual = owner.finish(&plan)?;
            assert_eq!(spy::take(), [0, 16 * codes.len(), 1, 0]);
            assert_eq!(
                flat_words(&actual.initial_state),
                flat_words(&initial.state)
            );
            assert_eq!(
                flat_words(&actual.output.state),
                flat_words(&baseline.output.state)
            );
            assert_eq!(
                (
                    actual.output.encoded,
                    actual.output.logits,
                    actual.output.token_probabilities,
                    actual.output.image,
                    actual.output.image_u8,
                    actual.output.event_count
                ),
                (
                    baseline.output.encoded,
                    baseline.output.logits,
                    baseline.output.token_probabilities,
                    baseline.output.image,
                    baseline.output.image_u8,
                    baseline.output.event_count
                )
            );
            assert_eq!(
                (
                    &actual.output.initial_identity,
                    actual.output.source_digest,
                    actual.output.input_digest,
                    actual.output.maximum_mass_error,
                    &actual.route,
                    actual.token
                ),
                (
                    &baseline.output.initial_identity,
                    baseline.output.source_digest,
                    baseline.output.input_digest,
                    baseline.output.maximum_mass_error,
                    &baseline.route,
                    baseline.token
                )
            );
            assert_eq!(
                (
                    actual.caller_declared_root_tests,
                    actual.charged_units,
                    actual.remaining_units,
                    actual.initialization_calls,
                    actual.paired_head_calls,
                    actual.legacy_actor_calls,
                    actual.linear_critic_calls,
                    actual.authority
                ),
                (
                    tests,
                    baseline.charged_units + tests,
                    39 - baseline.charged_units - tests,
                    1,
                    1,
                    0,
                    0,
                    AuthorityPosture::DENY_ALL
                )
            );
        }
    }
    assert_eq!((model.encode(), model.output_model().encode()), before);
    Ok(())
}

#[test]
fn prepared400_rejects_every_binding_component_before_new_physics() -> TestResult {
    let model = fixture()?;
    let before = (model.encode(), model.output_model().encode());
    for component in 0..7 {
        spy::take();
        let owner = model.prepare_observed(&observed())?;
        let mut plan = request(&owner);
        let bad = Digest32::of_bytes(b"wrong-binding");
        match component {
            0 => plan.expected.control_digest = bad,
            1 => plan.expected.model_binding.checkpoint_digest = bad,
            2 => plan.expected.model_binding.previous_checkpoint_digest = bad,
            3 => plan.expected.model_binding.run_identity_digest = bad,
            4 => plan.expected.model_binding.output_model_digest = bad,
            5 => plan.expected.source_digest = bad,
            6 => plan.expected.input_digest = bad,
            _ => unreachable!(),
        }
        assert_eq!(
            owner.finish(&plan).err(),
            Some(HcsnQviPrepared400ErrorV1::Binding)
        );
        assert_eq!(spy::take(), [1, 0, 0, 0]);
    }
    assert_eq!((model.encode(), model.output_model().encode()), before);
    Ok(())
}

#[test]
fn prepared400_invalid_routes_costs_and_uniforms_never_run_ticks_or_heads() -> TestResult {
    let model = fixture()?;
    for route in [vec![0], vec![1, 0], vec![2, 2, 2], vec![3], vec![255]] {
        spy::take();
        let owner = model.prepare_observed(&observed())?;
        let mut plan = request(&owner);
        plan.route_codes = route;
        assert_eq!(
            owner.finish(&plan).err(),
            Some(HcsnQviPrepared400ErrorV1::Route)
        );
        assert_eq!(spy::take(), [1, 0, 0, 0]);
    }
    for count in [5, usize::MAX] {
        spy::take();
        let owner = model.prepare_observed(&observed())?;
        let mut plan = request(&owner);
        plan.caller_declared_root_tests = count;
        assert_eq!(
            owner.finish(&plan).err(),
            Some(HcsnQviPrepared400ErrorV1::Budget)
        );
        assert_eq!(spy::take(), [1, 0, 0, 0]);
    }
    for uniform in [-0.1, 1.0, f64::NAN, f64::INFINITY] {
        spy::take();
        let owner = model.prepare_observed(&observed())?;
        let mut plan = request(&owner);
        plan.token_uniform = uniform;
        assert_eq!(
            owner.finish(&plan).err(),
            Some(HcsnQviPrepared400ErrorV1::RandomVariate)
        );
        assert_eq!(spy::take(), [1, 0, 0, 0]);
    }
    Ok(())
}

#[test]
fn prepared400_bad_observations_are_rejected_before_initialization() -> TestResult {
    let model = fixture()?;
    for index in 0..5 {
        let mut input = observed();
        match index {
            0 => input.source_digest = Digest32::ZERO,
            1 => input.pixels[0] = f64::NAN,
            2 => input.pixels[0] = -0.1,
            3 => input.pixels[0] = 1.1,
            4 => input.pixels[1] = 0.5,
            _ => unreachable!(),
        }
        spy::take();
        assert_eq!(
            model.prepare_observed(&input).err(),
            Some(HcsnQviPrepared400ErrorV1::Output(
                HcsnQviBoundaryOutputErrorV2::Input
            ))
        );
        assert_eq!(spy::take(), [0; 4]);
    }
    Ok(())
}

#[test]
fn prepared400_input_binding_preserves_words_and_captured_input_cannot_change() -> TestResult {
    let model = fixture()?;
    let mut input = observed();
    let positive = model.prepare_observed(&input)?;
    let plan = request(&positive);
    input.pixels[1] = -0.0;
    let negative = model.prepare_observed(&input)?;
    assert_ne!(
        positive.binding().input_digest,
        negative.binding().input_digest
    );
    assert_eq!(positive.root_features(), negative.root_features());
    assert_eq!(
        negative.finish(&plan).err(),
        Some(HcsnQviPrepared400ErrorV1::Binding)
    );
    input.pixels[0] = 0.125;
    assert_eq!(input.pixels[0], 0.125);
    let actual = positive.finish(&plan)?;
    let reference = model.infer_static(
        &observed(),
        HcsnQviAllBoundaryRouteV2::AB,
        /*token_uniform*/ 0.6,
    )?;
    assert_eq!(
        (actual.output.image, flat_words(&actual.output.state)),
        (reference.output.image, flat_words(&reference.output.state))
    );
    assert_eq!(actual.output.image[0], 0.75);
    Ok(())
}

#[test]
fn prepared400_retains_old_cap38_control_and_uses_no_old_actor() -> TestResult {
    let model = fixture()?;
    spy::take();
    let old = model.infer_controlled(
        &observed(),
        HcsnQviAllBoundarySelectionV2::Greedy,
        /*token_uniform*/ 0.6,
    )?;
    assert_eq!(spy::take(), [1, 32, 1, 3]);
    assert_eq!(
        (old.charged_units, old.remaining_units, old.controller_calls),
        (38, 0, 3)
    );
    let owner = model.prepare_observed(&observed())?;
    let mut plan = request(&owner);
    plan.route_codes = vec![1, 1];
    let new = owner.finish(&plan)?;
    assert_eq!(spy::take(), [1, 32, 1, 0]);
    assert_eq!((new.charged_units, new.remaining_units), (39, 0));
    assert_eq!(
        (new.output.image_u8, flat_words(&new.output.state)),
        (old.output.image_u8, flat_words(&old.output.state))
    );
    Ok(())
}
