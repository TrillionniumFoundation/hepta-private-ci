use super::*;
use pretty_assertions::assert_eq;
use serde_json::json;

#[path = "task_head_pullback_numeric_tests.rs"]
mod numeric;

fn must<T, E: fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("pullback fixture: {error:?}"),
    }
}
fn point(value: f64) -> TaskHeadPullbackIntervalV1 {
    must(TaskHeadPullbackIntervalV1::point(value))
}
fn contains(value: TaskHeadPullbackIntervalV1, expected: f64) {
    assert!(
        value.lower <= expected && expected <= value.upper,
        "{value:?} excludes {expected}"
    );
    assert!(
        value.upper - value.lower < 1e-8,
        "fixed small fixture lost precision: {value:?}"
    );
}
fn weights() -> Vec<f32> {
    let mut values = vec![0.0; 29]; // d=5, state=1, r=1, K=2.
    values[5] = 7.0; // Present, pinned state coefficient; zero_state_only ignores it.
    values[17] = 1.0;
    values
}
fn load(values: &[f32], temperature: f64) -> LoadedTaskHeadV1 {
    let bytes: Vec<u8> = values
        .iter()
        .flat_map(|value| value.to_le_bytes())
        .collect();
    let header = json!({
        "schema":"hepta.native-task-head.v1", "numeric_profile":"f32-io-f64-accum-gelu-erf-v1",
        "state_contract":"zero_state_only", "mode":"SHADOW_ONLY", "authority":"DENY_ALL",
        "feature_layout":"concat-text-image-product-absolute-difference-cosine-v1",
        "feature_identity":{"encoder_sha256":Digest32::of_bytes(b"test-encoder").to_string(),
            "checkpoint_revision":"a".repeat(40),
            "preprocess_sha256":Digest32::of_bytes(b"test-preprocess").to_string(),
            "generation":1,"scope_id":"pullback-test","purpose":"research","revocation_epoch":0},
        "width":5,"state_width":1,"adapter_rank":1,"task_count":2,"required_present_mask":3,
        "temperature":temperature,"confidence_threshold":0.75,
        "source_head_manifest_sha256":Digest32::of_bytes(b"source-manifest").to_string(),
        "source_head_weights_sha256":Digest32::of_bytes(b"source-weights").to_string(),
        "weights_sha256":Digest32::of_bytes(&bytes).to_string(),"weights_bytes":bytes.len()
    });
    let manifest = must(serde_json::to_vec(&header));
    must(LoadedTaskHeadV1::from_artifact(
        &manifest,
        &bytes,
        Digest32::of_bytes(&manifest),
    ))
}
fn seed(head: &LoadedTaskHeadV1, input: &[f32]) -> TaskHeadPullbackSeedV1 {
    TaskHeadPullbackSeedV1 {
        manifest_sha256: head.manifest_sha256(),
        feature_words_digest: must(task_head_pullback_feature_digest_v1(input, 3)),
        present_mask: 3,
        logits: vec![point(1.0), point(0.0)],
        probabilities: vec![point(0.0); 2],
    }
}
fn run(
    head: &LoadedTaskHeadV1,
    input: &[f32],
    seed: &TaskHeadPullbackSeedV1,
) -> TaskHeadPullbackProgressV1 {
    let mut output = TaskHeadPullbackProgressV1::default();
    must(head.continuous_pullback_v1(
        input,
        head.feature_identity(),
        3,
        seed,
        &mut output,
        &mut || true,
    ));
    assert!(output.started() && output.completed() && output.first_error().is_none());
    output
}

