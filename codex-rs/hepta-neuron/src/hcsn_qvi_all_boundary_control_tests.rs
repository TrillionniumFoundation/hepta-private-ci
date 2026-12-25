use super::*;
use crate::HcsnQviBoundaryOutputParametersV2;
use pretty_assertions::assert_eq;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn fixture() -> Result<
    (
        HcsnQviBoundaryOutputModelV2,
        HcsnQviAllBoundaryControlParametersV2,
    ),
    HcsnQviBoundaryOutputErrorV2,
> {
    let output =
        HcsnQviBoundaryOutputModelV2::from_parameters(HcsnQviBoundaryOutputParametersV2 {
            checkpoint_digest: Digest32::of_bytes(b"untrained-all8-control-fixture"),
            source_checkpoint_digest: Digest32::of_bytes(b"untrained-previous-fixture"),
            observed_fit_mean: [0.0; 64],
            encoder_weights: [[0.0; 5]; 64],
            encoder_bias: [0.0; 5],
            body: [0.0; 76],
            initial_boundary: [[0.0; 6]; 8],
            head_weights: [[0.0; 42]; 8],
            head_bias: [0.0; 42],
        })?;
    let p = HcsnQviAllBoundaryControlParametersV2 {
        binding: HcsnQviAllBoundaryControlBindingV2 {
            checkpoint_digest: output.parameters().checkpoint_digest,
            previous_checkpoint_digest: output.parameters().source_checkpoint_digest,
            run_identity_digest: Digest32::of_bytes(b"untrained-run-identity"),
            output_model_digest: output.digest(),
        },
        driver_raw: std::array::from_fn(|i| std::array::from_fn(|j| (i * 5 + j) as f64 / 16.0)),
        actor_weights: std::array::from_fn(|i| std::array::from_fn(|j| (i * 3 + j) as f64 / 64.0)),
        actor_bias: [-0.0, f64::from_bits(/*v*/ 1), 0.25],
    };
    Ok((output, p))
}

#[test]
fn all8_control_codec_preserves_words_and_rejects_legacy_and_changed_profile() -> TestResult {
    let (output, p) = fixture()?;
    let model =
        HcsnQviAllBoundaryControlModelV2::from_parameters(output.clone(), p.clone(), p.binding)?;
    let bytes = model.encode();
    let decoded = HcsnQviAllBoundaryControlModelV2::decode(output.clone(), &bytes, p.binding)?;
    assert_eq!(
        (
            decoded.encode(),
            decoded.digest(),
            decoded.parameters(),
            decoded.output_model().encode()
        ),
        (bytes.clone(), model.digest(), &p, output.encode())
    );
    for offset in [7, 11, 15, 147, 151, 155, 159, 167, 175, 183] {
        let mut invalid = bytes.clone();
        invalid[offset] ^= 1;
        assert_eq!(
            HcsnQviAllBoundaryControlModelV2::decode(output.clone(), &invalid, p.binding).err(),
            Some(HcsnQviAllBoundaryControlErrorV2::Envelope)
        );
    }
    let mut legacy = bytes.clone();
    legacy[..8].copy_from_slice(b"HCSNC001");
    assert_eq!(
        HcsnQviAllBoundaryControlModelV2::decode(output.clone(), &legacy, p.binding).err(),
        Some(HcsnQviAllBoundaryControlErrorV2::Envelope)
    );
    assert!(
        HcsnQviAllBoundaryControlModelV2::decode(
            output.clone(),
            &bytes[..bytes.len() - 1],
            p.binding
        )
        .is_err()
    );
    let mut extra = bytes;
    extra.push(/*value*/ 0);
    assert!(HcsnQviAllBoundaryControlModelV2::decode(output, &extra, p.binding).is_err());
    Ok(())
}

