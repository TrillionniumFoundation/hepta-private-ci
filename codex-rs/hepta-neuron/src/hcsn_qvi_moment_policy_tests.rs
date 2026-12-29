use super::*;
use crate::HcsnQviObservedImageV1;
use crate::HcsnQviOutputArmV1;
use crate::HcsnQviOutputParametersV1;
use crate::HcsnQviPairedOutputV1;
use pretty_assertions::assert_eq;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn model() -> Result<HcsnQviOutputModelV1, HcsnQviOutputErrorV1> {
    let mut parameters = HcsnQviOutputParametersV1 {
        checkpoint_digest: Digest32::of_bytes(b"untrained-controller-test-model"),
        arm: HcsnQviOutputArmV1::ConditionedInitial,
        observed_fit_mean: [0.0; 64],
        encoder_weights: [[0.0; 5]; 64],
        encoder_bias: [0.0; 5],
        body: [0.0; 76],
        initial_boundary: [[0.0; 6]; 8],
        head_weights: std::array::from_fn(|i| std::array::from_fn(|j| 0.02 * ((i + j) % 7) as f64)),
        head_bias: [0.0; 42],
    };
    parameters.observed_fit_mean[0] = 0.5;
    parameters.encoder_weights[0][0] = 2.0;
    parameters.initial_boundary[0][0] = 1.0;
    HcsnQviOutputModelV1::from_parameters(parameters)
}

fn input() -> HcsnQviObservedImageV1 {
    HcsnQviObservedImageV1 {
        source_digest: Digest32::of_bytes(b"untrained-observed-only-input"),
        pixels: [0.0; 64],
    }
}

fn refresh(policy: &mut HcsnQviVisibleMomentPolicyV1) {
    for index in (0..4).rev() {
        let child = if index == 3 {
            "terminal-Emit".to_owned()
        } else {
            policy.stages[index + 1].digest.to_string()
        };
        let depth = HCSN_QVI_OUTPUT_EXITS_V1[index];
        let model = policy.model_checkpoint_digest;
        let ridge = ["0.1", "1.0", "10.0"][policy.ridge as usize];
        let stage = &mut policy.stages[index];
        stage.target_policy_id = format!("model:{model};depth:{depth};ridge:{ridge};child:{child}");
        let mut bytes = stage.target_policy_id.as_bytes().to_vec();
        for value in stage.words() {
            bytes.extend_from_slice(&value.to_le_bytes());
        }
        stage.digest = Digest32::of_bytes(&bytes);
    }
    policy.digest = Digest32::of_bytes(&policy.encode());
}

fn policy(model: &HcsnQviOutputModelV1, stop_stage: usize) -> HcsnQviVisibleMomentPolicyV1 {
    let stages = std::array::from_fn(|index| {
        let actions = if index == 3 { 1 } else { 2 };
        let mut coefficients = vec![0.0; 416 * actions];
        coefficients[0] = if index < stop_stage { 0.8 } else { 0.2 };
        if actions == 2 {
            coefficients[1] = if index < stop_stage { 0.2 } else { 0.8 };
        }
        Stage {
            target_policy_id: String::new(),
            center: [0.0; 415],
            scale: [1.0; 415],
            coefficients,
            digest: Digest32::ZERO,
        }
    });
    let mut policy = HcsnQviVisibleMomentPolicyV1 {
        model_digest: model.digest(),
        model_checkpoint_digest: model.parameters().checkpoint_digest,
        checkpoint_digest: Digest32::of_bytes(b"untrained-synthetic-policy"),
        ridge: 1,
        stages,
        digest: Digest32::ZERO,
    };
    refresh(&mut policy);
    policy
}

fn output_words(output: &HcsnQviPairedOutputV1) -> Vec<f64> {
    output
        .state
        .boundary
        .iter()
        .chain(output.state.active.iter().flatten())
        .chain(output.state.age.iter().flatten())
        .chain(&output.state.escape)
        .chain(&output.readout_sum)
        .chain(&output.features)
        .chain(&output.logits)
        .chain(&output.token_probabilities)
        .chain(&output.image)
        .chain(&output.event_count)
        .copied()
        .collect()
}

