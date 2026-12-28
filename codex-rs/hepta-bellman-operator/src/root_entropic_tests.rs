use super::*;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap()
}

fn rows(values: &[(&str, f64)]) -> Vec<RootConditionalValueV1> {
    values
        .iter()
        .map(|(context, value)| RootConditionalValueV1 {
            context_id: id(context),
            eta: 1.0,
            value_f64: *value,
            contract_digest: Digest32::of_bytes(b"fixed-net-return"),
            source_digest: Digest32::of_bytes(context.as_bytes()),
        })
        .collect()
}

fn evaluate(law: &FrozenRootLawV1, values: &[RootConditionalValueV1]) -> RootEntropicEstimateV1 {
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 3_072,
    )
    .unwrap();
    evaluate_root_entropic_controlled_v1(law, values, &control).unwrap()
}

#[test]
fn pooled_shared_policy_can_reverse_mean_conditional_training_direction() {
    let law = FrozenRootLawV1::new(vec![(id("easy"), 1), (id("hard"), 1)]).unwrap();
    let objective = |probability: f64| {
        rows(&[
            (
                "easy",
                -((1.0 - probability) * (-4.0_f64).exp() + probability * (-5.0_f64).exp()).ln(),
            ),
            (
                "hard",
                -((1.0 - probability) + probability * 0.5_f64.exp()).ln(),
            ),
        ])
    };
    let before = objective(0.0);
    let after = objective(1.0);
    assert!(
        after.iter().map(|row| row.value_f64).sum::<f64>()
            > before.iter().map(|row| row.value_f64).sum()
    );
    assert!(evaluate(&law, &after).value_f64 < evaluate(&law, &before).value_f64);
    let step = 1e-5;
    let plus = objective(0.5 + step);
    let minus = objective(0.5 - step);
    let conditional_derivatives: Vec<_> = plus
        .iter()
        .zip(&minus)
        .map(|(a, b)| (a.value_f64 - b.value_f64) / (2.0 * step))
        .collect();
    let point = evaluate(&law, &objective(0.5));
    let root_derivative: f64 = point
        .tilted_context_weights_f64
        .iter()
        .zip(&conditional_derivatives)
        .map(|((_, weight), derivative)| weight * derivative)
        .sum();
    assert!(conditional_derivatives.iter().sum::<f64>() > 0.0);
    assert!(root_derivative < 0.0);
    let finite_difference =
        (evaluate(&law, &plus).value_f64 - evaluate(&law, &minus).value_f64) / (2.0 * step);
    assert!((root_derivative - finite_difference).abs() < 1e-9);
}

#[test]
fn nonuniform_root_chain_rule_matches_flattened_joint_law() {
    let law = FrozenRootLawV1::new(vec![(id("a"), 2), (id("b"), 3)]).unwrap();
    let returns = [[-1.0_f64, 2.0], [0.25_f64, 0.75]];
    let values = rows(&[
        (
            "a",
            -(((-returns[0][0]).exp() + (-returns[0][1]).exp()) / 2.0).ln(),
        ),
        (
            "b",
            -(((-returns[1][0]).exp() + (-returns[1][1]).exp()) / 2.0).ln(),
        ),
    ]);
    let actual = evaluate(&law, &values);
    let expected = -(0.2 * ((-returns[0][0]).exp() + (-returns[0][1]).exp())
        + 0.3 * ((-returns[1][0]).exp() + (-returns[1][1]).exp()))
    .ln();
    assert!((actual.value_f64 - expected).abs() < 1e-14);
    assert!((actual.weight_sum_f64 - 1.0).abs() < 1e-14);
    for coordinate in 0..values.len() {
        let mut plus = values.clone();
        let mut minus = values.clone();
        plus[coordinate].value_f64 += 1e-5;
        minus[coordinate].value_f64 -= 1e-5;
        let derivative =
            (evaluate(&law, &plus).value_f64 - evaluate(&law, &minus).value_f64) / 2e-5;
        assert!((derivative - actual.tilted_context_weights_f64[coordinate].1).abs() < 1e-9);
    }
}

#[test]
fn canonical_order_and_source_bindings_survive_replay() {
    let law = FrozenRootLawV1::new(vec![(id("a"), 7), (id("b"), 2)]).unwrap();
    let reverse_law = FrozenRootLawV1::new(vec![(id("b"), 2), (id("a"), 7)]).unwrap();
    let values = rows(&[("a", -0.5), ("b", 1.5)]);
    let mut reversed = values.clone();
    reversed.reverse();
    assert_eq!(evaluate(&law, &values), evaluate(&reverse_law, &reversed));
    reversed[0].source_digest = Digest32::of_bytes(b"changed-source");
    assert_ne!(
        evaluate(&law, &values).output_digest,
        evaluate(&law, &reversed).output_digest
    );
    let shifted = rows(&[("a", 3.5), ("b", 5.5)]);
    assert!(
        (evaluate(&law, &shifted).value_f64 - evaluate(&law, &values).value_f64 - 4.0).abs()
            < 1e-14
    );
}

