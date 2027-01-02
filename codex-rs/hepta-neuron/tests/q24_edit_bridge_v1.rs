//! Native finite-fixture verification; this does not load or train a checkpoint.

#[path = "support/q24_edit_boundaries.rs"]
mod boundaries;
#[path = "support/q24_edit_fixtures.rs"]
mod fixtures;

use codex_hepta_neuron::Q24BiasRepairV1 as BiasRepair;
use codex_hepta_neuron::Q24OutputIntervalV1 as OutputInterval;
use codex_hepta_neuron::Q24WeightEditErrorV1 as BridgeError;
use codex_hepta_neuron::evaluate_q24_action_margin_v1 as require_margin;
use codex_hepta_neuron::f64_word_to_q24_v1 as f64_word_to_q24;
use codex_hepta_neuron::protect_q24_head_outputs_v1 as protect_outputs;
use codex_hepta_neuron::q24_action_candidate_v1 as action_candidate;
use codex_hepta_neuron::q24_output_bin_v1 as output_bin;
use codex_hepta_neuron::repair_fixed_q24_bias_v1 as repair_bias;
const SCALE: i64 = 1 << 24;
use codex_hepta_neuron::CellHeadError;
use codex_hepta_neuron::MAX_CELL_HEAD_Q24_V1;
use fixtures::*;

#[test]
fn binary64_rounding_checks_exact_ties_and_adjacent_words() {
    for integer in 0_i64..=1024 {
        let midpoint = (integer as f64 + 0.5) / SCALE as f64;
        let rounded_tie = integer + (integer & 1);
        for (bits, expected) in [
            (midpoint.to_bits() - 1, integer),
            (midpoint.to_bits(), rounded_tie),
            (midpoint.to_bits() + 1, integer + 1),
        ] {
            assert_eq!(f64_word_to_q24(bits), Ok(expected));
            assert_eq!(f64_word_to_q24(bits | (1 << 63)), Ok(-expected));
        }
    }
    for word in [0, 1, (1_u64 << 52) - 1, 1_u64 << 63, (1_u64 << 63) | 1] {
        assert_eq!(f64_word_to_q24(word), Ok(0));
    }
    assert_eq!(f64_word_to_q24(8.0_f64.to_bits()), Ok(MAX_CELL_HEAD_Q24_V1));
    assert_eq!(
        f64_word_to_q24((-8.0_f64).to_bits()),
        Ok(-MAX_CELL_HEAD_Q24_V1)
    );
    for word in [8.0_f64.to_bits() + 1, (-8.0_f64).to_bits() + 1] {
        assert_eq!(f64_word_to_q24(word), Err(BridgeError::Range));
    }
    for word in [
        f64::INFINITY.to_bits(),
        f64::NEG_INFINITY.to_bits(),
        f64::NAN.to_bits(),
        0x7ff0_0000_0000_0001,
    ] {
        assert_eq!(f64_word_to_q24(word), Err(BridgeError::NonFinite));
    }
}

#[test]
fn exact_output_bin_edges_match_real_cell_head_truncation() {
    let limit = MAX_CELL_HEAD_Q24_V1;
    for word in [-limit, -3, -1, 0, 1, 3, limit] {
        let (low, high) = must(output_bin(word));
        for accumulator in [low - 1, low, low + 1, high - 1, high, high + 1] {
            let scale = i128::from(SCALE);
            let bias = (accumulator / scale).clamp(i128::from(-limit), i128::from(limit));
            let feature = accumulator - bias * scale;
            let head = HeadFixture {
                input_width: 1,
                action_width: 1,
                weights: vec![1, 0, 0],
                biases: vec![bias as i64, 0, 0],
                threshold: 0,
            }
            .build();
            let result = head.evaluate(&batch(&[feature as i64]));
            let quotient = (accumulator / scale) as i64;
            if (-limit..=limit).contains(&quotient) {
                let output = must(result);
                assert_eq!(output.action_logits_q24.as_ref(), &[quotient]);
                assert_eq!(
                    output.action_logits_q24[0] == word,
                    (low..=high).contains(&accumulator)
                );
            } else {
                assert_eq!(result, Err(CellHeadError::OutputRangeViolation));
            }
        }
    }
}

