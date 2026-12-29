//! Authored mechanism fixtures, not evidence of an actual Encoder/tape.
use super::super::TaskFeatureIdentityV1;
use super::super::TaskHeadPullbackShapeV1;
use super::super::task_head_pullback_feature_digest_v1;
use super::*;
use pretty_assertions::assert_eq;

#[path = "task_feature_layout_binding_tests.rs"]
mod binding;

fn must<T, E: std::fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("layout fixture: {error:?}"),
    }
}
fn point(value: f64) -> Interval {
    must(Interval::point(value))
}
fn contains(actual: Interval, lower: f64, upper: f64) {
    assert!(actual.lower <= lower && upper <= actual.upper, "{actual:?}");
}
fn words() -> Vec<f32> {
    let mut words = vec![0.0; 2049];
    words[0] = 1.0;
    words[513] = 1.0;
    words[1536] = 1.0;
    words[1537] = 1.0;
    words
}
fn parent(words: Vec<f32>, seeds: Vec<Interval>) -> TaskHeadPullbackProgressV1 {
    // This child test alone can build a synthetic retained progress. Production
    // callers cannot set these fields; NDU tests use the actual public Head.
    let hash = Digest32::of_bytes(b"layout-mechanism-fixture");
    TaskHeadPullbackProgressV1 {
        started: true,
        completed: true,
        binding: Some(TaskHeadPullbackBindingV1 {
            profile: "node-anchored-finite-erf80-cf64-normal64-v1",
            manifest_sha256: hash,
            feature_identity: TaskFeatureIdentityV1 {
                encoder_sha256: hash.to_string(),
                checkpoint_revision: "a".repeat(/*n*/ 40),
                preprocess_sha256: hash.to_string(),
                generation: 1,
                scope_id: "layout-fixture".into(),
                purpose: "research".into(),
                revocation_epoch: 0,
            },
            feature_words_digest: must(task_head_pullback_feature_digest_v1(
                &words, /*present_mask*/ 3,
            )),
            present_mask: 3,
            seed_digest: hash,
            shape: TaskHeadPullbackShapeV1 {
                width: 2049,
                state_width: 1,
                rank: 1,
                tasks: 2,
                gate_bias: 2050,
                down_start: 2051,
                up_start: 4100,
                task_start: 6149,
                task_bias: 10247,
                parameters: 10249,
            },
            mode: "SHADOW_ONLY",
            authority: "DENY_ALL",
        }),
        input_words: words,
        inputs: seeds,
        ..TaskHeadPullbackProgressV1::default()
    }
}
fn request(parent: &TaskHeadPullbackProgressV1) -> TaskFeatureLayoutRequestV1 {
    let binding = parent.binding().unwrap();
    let hash = Digest32::of_bytes(b"declared-training-row");
    TaskFeatureLayoutRequestV1 {
        producer_receipt_digest: hash,
        source_split_digest: hash,
        pair_digest: hash,
        text_record_digest: hash,
        image_record_digest: hash,
        split: TaskFeatureLayoutSplitV1::Training,
        head_manifest_digest: binding.manifest_sha256,
        head_seed_digest: binding.seed_digest,
        feature_words_digest: binding.feature_words_digest,
    }
}
fn run(parent: &TaskHeadPullbackProgressV1) -> TaskFeatureLayoutPullbackProgressV1 {
    let mut output = TaskFeatureLayoutPullbackProgressV1::default();
    must(parent.feature_layout_pullback_v1(&request(parent), &mut output, &mut || true));
    assert!(output.completed() && output.first_error().is_none());
    assert_eq!(output.text_cotangents().len(), 512);
    assert_eq!(output.image_cotangents().len(), 512);
    output
}

#[test]
fn every_layout_block_contributes_with_both_abs_signs_and_shared_dot_products() {
    let mut seeds = vec![Interval::zero(); 2049];
    for (index, value) in [
        (0, 2.0),
        (512, -3.0),
        (1024, 5.0),
        (1536, 7.0),
        (1, -1.0),
        (513, 3.0),
        (1025, 2.0),
        (1537, 4.0),
        (2048, 11.0),
    ] {
        seeds[index] = point(value);
    }
    let parent = parent(words(), seeds);
    let output = run(&parent);
    contains(
        output.text_cotangents()[0],
        /*lower*/ 9.0,
        /*upper*/ 9.0,
    );
    contains(
        output.image_cotangents()[0],
        /*lower*/ 6.0,
        /*upper*/ 6.0,
    );
    contains(
        output.text_cotangents()[1],
        /*lower*/ 8.0,
        /*upper*/ 8.0,
    );
    contains(
        output.image_cotangents()[1],
        /*lower*/ 7.0,
        /*upper*/ 7.0,
    );
    assert_eq!(
        output.anchors()[0].branch,
        TaskFeatureLayoutAbsBranchV1::Positive
    );
    assert_eq!(
        output.anchors()[1].branch,
        TaskFeatureLayoutAbsBranchV1::Negative
    );
    assert!(
        output.text_cotangents()[2..]
            .iter()
            .all(|x| *x == Interval::zero())
    );
    assert!(
        output.image_cotangents()[2..]
            .iter()
            .all(|x| *x == Interval::zero())
    );
    assert_eq!(output.binding().unwrap().authority, "DENY_ALL");
}