#[test]
fn artifact_roundtrip_preserves_words_and_rejects_binding_profile_chain_and_scale() -> TestResult {
    let model = model()?;
    let mut original = policy(&model, /*stop_stage*/ 3);
    original.stages[0].center[1] = -0.0;
    original.stages[0].coefficients[2] = f64::from_bits(/*v*/ 1);
    refresh(&mut original);
    let bytes = original.encode();
    let loaded = HcsnQviVisibleMomentPolicyV1::decode(&bytes, &model)?;
    assert_eq!(
        (loaded.encode(), loaded.digest()),
        (bytes.clone(), original.digest())
    );
    for offset in [0, 11, 15, 139, 143, 155, 159] {
        let mut bad = bytes.clone();
        bad[offset] = 255;
        assert!(HcsnQviVisibleMomentPolicyV1::decode(&bad, &model).is_err());
    }
    let mut bad = bytes.clone();
    bad[16] ^= 1;
    assert_eq!(
        HcsnQviVisibleMomentPolicyV1::decode(&bad, &model).err(),
        Some(HcsnQviControlErrorV1::ModelBinding)
    );
    let mut bad = original.clone();
    bad.stages[3].center[0] = 0.01;
    assert_eq!(
        HcsnQviVisibleMomentPolicyV1::decode(&bad.encode(), &model).err(),
        Some(HcsnQviControlErrorV1::ChildPolicyBinding)
    );
    let mut bad = original.clone();
    bad.stages[0].scale[0] = 0.0;
    refresh(&mut bad);
    assert_eq!(
        HcsnQviVisibleMomentPolicyV1::decode(&bad.encode(), &model).err(),
        Some(HcsnQviControlErrorV1::Parameters)
    );
    assert!(HcsnQviVisibleMomentPolicyV1::decode(&bytes[..bytes.len() - 1], &model).is_err());
    let mut extra = bytes;
    extra.push(/*value*/ 0);
    assert!(HcsnQviVisibleMomentPolicyV1::decode(&extra, &model).is_err());
    Ok(())
}

#[test]
fn every_controlled_exit_executes_only_its_prefix_and_charges_each_visit_once() -> TestResult {
    let model = model()?;
    let input = input();
    for (stage, depth) in HCSN_QVI_OUTPUT_EXITS_V1.into_iter().enumerate() {
        let frozen = policy(&model, stage);
        let loaded = HcsnQviVisibleMomentPolicyV1::decode(&frozen.encode(), &model)?;
        let result = loaded.infer(&model, &input)?;
        let direct = model.infer_at_exit(&input, depth)?;
        assert_eq!(output_words(&result.output), output_words(&direct));
        assert_eq!(
            (
                &result.output.initial_identity,
                result.output.image_u8,
                result.output.model_digest,
                result.output.input_digest
            ),
            (
                &direct.initial_identity,
                direct.image_u8,
                direct.model_digest,
                direct.input_digest
            )
        );
        assert_eq!(
            (
                result.controller_calls,
                result.head_projection_calls,
                result.decisions.len(),
                result.output.executed_ticks,
                result.output.charged_units
            ),
            (stage + 1, 1, stage + 1, depth, [4, 21, 38, 71][stage])
        );
        for (index, decision) in result.decisions.iter().enumerate() {
            let d = HCSN_QVI_OUTPUT_EXITS_V1[index];
            let terminal = index == stage;
            let cost = if terminal {
                3
            } else {
                1 + HCSN_QVI_OUTPUT_EXITS_V1[index + 1] - d
            };
            let before = 71 - (1 + d + index);
            assert_eq!(
                (
                    decision.depth,
                    decision.action,
                    decision.charged_units,
                    decision.remaining_after
                ),
                (
                    d,
                    if terminal {
                        HcsnQviControlActionV1::Emit
                    } else {
                        HcsnQviControlActionV1::Continue
                    },
                    cost,
                    before - cost
                )
            );
            assert_eq!(decision.visible_features[414], before as f64 / 71.0);
            assert!(decision.legal_actions.iter().all(|allowed| *allowed));
            assert_eq!(
                (&decision.target_policy_id, decision.critic_digest),
                (
                    &loaded.stages[index].target_policy_id,
                    loaded.stages[index].digest
                )
            );
            for (moment, value) in decision.moments.iter().zip(&decision.values) {
                assert_eq!(*value, LOW - moment.ln() / ETA);
            }
        }
    }
    Ok(())
}