#[test]
fn all8_control_requires_exact_external_and_inner_bindings_and_finite_parameters() -> TestResult {
    let (output, p) = fixture()?;
    let model =
        HcsnQviAllBoundaryControlModelV2::from_parameters(output.clone(), p.clone(), p.binding)?;
    for offset in [16, 48, 80, 112] {
        let mut changed = model.encode();
        changed[offset] ^= 1;
        assert_eq!(
            HcsnQviAllBoundaryControlModelV2::decode(output.clone(), &changed, p.binding).err(),
            Some(HcsnQviAllBoundaryControlErrorV2::Binding)
        );
    }
    let mut changed_output = output.parameters().clone();
    changed_output.head_bias[0] = 1.0;
    assert_eq!(
        HcsnQviAllBoundaryControlModelV2::decode(
            HcsnQviBoundaryOutputModelV2::from_parameters(changed_output)?,
            &model.encode(),
            p.binding
        )
        .err(),
        Some(HcsnQviAllBoundaryControlErrorV2::Binding)
    );
    let mut no_origin = p.clone();
    no_origin.binding.run_identity_digest = Digest32::ZERO;
    assert_eq!(
        HcsnQviAllBoundaryControlModelV2::from_parameters(
            output.clone(),
            no_origin.clone(),
            no_origin.binding
        )
        .err(),
        Some(HcsnQviAllBoundaryControlErrorV2::Binding)
    );
    for bad in [f64::NAN, f64::INFINITY, 16.01] {
        let mut changed = p.clone();
        changed.driver_raw[1][4] = bad;
        assert_eq!(
            HcsnQviAllBoundaryControlModelV2::from_parameters(output.clone(), changed, p.binding)
                .err(),
            Some(HcsnQviAllBoundaryControlErrorV2::Parameters)
        );
    }
    Ok(())
}

fn driven_fixture() -> Result<HcsnQviAllBoundaryControlModelV2, Box<dyn std::error::Error>> {
    let (output, mut p) = fixture()?;
    let mut inner = output.parameters().clone();
    inner.body[..20].fill(/*value*/ 0.7);
    inner.encoder_weights[0][0] = 0.5;
    inner.head_weights =
        std::array::from_fn(|i| std::array::from_fn(|j| (i + j + 1) as f64 / 64.0));
    let output = HcsnQviBoundaryOutputModelV2::from_parameters(inner)?;
    p.binding.output_model_digest = output.digest();
    p.driver_raw = [[0.7, -0.3, 0.2, 0.1, -0.2], [-0.6, 0.2, -0.1, 0.3, 0.1]];
    p.actor_weights = [[0.0; 3]; 15];
    p.actor_bias = [0.0; 3];
    let binding = p.binding;
    Ok(HcsnQviAllBoundaryControlModelV2::from_parameters(
        output, p, binding,
    )?)
}

fn observed() -> crate::HcsnQviObservedImageV1 {
    let mut pixels = [0.0; 64];
    pixels[0] = 0.75;
    crate::HcsnQviObservedImageV1 {
        source_digest: Digest32::of_bytes(b"observed-synthetic-all8"),
        pixels,
    }
}