#[test]
fn nonpoint_seeds_keep_extreme_coordinates_instead_of_using_midpoints() {
    let mut seeds = vec![Interval::zero(); 2049];
    for (index, lower, upper) in [
        (0, 1.0, 2.0),
        (512, -3.0, -2.0),
        (1024, 3.0, 5.0),
        (1536, 1.0, 4.0),
        (2048, -1.0, 1.0),
    ] {
        seeds[index] = must(Interval::checked(lower, upper));
    }
    let output = run(&parent(words(), seeds));
    contains(
        output.text_cotangents()[0],
        /*lower*/ 2.0,
        /*upper*/ 6.0,
    );
    contains(
        output.image_cotangents()[0],
        /*lower*/ -5.0,
        /*upper*/ 3.0,
    );
    assert!(output.text_cotangents()[0].upper - output.text_cotangents()[0].lower >= 4.0);
}

#[test]
fn stored_product_and_dot_residuals_are_retained_without_changing_the_derivative() {
    let mut input = words();
    input[1024] = 0.25;
    input[2048] = 0.5;
    let mut seeds = vec![Interval::zero(); 2049];
    seeds[2048] = point(/*value*/ 2.0);
    let output = run(&parent(input, seeds));
    contains(
        output.anchors()[0].product_residual,
        /*lower*/ 0.25,
        /*upper*/ 0.25,
    );
    contains(
        output.dot_residual().unwrap(),
        /*lower*/ 0.25,
        /*upper*/ 0.25,
    );
    contains(
        output.image_cotangents()[0],
        /*lower*/ 2.0,
        /*upper*/ 2.0,
    );
    contains(
        output.text_cotangents()[1],
        /*lower*/ 2.0,
        /*upper*/ 2.0,
    );
    // These deliberately displaced test anchors define an extension; they do
    // not claim an external producer really executed this fixture.
}

#[test]
fn exact_zero_seed_is_legal_at_every_abs_boundary_and_keeps_signed_input_zero() {
    let mut input = words();
    input[2] = -0.0;
    let parent = parent(input.clone(), vec![Interval::zero(); 2049]);
    let output = run(&parent);
    assert!(
        output
            .text_cotangents()
            .iter()
            .all(|x| *x == Interval::zero())
    );
    assert!(
        output
            .image_cotangents()
            .iter()
            .all(|x| *x == Interval::zero())
    );
    assert_eq!(
        output.anchors()[2].branch,
        TaskFeatureLayoutAbsBranchV1::ZeroInactive
    );
    assert_eq!(output.input_words()[2].to_bits(), (-0.0_f32).to_bits());
    assert_eq!(parent.input_words(), input.as_slice());
}

#[test]
fn actual_zero_abs_rejects_nonzero_seed_even_for_distinct_normal_operands() {
    for seed in [
        point(/*value*/ 1.0),
        must(Interval::checked(/*lower*/ -1.0, /*upper*/ 1.0)),
    ] {
        let mut input = words();
        input[2] = f32::from_bits(/*v*/ 0x0080_0001);
        input[514] = f32::MIN_POSITIVE;
        // Their exact difference is subnormal; the retained backend abs is zero.
        input[1538] = 0.0;
        let mut seeds = vec![Interval::zero(); 2049];
        seeds[1538] = seed;
        let parent = parent(input, seeds);
        let mut output = TaskFeatureLayoutPullbackProgressV1::default();
        assert_eq!(
            parent.feature_layout_pullback_v1(&request(&parent), &mut output, &mut || true),
            Err(Error::UnresolvedBranch)
        );
        assert_eq!(output.anchors().len(), 2);
        assert_eq!(output.input_words().len(), 2049);
        assert_eq!(output.input_cotangents()[1538], seed);
        assert!(!output.completed());
    }
}