#[test]
fn visible_features_match_actual_full_law_readout_and_predecision_resources() -> TestResult {
    let model = model()?;
    let input = input();
    let result = policy(&model, /*stop_stage*/ 3).infer(&model, &input)?;
    for (index, decision) in result.decisions.iter().enumerate() {
        let output = model.infer_at_exit(&input, decision.depth)?;
        let mut expected = Vec::new();
        expected.extend(
            output
                .state
                .boundary
                .map(|b| 2.0 * (b - crate::hcsn_qvi::LOW) / crate::hcsn_qvi::SPAN - 1.0),
        );
        expected.extend(output.state.active.iter().flatten());
        expected.extend(output.state.age.iter().flatten());
        expected.extend(output.state.escape);
        expected.extend(output.features);
        expected.extend(output.encoded);
        expected.push(decision.depth as f64 / 64.0);
        expected.push((70 - decision.depth - index) as f64 / 71.0);
        assert_eq!(decision.visible_features.as_slice(), expected.as_slice());
    }
    Ok(())
}

#[test]
fn clipped_ties_emit_first_and_input_law_alone_can_change_the_action() -> TestResult {
    let model = model()?;
    let input = input();
    let mut frozen = policy(&model, /*stop_stage*/ 1);
    frozen.stages[0].coefficients[..2].copy_from_slice(&[-1.0, -2.0]);
    refresh(&mut frozen);
    let result = frozen.infer(&model, &input)?;
    assert_eq!(
        (result.output.executed_ticks, result.controller_calls),
        (0, 1)
    );
    assert_eq!(
        result.decisions[0].moments,
        vec![(-ETA * (HIGH - LOW)).exp(); 2]
    );
    frozen.stages[0].coefficients[..2].copy_from_slice(&[0.5, 0.5]);
    frozen.stages[0].coefficients[2] = 0.2;
    refresh(&mut frozen);
    let mut changed_input = input.clone();
    changed_input.pixels[0] = 1.0;
    let low = frozen.infer(&model, &input)?;
    let high = frozen.infer(&model, &changed_input)?;
    assert_eq!(
        (low.decisions[0].action, high.decisions[0].action),
        (
            HcsnQviControlActionV1::Emit,
            HcsnQviControlActionV1::Continue
        )
    );
    assert_eq!(
        (low.output.executed_ticks, high.output.executed_ticks),
        (0, 16)
    );
    assert!(low.decisions[0].visible_features[0] < 0.0);
    assert!(high.decisions[0].visible_features[0] > 0.0);
    Ok(())
}

#[test]
fn rejected_binding_or_prediction_preserves_artifacts_and_observed_input() -> TestResult {
    let model = model()?;
    let input = input();
    let frozen = policy(&model, /*stop_stage*/ 1);
    let original_model = model.encode();
    let original_input = input.clone();
    let mut different = model.parameters().clone();
    different.head_bias[0] = 0.125;
    let different = HcsnQviOutputModelV1::from_parameters(different)?;
    assert_eq!(
        frozen.infer(&different, &input).err(),
        Some(HcsnQviControlErrorV1::ModelBinding)
    );
    let mut overflow = frozen;
    overflow.stages[0].scale[0] = f64::MIN_POSITIVE;
    overflow.stages[0].center[0] = 1.0;
    overflow.stages[0].coefficients[2] = f64::MAX;
    refresh(&mut overflow);
    let overflow_bytes = overflow.encode();
    let loaded = HcsnQviVisibleMomentPolicyV1::decode(&overflow_bytes, &model)?;
    assert_eq!(
        loaded.infer(&model, &input).err(),
        Some(HcsnQviControlErrorV1::Prediction)
    );
    assert_eq!(
        (model.encode(), input, loaded.encode()),
        (original_model, original_input, overflow_bytes)
    );
    Ok(())
}

#[test]
fn invalid_cursor_advance_preserves_the_actual_carry() -> TestResult {
    let model = model()?;
    let input = input();
    let mut cursor = model.start_cursor(&input)?;
    cursor.advance_to(/*depth*/ 16)?;
    let before = cursor.clone().finish(/*controller_calls*/ 0)?;
    assert_eq!(
        cursor.advance_to(/*depth*/ 17).err(),
        Some(HcsnQviOutputErrorV1::Exit)
    );
    assert_eq!(
        cursor.advance_to(/*depth*/ 0).err(),
        Some(HcsnQviOutputErrorV1::Exit)
    );
    let after = cursor.finish(/*controller_calls*/ 0)?;
    assert_eq!(
        (
            output_words(&before),
            before.image_u8,
            before.initial_identity
        ),
        (output_words(&after), after.image_u8, after.initial_identity)
    );
    Ok(())
}