#[test]
fn incomplete_duplicate_and_foreign_contexts_fail_without_renormalization() {
    let law = FrozenRootLawV1::new(vec![(id("a"), 1), (id("b"), 1)]).unwrap();
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 6,
    )
    .unwrap();
    for values in [
        rows(&[("a", 1.0)]),
        rows(&[("a", 1.0), ("a", 2.0)]),
        rows(&[("a", 1.0), ("c", 2.0)]),
    ] {
        assert_eq!(
            evaluate_root_entropic_controlled_v1(&law, &values, &control),
            Err(RootEntropicError::IncompleteValues)
        );
    }
    for entries in [vec![(id("a"), 0)], vec![(id("a"), 1), (id("a"), 1)]] {
        assert_eq!(
            FrozenRootLawV1::new(entries),
            Err(RootEntropicError::InvalidLaw)
        );
    }
}

#[test]
fn incompatible_risk_or_outcome_contract_is_rejected() {
    let law = FrozenRootLawV1::new(vec![(id("a"), 1), (id("b"), 1)]).unwrap();
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 6,
    )
    .unwrap();
    let mut values = rows(&[("a", 0.0), ("b", 1.0)]);
    values[1].eta = 2.0;
    assert_eq!(
        evaluate_root_entropic_controlled_v1(&law, &values, &control),
        Err(RootEntropicError::IncompatibleProfile)
    );
    values[1].eta = 1.0;
    values[1].contract_digest = Digest32::of_bytes(b"different-units");
    assert_eq!(
        evaluate_root_entropic_controlled_v1(&law, &values, &control),
        Err(RootEntropicError::IncompatibleProfile)
    );
    values[0].eta = 0.0;
    assert_eq!(
        evaluate_root_entropic_controlled_v1(&law, &values, &control),
        Err(RootEntropicError::InvalidValue)
    );
}

#[test]
fn small_risk_uses_expm1_and_positive_mass_loss_is_rejected() {
    let law = FrozenRootLawV1::new(vec![(id("a"), 1), (id("b"), 3)]).unwrap();
    let mut values = rows(&[("a", -0.5), ("b", 0.5)]);
    for row in &mut values {
        row.eta = 1e-20;
    }
    assert!((evaluate(&law, &values).value_f64 - 0.25).abs() < 1e-14);
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 6,
    )
    .unwrap();
    let equal = FrozenRootLawV1::new(vec![(id("a"), 1), (id("b"), 1)]).unwrap();
    let mut subnormal = rows(&[("a", 0.0), ("b", 1.5)]);
    for row in &mut subnormal {
        row.eta = f64::from_bits(1);
    }
    // Accepting subnormal exponent rounding here would return 1.0, not the 0.75 limit.
    assert!(matches!(
        evaluate_root_entropic_controlled_v1(&equal, &subnormal, &control),
        Err(RootEntropicError::Numerical(_))
    ));
    let extreme = rows(&[("a", 0.0), ("b", 1_000.0)]);
    assert!(matches!(
        evaluate_root_entropic_controlled_v1(&law, &extreme, &control),
        Err(RootEntropicError::Numerical(_))
    ));
    let invalid = rows(&[("a", 0.0), ("b", f64::NAN)]);
    assert_eq!(
        evaluate_root_entropic_controlled_v1(&law, &invalid, &control),
        Err(RootEntropicError::InvalidValue)
    );
}

#[test]
fn cancellation_and_whole_root_budget_precede_estimation() {
    let law = FrozenRootLawV1::new(vec![(id("a"), 1), (id("b"), 1)]).unwrap();
    let values = rows(&[("a", 0.0), ("b", 1.0)]);
    let (control, cancel) = WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 5,
    )
    .unwrap();
    assert_eq!(
        evaluate_root_entropic_controlled_v1(&law, &values, &control),
        Err(RootEntropicError::WorkControl(
            WorkControlError::OperationBudgetExceeded
        ))
    );
    cancel.cancel();
    assert_eq!(
        evaluate_root_entropic_controlled_v1(&law, &values, &control),
        Err(RootEntropicError::WorkControl(WorkControlError::Cancelled))
    );
}
