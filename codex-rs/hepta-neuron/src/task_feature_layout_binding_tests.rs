use super::*;
use pretty_assertions::assert_eq;

#[test]
fn request_must_bind_the_actual_head_manifest_seed_and_feature_words() {
    let parent = parent(words(), vec![Interval::zero(); 2049]);
    for field in 0..3 {
        let mut request = request(&parent);
        let wrong = Digest32::of_bytes(b"wrong");
        match field {
            0 => request.head_manifest_digest = wrong,
            1 => request.head_seed_digest = wrong,
            _ => request.feature_words_digest = wrong,
        }
        let mut output = TaskFeatureLayoutPullbackProgressV1::default();
        assert_eq!(
            parent.feature_layout_pullback_v1(&request, &mut output, &mut || true),
            Err(Error::Binding)
        );
        assert!(output.input_words().is_empty());
        assert!(!output.completed());
    }
}

#[test]
fn every_declared_custody_digest_must_be_nonzero() {
    let parent = parent(words(), vec![Interval::zero(); 2049]);
    for field in 0..5 {
        let mut request = request(&parent);
        let zero = Digest32::ZERO;
        match field {
            0 => request.producer_receipt_digest = zero,
            1 => request.source_split_digest = zero,
            2 => request.pair_digest = zero,
            3 => request.text_record_digest = zero,
            _ => request.image_record_digest = zero,
        }
        let mut output = TaskFeatureLayoutPullbackProgressV1::default();
        assert_eq!(
            parent.feature_layout_pullback_v1(&request, &mut output, &mut || true),
            Err(Error::Binding)
        );
        assert!(output.binding().is_none());
    }
}

#[test]
fn parent_completion_mask_and_both_exact_lengths_are_required() {
    for field in 0..5 {
        let mut parent = parent(words(), vec![Interval::zero(); 2049]);
        let request = request(&parent);
        match field {
            0 => parent.completed = false,
            1 => parent.binding.as_mut().unwrap().present_mask = 1,
            2 => parent.binding.as_mut().unwrap().shape.width = 2048,
            3 => {
                parent.input_words.pop();
            }
            _ => {
                parent.inputs.pop();
            }
        }
        let mut output = TaskFeatureLayoutPullbackProgressV1::default();
        assert!(
            parent
                .feature_layout_pullback_v1(&request, &mut output, &mut || true)
                .is_err()
        );
        assert!(output.input_words().is_empty());
        assert!(!output.completed());
    }
}

#[test]
fn retained_words_are_rehashed_without_replaying_a_head_or_encoder() {
    let mut parent = parent(words(), vec![Interval::zero(); 2049]);
    let request = request(&parent);
    parent.input_words[0] = 0.5; // Only this private child fixture can mutate it.
    let mut output = TaskFeatureLayoutPullbackProgressV1::default();
    assert_eq!(
        parent.feature_layout_pullback_v1(&request, &mut output, &mut || true),
        Err(Error::ReplayMismatch)
    );
    assert_eq!(output.input_words()[0], 0.5);
    assert!(output.binding().is_none());
}

#[test]
fn original_normal_only_numeric_guards_reject_nonfinite_and_subnormal_words() {
    for value in [f32::NAN, f32::INFINITY, f32::from_bits(/*v*/ 1)] {
        let mut input = words();
        input[3] = value;
        let parent = parent(input, vec![Interval::zero(); 2049]);
        let mut output = TaskFeatureLayoutPullbackProgressV1::default();
        assert!(
            parent
                .feature_layout_pullback_v1(&request(&parent), &mut output, &mut || true)
                .is_err()
        );
        assert_eq!(output.input_words()[3].to_bits(), value.to_bits());
        assert!(output.anchors().is_empty());
    }
}

#[test]
fn malformed_interval_endpoints_are_not_repaired_by_midpoint_or_clipping() {
    for seed in [
        Interval {
            lower: 2.0,
            upper: 1.0,
        },
        Interval {
            lower: f64::NAN,
            upper: 1.0,
        },
        Interval {
            lower: 0.0,
            upper: f64::INFINITY,
        },
        Interval {
            lower: f64::from_bits(/*v*/ 1),
            upper: f64::from_bits(/*v*/ 1),
        },
    ] {
        let mut seeds = vec![Interval::zero(); 2049];
        seeds[0] = seed;
        let parent = parent(words(), seeds);
        let mut output = TaskFeatureLayoutPullbackProgressV1::default();
        assert_eq!(
            parent.feature_layout_pullback_v1(&request(&parent), &mut output, &mut || true),
            Err(Error::UnresolvedArithmetic)
        );
        assert_eq!(
            output.input_cotangents()[0].lower.to_bits(),
            seed.lower.to_bits()
        );
        assert!(output.text_cotangents().is_empty());
    }
}

#[test]
fn negative_abs_and_positive_abs_for_equal_operands_fail_the_stored_operation_contract() {
    for actual in [-0.0_f32, -1.0, 1.0] {
        let mut input = words();
        input[1538] = actual; // t_2 == i_2 == 0, so positive is also impossible.
        let parent = parent(input, vec![Interval::zero(); 2049]);
        let mut output = TaskFeatureLayoutPullbackProgressV1::default();
        assert_eq!(
            parent.feature_layout_pullback_v1(&request(&parent), &mut output, &mut || true),
            Err(Error::ReplayMismatch)
        );
        assert_eq!(output.anchors().len(), 2);
    }
}

#[test]
fn split_and_source_rows_survive_unchanged_and_equal_word_hashes_are_not_a_tape() {
    let parent = parent(words(), vec![Interval::zero(); 2049]);
    let mut training = TaskFeatureLayoutPullbackProgressV1::default();
    let train = request(&parent);
    must(parent.feature_layout_pullback_v1(&train, &mut training, &mut || true));
    let mut validation = TaskFeatureLayoutPullbackProgressV1::default();
    let mut valid = train.clone();
    valid.split = TaskFeatureLayoutSplitV1::Validation;
    valid.source_split_digest = Digest32::of_bytes(b"validation-source");
    valid.pair_digest = Digest32::of_bytes(b"validation-row");
    must(parent.feature_layout_pullback_v1(&valid, &mut validation, &mut || true));
    let a = training.binding().unwrap();
    let b = validation.binding().unwrap();
    assert_eq!(a.request, train);
    assert_eq!(b.request, valid);
    assert_eq!(a.text_words_digest, b.text_words_digest);
    assert_ne!(a.request, b.request);
    // No aggregation or body-tape constructor exists on either result.
    assert_eq!((a.mode, a.authority), ("SHADOW_ONLY", "DENY_ALL"));
}