#[test]
fn zero_abs_with_distinct_operands_and_strict_zero_seed_stays_inactive() {
    let mut input = words();
    input[2] = f32::from_bits(/*v*/ 0x0080_0001);
    input[514] = f32::MIN_POSITIVE;
    let output = run(&parent(input, vec![Interval::zero(); 2049]));
    assert_eq!(
        output.anchors()[2].branch,
        TaskFeatureLayoutAbsBranchV1::ZeroInactive
    );
    contains(
        output.anchors()[2].signed_difference_residual,
        -f64::from(f32::from_bits(/*v*/ 1)),
        -f64::from(f32::from_bits(/*v*/ 1)),
    );
}

#[test]
fn dyadic_finite_difference_of_the_declared_scalar_matches_both_coordinates() {
    let mut seeds = vec![Interval::zero(); 2049];
    for (index, value) in [
        (0, 2.0),
        (512, -3.0),
        (1024, 5.0),
        (1536, 7.0),
        (2048, 11.0),
    ] {
        seeds[index] = point(value);
    }
    let output = run(&parent(words(), seeds));
    let scalar =
        |t: f64, i: f64| 2.0 * t - 3.0 * i + 5.0 * t * i + 7.0 * (t - i).abs() + 11.0 * t * i;
    let h = 1.0 / 16.0;
    let dt = (scalar(1.0 + h, /*i*/ 0.0) - scalar(1.0 - h, /*i*/ 0.0)) / (2.0 * h);
    let di = (scalar(/*t*/ 1.0, h) - scalar(/*t*/ 1.0, -h)) / (2.0 * h);
    contains(output.text_cotangents()[0], dt, dt);
    contains(output.image_cotangents()[0], di, di);
}

#[test]
fn arithmetic_failure_preserves_complete_anchor_pass_and_reverse_prefix() {
    let mut input = words();
    input[519] = 1.0;
    input[1543] = 1.0;
    let mut seeds = vec![Interval::zero(); 2049];
    seeds[7] = point(f64::MAX);
    seeds[1031] = point(f64::MAX);
    let parent = parent(input, seeds);
    let mut output = TaskFeatureLayoutPullbackProgressV1::default();
    assert_eq!(
        parent.feature_layout_pullback_v1(&request(&parent), &mut output, &mut || true),
        Err(Error::UnresolvedArithmetic)
    );
    assert_eq!(output.anchors().len(), 512);
    assert_eq!(output.text_cotangents().len(), 7);
    assert_eq!(output.image_cotangents().len(), 7);
    assert!(output.dot_residual().is_some());
    assert!(!output.completed());
}

#[test]
fn cancellation_keeps_the_first_incomplete_anchor_prefix_and_rejects_reuse() {
    let parent = parent(words(), vec![Interval::zero(); 2049]);
    let request = request(&parent);
    let mut output = TaskFeatureLayoutPullbackProgressV1::default();
    let mut calls = 0;
    assert_eq!(
        parent.feature_layout_pullback_v1(&request, &mut output, &mut || {
            calls += 1;
            calls < 70
        }),
        Err(Error::Interrupted)
    );
    assert_eq!(output.anchors().len(), 2);
    assert_eq!(output.input_words().len(), 2049);
    assert_eq!(output.first_error(), Some(Error::Interrupted));
    assert_eq!(
        parent.feature_layout_pullback_v1(&request, &mut output, &mut || true),
        Err(Error::ReusedAttempt)
    );
    assert_eq!(output.anchors().len(), 2);
}

#[test]
fn caught_checkpoint_unwind_keeps_prefix_and_a_nonrecoverable_attempt() {
    let parent = parent(words(), vec![Interval::zero(); 2049]);
    let request = request(&parent);
    let mut output = TaskFeatureLayoutPullbackProgressV1::default();
    let mut calls = 0;
    let caught = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        let _ = parent.feature_layout_pullback_v1(&request, &mut output, &mut || {
            calls += 1;
            assert_ne!(calls, 70, "fixed public checkpoint unwind");
            true
        });
    }));
    assert!(caught.is_err());
    assert_eq!(output.first_error(), Some(Error::Unwound));
    assert_eq!(output.anchors().len(), 2);
    assert_eq!(output.input_words().len(), 2049);
    assert_eq!(
        parent.feature_layout_pullback_v1(&request, &mut output, &mut || true),
        Err(Error::ReusedAttempt)
    );
    assert!(!output.completed());
}