#[test]
fn balanced_down_zero_gelu_retains_native_and_all_parameter_coordinates() {
    let mut values = weights();
    values[7] = 1.0;
    values[8] = 1.0;
    values[12] = 2.0;
    let head = load(&values, 1.0);
    let input = [1.0, -1.0, 0.0, 0.0, 0.0];
    let request = seed(&head, &input);
    let native = must(head.predict(&input, head.feature_identity(), 3));
    let output = run(&head, &input, &request);
    let s = head.continuous_pullback_shape_v1();
    assert_eq!(
        output.binding().unwrap().profile,
        "node-anchored-finite-erf80-cf64-normal64-v1"
    );
    assert_eq!(
        (
            s.gate_bias,
            s.down_start,
            s.up_start,
            s.task_start,
            s.task_bias,
            s.parameters
        ),
        (6, 7, 12, 17, 27, 29)
    );
    let retained = output.native_prediction().unwrap();
    assert_eq!(
        retained
            .task_logits
            .iter()
            .map(|x| x.to_bits())
            .collect::<Vec<_>>(),
        native
            .task_logits
            .iter()
            .map(|x| x.to_bits())
            .collect::<Vec<_>>()
    );
    assert_eq!(
        retained
            .task_probabilities
            .iter()
            .map(|x| x.to_bits())
            .collect::<Vec<_>>(),
        native
            .task_probabilities
            .iter()
            .map(|x| x.to_bits())
            .collect::<Vec<_>>()
    );
    assert_eq!(retained.gate.to_bits(), native.gate.to_bits());
    assert_eq!(
        (retained.mode, retained.authority),
        ("SHADOW_ONLY", "DENY_ALL")
    );
    assert_eq!(output.input_words(), &input);
    assert_eq!(
        (output.anchors().len(), output.activations().len()),
        (14, 2)
    );
    assert_eq!(output.probability_residuals().len(), 2);
    let mut expected = [0.0; 29];
    expected[7] = 0.5;
    expected[8] = -0.5;
    expected[17] = 1.0;
    expected[18] = -1.0;
    expected[27] = 1.0;
    for (actual, expected) in output.parameter_cotangents().iter().zip(expected) {
        contains(*actual, expected);
    }
    for (actual, expected) in output
        .input_cotangents()
        .iter()
        .zip([1.5, 0.5, 0.0, 0.0, 0.0])
    {
        contains(*actual, expected);
    }
    assert_eq!(head.weights, values);
    let mut output = output;
    assert_eq!(
        head.continuous_pullback_v1(
            &input,
            head.feature_identity(),
            3,
            &request,
            &mut output,
            &mut || true
        ),
        Err(TaskHeadPullbackErrorV1::ReusedAttempt)
    );
}

#[test]
fn positive_and_negative_constant_erf_tails_use_full_gelu_derivative() {
    for down in [10.0, -10.0] {
        let mut values = weights();
        values[7] = down;
        values[12] = 0.25;
        let head = load(&values, 1.0);
        let input = [1.0, 0.0, 0.0, 0.0, 0.0];
        let output = run(&head, &input, &seed(&head, &input));
        assert_eq!(
            output.activations()[1].branch,
            TaskHeadPullbackBranchV1::ErfConstantTail
        );
        let gradient = output.parameter_cotangents();
        if down > 0.0 {
            contains(gradient[0], 5.0 / 8.0);
            contains(gradient[6], 5.0 / 8.0);
            contains(gradient[7], 1.0 / 8.0);
            contains(gradient[12], 5.0);
            contains(gradient[17], 9.0 / 4.0);
            contains(output.input_cotangents()[0], 9.0 / 4.0);
            // Independent exact dyadic central differences of this declared
            // constant-tail extension; no native rounding or libm is differentiated.
            let h = 1.0 / 16.0;
            let up_value = |u: f64| 1.0 + 0.5 * u * 10.0;
            let input_value = |x: f64| x + 0.5 * 0.25 * 10.0 * x;
            let down_value = |d: f64| 1.0 + 0.5 * 0.25 * d;
            contains(
                gradient[12],
                (up_value(0.25 + h) - up_value(0.25 - h)) / (2.0 * h),
            );
            contains(
                gradient[7],
                (down_value(10.0 + h) - down_value(10.0 - h)) / (2.0 * h),
            );
            contains(
                output.input_cotangents()[0],
                (input_value(1.0 + h) - input_value(1.0 - h)) / (2.0 * h),
            );
        } else {
            for index in [0, 6, 7, 12] {
                contains(gradient[index], 0.0);
            }
            contains(gradient[17], 1.0);
            contains(output.input_cotangents()[0], 1.0);
        }
        assert_eq!(gradient[5], point(0.0));
    }
}