fn flat(state: &crate::hcsn_qvi::State) -> Vec<f64> {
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
fn sampled_all_seven_routes_match_actual_static_carry_with_exact_controller_costs() -> TestResult {
    use HcsnQviAllBoundaryRouteV2::A;
    use HcsnQviAllBoundaryRouteV2::AA;
    use HcsnQviAllBoundaryRouteV2::AB;
    use HcsnQviAllBoundaryRouteV2::B;
    use HcsnQviAllBoundaryRouteV2::BA;
    use HcsnQviAllBoundaryRouteV2::BB;
    use HcsnQviAllBoundaryRouteV2::Emit;
    let model = driven_fixture()?;
    for (route, uniforms, generations) in [
        (Emit, [0.1, 0.9], 0),
        (A, [0.5, 0.1], 1),
        (B, [0.9, 0.1], 1),
        (AA, [0.5, 0.5], 2),
        (AB, [0.5, 0.9], 2),
        (BA, [0.9, 0.5], 2),
        (BB, [0.9, 0.9], 2),
    ] {
        let dynamic = model.infer_controlled(
            &observed(),
            HcsnQviAllBoundarySelectionV2::Sampled {
                policy_uniforms: uniforms,
            },
            /*token_uniform*/ 0.6,
        )?;
        let fixed = model.infer_static(&observed(), route, /*token_uniform*/ 0.6)?;
        assert_eq!(
            (
                flat(&dynamic.output.state),
                dynamic.output.logits,
                dynamic.output.image_u8,
                dynamic.output.initial_identity,
                dynamic.output.event_count,
                dynamic.token,
                dynamic.route
            ),
            (
                flat(&fixed.output.state),
                fixed.output.logits,
                fixed.output.image_u8,
                fixed.output.initial_identity,
                fixed.output.event_count,
                fixed.token,
                fixed.route
            )
        );
        assert_eq!(
            (
                dynamic.controller_calls,
                dynamic.charged_units,
                dynamic.remaining_units,
                dynamic.output.executed_ticks,
                dynamic.initialization_calls,
                dynamic.paired_head_calls
            ),
            (
                generations + 1,
                4 + 17 * generations,
                34 - 17 * generations,
                16 * generations,
                1,
                1
            )
        );
        assert_eq!(
            (
                fixed.controller_calls,
                fixed.charged_units,
                fixed.decisions.len()
            ),
            (0, 3 + 16 * generations, 0)
        );
        for (g, decision) in dynamic.decisions.iter().enumerate() {
            assert_eq!(
                (
                    decision.generation,
                    decision.actor_features[13],
                    decision.actor_features[14],
                    decision.budget_before_controller
                ),
                (g, g as f64 / 2.0, (37 - 17 * g) as f64 / 38.0, 37 - 17 * g)
            );
            assert_eq!(
                decision.actor_features[..8],
                decision
                    .state_before
                    .boundary
                    .map(|b| 2.0 * (b - crate::hcsn_qvi::LOW) / crate::hcsn_qvi::SPAN - 1.0)
            );
            if g == 2 {
                assert_eq!(
                    (decision.action, decision.probabilities),
                    (HcsnQviAllBoundaryActionV2::Emit, [1.0, 0.0, 0.0])
                );
            }
        }
        assert_eq!(
            dynamic.authority,
            codex_hepta_types::AuthorityPosture::DENY_ALL
        );
    }
    Ok(())
}

#[test]
fn greedy_current_generation_controls_actual_zero_one_or_two_refinement_prefixes() -> TestResult {
    let model = driven_fixture()?;
    for generations in 0..3 {
        let mut p = model.parameters().clone();
        p.actor_bias = if generations == 0 {
            [1.0, 0.0, 0.0]
        } else {
            [0.0, 1.0, 0.0]
        };
        p.actor_weights[13][0] = if generations == 1 { 4.0 } else { 0.0 };
        let binding = p.binding;
        let selected = HcsnQviAllBoundaryControlModelV2::from_parameters(
            model.output_model().clone(),
            p,
            binding,
        )?;
        let result = selected.infer_controlled(
            &observed(),
            HcsnQviAllBoundarySelectionV2::Greedy,
            /*token_uniform*/ 0.2,
        )?;
        assert_eq!(
            (
                result.route.len(),
                result.controller_calls,
                result.output.executed_ticks,
                result.charged_units,
                result.paired_head_calls
            ),
            (
                generations,
                generations + 1,
                16 * generations,
                4 + 17 * generations,
                1
            )
        );
        assert_eq!(
            result.decisions.last().map(|d| d.action),
            Some(HcsnQviAllBoundaryActionV2::Emit)
        );
        if generations > 0 {
            assert_ne!(
                flat(&result.decisions[0].state_before),
                flat(&result.output.state)
            );
        }
    }
    Ok(())
}

#[test]
fn unused_random_variates_and_missing_pixels_are_rejected_without_model_mutation() -> TestResult {
    let model = driven_fixture()?;
    let before = (model.encode(), model.output_model().encode());
    for invalid in [-0.1, 1.0, f64::NAN, f64::INFINITY] {
        assert_eq!(
            model
                .infer_controlled(
                    &observed(),
                    HcsnQviAllBoundarySelectionV2::Sampled {
                        policy_uniforms: [0.1, invalid]
                    },
                    /*token_uniform*/ 0.5
                )
                .err(),
            Some(HcsnQviAllBoundaryControlErrorV2::RandomVariate)
        );
        assert_eq!(
            model
                .infer_static(&observed(), HcsnQviAllBoundaryRouteV2::Emit, invalid)
                .err(),
            Some(HcsnQviAllBoundaryControlErrorV2::RandomVariate)
        );
    }
    let mut hidden = observed();
    hidden.pixels[1] = 0.5;
    assert_eq!(
        model
            .infer_controlled(
                &hidden,
                HcsnQviAllBoundarySelectionV2::Greedy,
                /*token_uniform*/ 0.5
            )
            .err(),
        Some(HcsnQviAllBoundaryControlErrorV2::Output(
            HcsnQviBoundaryOutputErrorV2::Input
        ))
    );
    assert_eq!((model.encode(), model.output_model().encode()), before);
    Ok(())
}