#[test]
fn float_edit_passes_but_naive_quantization_breaks_protection_and_target() {
    let source = zero_head();
    let proposal = float_proposal(&source, 3 * SCALE, SCALE / 4, 2);
    assert_eq!(proposal.rank, 2);
    assert!(proposal.maximum_output_residual < 1e-20);
    let words: Vec<_> = proposal
        .parameters
        .iter()
        .map(|x| must(f64_word_to_q24(x.to_bits())))
        .collect();
    assert_eq!(words, vec![-1, 2]);
    let naive = must(action_candidate(&source, 0, &words[..1], words[1], 10));
    assert_eq!(
        protect_outputs(&source, &naive, &batch(&[3 * SCALE])),
        Err(BridgeError::Protection)
    );
    assert_eq!(
        must(naive.evaluate(&batch(&[SCALE / 4])))
            .action_logits_q24
            .as_ref(),
        &[1, 0]
    );
    assert_eq!(source.weights_q24(), &[0; 4]);
    assert_eq!(source.bias_q24(), &[0; 4]);
}

#[test]
fn fixed_weight_bias_repair_meets_native_target_protection_and_word_budget() {
    let source = zero_head();
    let proposal = float_proposal(&source, 3 * SCALE, SCALE / 4, 2);
    let words: Vec<_> = proposal
        .parameters
        .iter()
        .map(|x| must(f64_word_to_q24(x.to_bits())))
        .collect();
    let protected = [3 * SCALE];
    let target = [SCALE / 4];
    let rows = [
        OutputInterval {
            features_q24: &protected,
            minimum_q24: 0,
            maximum_q24: 0,
        },
        OutputInterval {
            features_q24: &target,
            minimum_q24: 2,
            maximum_q24: 2,
        },
    ];
    let repaired = must(repair_bias(&[0], 0, &words[..1], words[1], &rows, 10));
    assert_eq!(
        repaired,
        BiasRepair {
            bias_q24: 3,
            feasible_bias_minimum_q24: 3,
            feasible_bias_maximum_q24: 3,
            word_delta_squared: 10,
        }
    );
    let candidate = must(action_candidate(
        &source,
        0,
        &words[..1],
        repaired.bias_q24,
        10,
    ));
    assert_eq!(
        protect_outputs(&source, &candidate, &batch(&protected)),
        Ok(())
    );
    let output = must(candidate.evaluate(&batch(&target)));
    assert_eq!(output.action_logits_q24.as_ref(), &[2, 0]);
    assert_eq!(
        (output.value_q24, output.uncertainty_q24, output.abstain),
        (0, 0, false)
    );
    assert_eq!(
        require_margin(&candidate, &batch(&target), 0, 2),
        Ok(output)
    );
    assert_eq!(
        require_margin(&candidate, &batch(&target), 0, 3),
        Err(BridgeError::Margin)
    );
    assert_ne!(candidate.head_digest(), source.head_digest());
    assert_eq!(
        action_candidate(&source, 0, &words[..1], repaired.bias_q24, 9),
        Err(BridgeError::WordBudget)
    );
    assert_eq!(
        repair_bias(&[0], 0, &words[..1], words[1], &rows, 9),
        Err(BridgeError::InfeasibleBias)
    );
    println!(
        "Q24_REPAIR {{\"float_rank\":{},\"naive_words\":[-1,2],\"repaired_words\":[-1,3],\"word_delta_squared\":10,\"protected_word\":0,\"target_word\":2}}",
        proposal.rank
    );
}

#[test]
fn continuous_feasibility_does_not_imply_integer_feasibility() {
    let source = zero_head();
    let proposal = float_proposal(&source, 2 * SCALE, 0, 1);
    assert_eq!(proposal.rank, 2);
    let protected = [2 * SCALE];
    let target = [0];
    let rows = [
        OutputInterval {
            features_q24: &protected,
            minimum_q24: 0,
            maximum_q24: 0,
        },
        OutputInterval {
            features_q24: &target,
            minimum_q24: 1,
            maximum_q24: 1,
        },
    ];
    // Target x=0 forces integer bias=1; protection x=2 requires 2*w+1=0.
    // No integer weight solves that equation, regardless of the float QR tie.
    for weight in -3..=3 {
        assert_eq!(
            repair_bias(&[0], 0, &[weight], 1, &rows, 100),
            Err(BridgeError::InfeasibleBias)
        );
    }
}