#[test]
fn real_softmax_seed_has_correct_scale_and_does_not_differentiate_hard_class() {
    let mut values = weights();
    values[17] = 0.0;
    let head = load(&values, 2.0);
    let input = [1.0, 0.0, 0.0, 0.0, 0.0];
    let mut request = seed(&head, &input);
    request.logits.fill(point(0.0));
    request.probabilities = vec![point(1.0), point(0.0)];
    let output = run(&head, &input, &request);
    contains(output.real_probabilities()[0], 0.5);
    contains(output.real_probabilities()[1], 0.5);
    contains(output.effective_logit_seeds()[0], 1.0 / 8.0);
    contains(output.effective_logit_seeds()[1], -1.0 / 8.0);
    contains(output.parameter_cotangents()[27], 1.0 / 8.0);
    contains(output.parameter_cotangents()[28], -1.0 / 8.0);
    assert_eq!(output.native_prediction().unwrap().predicted_class, 0); // Native tie rule only.
    assert!(!output.native_prediction().unwrap().accepted); // No derivative for this boolean.
    request.probabilities.fill(point(1.0));
    let same = run(&head, &input, &request);
    for value in same.effective_logit_seeds() {
        contains(*value, 0.0);
    }
}

#[test]
fn invalid_seed_identity_mask_and_shape_fail_without_completed_pullback() {
    let head = load(&weights(), 1.0);
    let input = [1.0, 0.0, 0.0, 0.0, 0.0];
    for case in 0..6 {
        let mut request = seed(&head, &input);
        let mut identity = head.feature_identity().clone();
        let expected = match case {
            0 => {
                request.manifest_sha256 = Digest32::of_bytes(b"other");
                TaskHeadPullbackErrorV1::Binding
            }
            1 => {
                request.feature_words_digest = Digest32::of_bytes(b"other");
                TaskHeadPullbackErrorV1::Binding
            }
            2 => {
                request.present_mask = 1;
                TaskHeadPullbackErrorV1::Binding
            }
            3 => {
                request.logits.pop();
                TaskHeadPullbackErrorV1::Shape
            }
            4 => {
                request.logits[0] = point(65_537.0);
                TaskHeadPullbackErrorV1::CotangentRange
            }
            _ => {
                identity.generation += 1;
                TaskHeadPullbackErrorV1::Native(TaskHeadError::FeatureIdentityMismatch)
            }
        };
        let mut output = TaskHeadPullbackProgressV1::default();
        assert_eq!(
            head.continuous_pullback_v1(&input, &identity, 3, &request, &mut output, &mut || true),
            Err(expected)
        );
        assert_eq!(output.first_error(), Some(expected));
        assert!(!output.completed() && output.parameter_cotangents().is_empty());
    }
    assert_eq!(
        task_head_pullback_feature_digest_v1(&vec![0.0; 4097], 3),
        Err(TaskHeadPullbackErrorV1::Shape)
    );
}

#[test]
fn strict_profile_can_reject_an_original_valid_subnormal_without_changing_native_api() {
    let input = [0.0; 5];
    let mut values = weights();
    values[5] = f32::from_bits(1);
    let head = load(&values, 1.0); // Subnormal is in the original, ignored state payload.
    assert!(head.predict(&input, head.feature_identity(), 3).is_ok());
    let mut output = TaskHeadPullbackProgressV1::default();
    assert_eq!(
        head.continuous_pullback_v1(
            &input,
            head.feature_identity(),
            3,
            &seed(&head, &input),
            &mut output,
            &mut || true
        ),
        Err(TaskHeadPullbackErrorV1::UnresolvedArithmetic)
    );
    assert!(output.native_prediction().is_none());
    let head = load(&weights(), f64::from_bits(1));
    assert!(head.predict(&input, head.feature_identity(), 3).is_ok());
    let mut output = TaskHeadPullbackProgressV1::default();
    assert_eq!(
        head.continuous_pullback_v1(
            &input,
            head.feature_identity(),
            3,
            &seed(&head, &input),
            &mut output,
            &mut || true
        ),
        Err(TaskHeadPullbackErrorV1::UnresolvedArithmetic)
    );
}

