use super::*;

#[test]
fn narrowing_to_f32_before_existing_converter_can_change_the_q24_word() {
    let midpoint = 1.5_f64 / SCALE as f64;
    let below = f64::from_bits(midpoint.to_bits() - 1);
    assert_eq!(f64_word_to_q24(below.to_bits()), Ok(1));
    assert_eq!(
        codex_hepta_neuron::f32_word_to_q24_v1((below as f32).to_bits()),
        Ok(2),
    );
    // The old f32 converter is correct for its f32 input. The narrowing lost
    // information before that API; it cannot substitute for binary64 editing.
}

#[test]
fn maximum_native_width_and_eighteen_rows_keep_integer_checks_bounded() {
    let width = codex_hepta_neuron::MAX_CELL_HEAD_INPUT_WIDTH_V1;
    let actions = codex_hepta_neuron::MAX_CELL_HEAD_ACTION_WIDTH_V1;
    let limit = MAX_CELL_HEAD_Q24_V1;
    let source = HeadFixture {
        input_width: width,
        action_width: actions,
        weights: vec![0; (actions + 2) * width],
        biases: vec![0; actions + 2],
        threshold: 0,
    }
    .build();
    let weights = vec![limit; width];
    let protected: Vec<_> = (0..width)
        .map(|j| if j % 2 == 0 { limit } else { -limit })
        .collect();
    let rows = [OutputInterval {
        features_q24: &protected,
        minimum_q24: 0,
        maximum_q24: 0,
    }];
    let budget = width as i128 * i128::from(limit) * i128::from(limit);
    let repair = must(repair_bias(&vec![0; width], 0, &weights, 0, &rows, budget));
    assert_eq!(repair.word_delta_squared, budget);
    assert_eq!(
        repair_bias(&vec![0; width], 0, &weights, 0, &rows, budget - 1),
        Err(BridgeError::WordBudget)
    );
    let candidate = must(action_candidate(
        &source,
        actions - 1,
        &weights,
        repair.bias_q24,
        budget,
    ));
    assert_eq!(
        protect_outputs(&source, &candidate, &batch(&protected)),
        Ok(())
    );
    let mut target = vec![0; width];
    target[0] = 1;
    let output = must(candidate.evaluate(&batch(&target)));
    assert_eq!(output.action_logits_q24[actions - 1], 8);
    assert_eq!(
        require_margin(&candidate, &batch(&target), actions - 1, 8),
        Ok(output)
    );
    assert_eq!(
        candidate.evaluate(&batch(&vec![limit; width])),
        Err(CellHeadError::OutputRangeViolation)
    );
}