#[test]
fn removing_protected_row_can_admit_a_target_only_candidate() {
    let source = zero_head();
    let target = [0];
    let rows = [OutputInterval {
        features_q24: &target,
        minimum_q24: 1,
        maximum_q24: 1,
    }];
    let repaired = must(repair_bias(&[0], 0, &[0], 1, &rows, 1));
    let candidate = must(action_candidate(&source, 0, &[0], repaired.bias_q24, 1));
    assert_eq!(
        must(candidate.evaluate(&batch(&target)))
            .action_logits_q24
            .as_ref(),
        &[1, 0]
    );
    assert_eq!(
        protect_outputs(&source, &candidate, &batch(&[2 * SCALE])),
        Err(BridgeError::Protection)
    );
}

#[test]
fn uncertainty_zero_bin_and_strict_threshold_are_native_behavior() {
    for (bias, feature, expected) in [
        (0, -1, Ok((0, false))),
        (2, 0, Ok((2, false))),
        (3, 0, Ok((3, true))),
        (-1, 0, Err(CellHeadError::OutputRangeViolation)),
    ] {
        let head = HeadFixture {
            input_width: 1,
            action_width: 2,
            weights: vec![0, 0, 0, 1],
            biases: vec![2, 0, 0, bias],
            threshold: 2,
        }
        .build();
        let actual = head.evaluate(&batch(&[feature]));
        assert_eq!(
            actual
                .as_ref()
                .map(|out| (out.uncertainty_q24, out.abstain))
                .map_err(Clone::clone),
            expected
        );
        if let Ok(output) = actual {
            assert_eq!(
                require_margin(&head, &batch(&[feature]), 0, 1).is_ok(),
                !output.abstain
            );
        }
    }
}

#[test]
fn native_range_checks_and_strict_margin_refuse_invalid_candidates() {
    let source = zero_head();
    let candidate = must(action_candidate(&source, 0, &[SCALE + 1], 0, i128::MAX));
    assert_eq!(
        candidate.evaluate(&batch(&[8 * SCALE])),
        Err(CellHeadError::OutputRangeViolation)
    );
    assert_eq!(
        require_margin(&source, &batch(&[0]), 0, 1),
        Err(BridgeError::Margin)
    );
    assert_eq!(
        require_margin(&source, &batch(&[0]), 0, 0),
        Err(BridgeError::Margin)
    );
    assert_eq!(
        action_candidate(&source, 2, &[0], 0, 0),
        Err(BridgeError::Shape)
    );
    assert_eq!(
        source.evaluate(&batch(&[0, 0])),
        Err(CellHeadError::FeatureWidthMismatch)
    );
}

#[test]
fn bias_intersection_matches_exhaustive_integer_search_on_frozen_panel() {
    let features = [-3 * SCALE, -SCALE / 2, 0, SCALE / 4, 2 * SCALE];
    let mut cases = 0;
    for weight in -3_i64..=3 {
        for lower in -2_i64..=2 {
            for upper in lower..=2 {
                let intervals: Vec<_> = features
                    .iter()
                    .map(|x| OutputInterval {
                        features_q24: std::slice::from_ref(x),
                        minimum_q24: lower,
                        maximum_q24: upper,
                    })
                    .collect();
                let feasible: Vec<_> = (-6_i64..=6)
                    .filter(|&bias| {
                        weight * weight + bias * bias <= 36
                            && features.iter().all(|&x| {
                                let result = (i128::from(x) * i128::from(weight)
                                    + i128::from(bias) * i128::from(SCALE))
                                    / i128::from(SCALE);
                                (i128::from(lower)..=i128::from(upper)).contains(&result)
                            })
                    })
                    .collect();
                let actual = repair_bias(&[0], 0, &[weight], 0, &intervals, 36);
                if feasible.is_empty() {
                    assert_eq!(actual, Err(BridgeError::InfeasibleBias));
                } else {
                    let result = must(actual);
                    assert_eq!(result.feasible_bias_minimum_q24, feasible[0]);
                    assert_eq!(
                        result.feasible_bias_maximum_q24,
                        feasible[feasible.len() - 1]
                    );
                    assert_eq!(
                        result.bias_q24.abs(),
                        feasible.iter().map(|b| b.abs()).min().unwrap_or(99)
                    );
                }
                cases += 1;
            }
        }
    }
    println!("Q24_EXHAUSTIVE {{\"fixed_weight_cases\":{cases}}}");
}