#[test]
fn interruption_after_actual_predict_retains_native_return_and_refuses_reuse() {
    let head = load(&weights(), 1.0);
    let input = [1.0, 0.0, 0.0, 0.0, 0.0];
    let request = seed(&head, &input);
    let mut output = TaskHeadPullbackProgressV1::default();
    let mut calls = 0;
    let result = head.continuous_pullback_v1(
        &input,
        head.feature_identity(),
        3,
        &request,
        &mut output,
        &mut || {
            calls += 1;
            calls == 1
        },
    );
    assert_eq!(result, Err(TaskHeadPullbackErrorV1::Interrupted));
    assert!(output.native_prediction().is_some());
    assert!(output.tape().logits().is_empty() && output.parameter_cotangents().is_empty());
    assert_eq!(output.input_words(), &input);
    assert!(!output.completed());
    assert_eq!(
        head.continuous_pullback_v1(
            &input,
            head.feature_identity(),
            3,
            &request,
            &mut output,
            &mut || true
        ),
        Err(TaskHeadPullbackErrorV1::ReusedAttempt)
    );
}

#[test]
fn checkpoint_unwinds_keep_actual_prefix_and_refuse_reuse() {
    use std::panic::AssertUnwindSafe;
    use std::panic::catch_unwind;

    let head = load(&weights(), 1.0);
    let input = [1.0, 0.0, 0.0, 0.0, 0.0];
    let request = seed(&head, &input);
    let native = must(head.predict(&input, head.feature_identity(), 3));
    let original_weights = head.weights.clone();
    // Callback 1 precedes all reads; 2 follows the actual predict; 5 follows
    // the first down/GELU tape row and precedes the first up row.
    for panic_at in [1, 2, 5] {
        let mut output = TaskHeadPullbackProgressV1::default();
        let mut calls = 0;
        let caught = catch_unwind(AssertUnwindSafe(|| {
            head.continuous_pullback_v1(
                &input,
                head.feature_identity(),
                3,
                &request,
                &mut output,
                &mut || {
                    calls += 1;
                    if calls == panic_at {
                        panic!("injected Head checkpoint unwind");
                    }
                    true
                },
            )
        }));
        let payload = match caught {
            Err(payload) => payload,
            Ok(value) => panic!("checkpoint did not unwind: {value:?}"),
        };
        assert_eq!(
            payload.downcast_ref::<&str>(),
            Some(&"injected Head checkpoint unwind")
        );
        assert_eq!(calls, panic_at);
        assert!(output.started() && !output.completed());
        assert_eq!(output.first_error(), Some(TaskHeadPullbackErrorV1::Unwound));
        if panic_at == 1 {
            assert!(output.binding().is_none());
            assert!(output.input_words().is_empty());
            assert!(output.native_prediction().is_none());
        } else {
            assert!(output.binding().is_some());
            assert_eq!(output.input_words(), &input);
            assert_eq!(output.native_prediction(), Some(&native));
        }
        if panic_at == 5 {
            assert_eq!(output.tape().gate_pre(), Some(0.0));
            assert_eq!(output.tape().gate(), Some(0.5));
            assert_eq!(output.tape().down(), &[0.0]);
            assert_eq!(output.tape().hidden(), &[0.0]);
        } else {
            assert!(output.tape().gate_pre().is_none());
            assert!(output.tape().down().is_empty());
            assert!(output.tape().hidden().is_empty());
        }
        assert!(output.tape().residual().is_empty());
        assert!(output.tape().adapted().is_empty());
        assert!(output.tape().logits().is_empty());
        assert!(output.parameter_cotangents().is_empty());
        assert!(output.input_cotangents().is_empty());
        assert_eq!(head.weights, original_weights);
        assert_eq!(
            head.continuous_pullback_v1(
                &input,
                head.feature_identity(),
                3,
                &request,
                &mut output,
                &mut || panic!("reused attempt reached callback"),
            ),
            Err(TaskHeadPullbackErrorV1::ReusedAttempt)
        );
        assert_eq!(output.first_error(), Some(TaskHeadPullbackErrorV1::Unwound));
        assert!(!output.completed());
    }
}
