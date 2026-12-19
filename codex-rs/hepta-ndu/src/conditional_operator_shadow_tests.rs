use super::*;
use pretty_assertions::assert_eq;

fn digest(text: &str) -> Digest32 {
    Digest32::of_bytes(text.as_bytes())
}

fn request(
    values: &[f64],
    profile: ConditionalNduProfileShadowV1,
) -> ConditionalNduRequestShadowV1 {
    let history_bytes = b"public root and completed prior observations".to_vec();
    ConditionalNduRequestShadowV1 {
        context: InformationContextV1 {
            owner_epoch_digest: digest("owner"),
            intent_digest: digest("intent"),
            model_snapshot_digest: digest("model"),
            information_state_digest: Digest32::of_bytes(&history_bytes),
            objective_digest: digest("objective"),
            theta_digest: digest("theta"),
            numeric_profile_digest: digest("f64-shadow"),
        },
        history_bytes,
        scalar_units_digest: digest("one maximize axis; normalized utility"),
        conditional_law_digest: digest("conditional law"),
        accounting_manifest_digest: digest("all right-end fees"),
        complete_fee_evidence_digest: digest("declared complete fee evidence"),
        duration_micros: 1_000_000,
        profile,
        atoms: values
            .iter()
            .enumerate()
            .map(|(index, value)| ConditionalNduAtomShadowV1 {
                atom_id: digest(&format!("atom-{index}")),
                weight: ProbabilityQ32::from_raw(SCALE / values.len() as u64).unwrap(),
                continuation: *value,
                terminal_fee: InformationCostObservationV1::Measured(FixedQ32::ZERO),
            })
            .collect(),
    }
}

fn close(actual: f64, expected: f64) {
    assert!((actual - expected).abs() <= 1e-11, "{actual} != {expected}");
}

fn value(request: &ConditionalNduRequestShadowV1) -> f64 {
    evaluate_conditional_ndu_shadow_v1(request).unwrap().value
}

#[test]
fn three_profiles_have_distinct_analytic_values_and_linear_y_shift() {
    let expected = request(&[1.0, 3.0], ConditionalNduProfileShadowV1::AdditiveExpected);
    let entropic = request(
        &[1.0, 3.0],
        ConditionalNduProfileShadowV1::EntropicFixedEta { eta: FixedQ32::ONE },
    );
    let linear_y = request(
        &[1.0, 3.0],
        ConditionalNduProfileShadowV1::LinearYDiscountedExpected {
            beta: FixedQ32::ONE,
        },
    );
    close(value(&expected), 2.0);
    close(value(&entropic), 2.0 - 1.0_f64.cosh().ln());
    close(value(&linear_y), 2.0 / std::f64::consts::E);
    for (original, shift) in [
        (expected, 3.0),
        (entropic, 3.0),
        (linear_y, 3.0 / std::f64::consts::E),
    ] {
        let mut shifted = original.clone();
        for atom in &mut shifted.atoms {
            atom.continuation += 3.0;
        }
        close(value(&shifted) - value(&original), shift);
    }
}

#[test]
fn right_end_fees_are_inside_discount_and_unknown_never_becomes_zero() {
    let mut input = request(
        &[2.0],
        ConditionalNduProfileShadowV1::LinearYDiscountedExpected {
            beta: FixedQ32::ONE,
        },
    );
    input.atoms[0].terminal_fee = InformationCostObservationV1::Measured(FixedQ32::ONE);
    close(value(&input), 1.0 / std::f64::consts::E);
    let wrongly_charged_at_start = 2.0 / std::f64::consts::E - 1.0;
    assert!((value(&input) - wrongly_charged_at_start).abs() > 0.5);
    let mut zero_weight = input.atoms[0].clone();
    zero_weight.atom_id = digest("zero-weight but unsettled");
    zero_weight.weight = ProbabilityQ32::from_raw(0).unwrap();
    for fee in [
        InformationCostObservationV1::Pending,
        InformationCostObservationV1::Unknown,
    ] {
        zero_weight.terminal_fee = fee;
        let mut unsettled = input.clone();
        unsettled.atoms.push(zero_weight.clone());
        assert_eq!(
            evaluate_conditional_ndu_shadow_v1(&unsettled),
            Err(ConditionalNduErrorShadowV1::UnknownFee)
        );
    }
}

#[test]
fn fixed_profile_two_step_backup_matches_the_same_flat_law() {
    for profile in [
        ConditionalNduProfileShadowV1::AdditiveExpected,
        ConditionalNduProfileShadowV1::EntropicFixedEta { eta: FixedQ32::ONE },
        ConditionalNduProfileShadowV1::LinearYDiscountedExpected {
            beta: FixedQ32::ONE,
        },
    ] {
        let mut left = request(&[0.0, 2.0], profile);
        let mut right = request(&[4.0, 6.0], profile);
        left.duration_micros = 500_000;
        right.duration_micros = 500_000;
        left.history_bytes = b"root; observed left".to_vec();
        right.history_bytes = b"root; observed right".to_vec();
        for child in [&mut left, &mut right] {
            child.context.information_state_digest = Digest32::of_bytes(&child.history_bytes);
        }
        let mut root = request(&[value(&left), value(&right)], profile);
        root.duration_micros = 500_000;
        let flat = request(&[0.0, 2.0, 4.0, 6.0], profile);
        close(value(&root), value(&flat));
    }
}

#[test]
fn conditional_law_is_not_renormalized_and_shape_checks_bound_the_walk() {
    let mut input = request(&[1.0, 3.0], ConditionalNduProfileShadowV1::AdditiveExpected);
    input.atoms[1].weight = ProbabilityQ32::from_raw(SCALE / 4).unwrap();
    assert_eq!(
        evaluate_conditional_ndu_shadow_v1(&input),
        Err(ConditionalNduErrorShadowV1::ProbabilityMass)
    );
    let mut largest = request(&[2.0; 128], ConditionalNduProfileShadowV1::AdditiveExpected);
    largest.history_bytes = vec![7; 4096];
    largest.context.information_state_digest = Digest32::of_bytes(&largest.history_bytes);
    close(value(&largest), 2.0);
    let mut too_many = largest.clone();
    too_many.atoms.push(largest.atoms[0].clone());
    too_many.context.owner_epoch_digest = Digest32::ZERO;
    assert_eq!(
        evaluate_conditional_ndu_shadow_v1(&too_many),
        Err(ConditionalNduErrorShadowV1::Shape)
    );
    largest.history_bytes.push(7);
    assert_eq!(
        evaluate_conditional_ndu_shadow_v1(&largest),
        Err(ConditionalNduErrorShadowV1::Shape)
    );
}

#[test]
fn request_bytes_and_profile_are_bound_without_promoting_authority() {
    let input = request(&[1.0], ConditionalNduProfileShadowV1::AdditiveExpected);
    let original = evaluate_conditional_ndu_shadow_v1(&input).unwrap();
    assert_eq!(
        original,
        evaluate_conditional_ndu_shadow_v1(&input).unwrap()
    );
    assert_eq!(original.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(original.rounding_error_upper, None);
    let mut changed = input;
    changed.history_bytes.push(0);
    assert_eq!(
        evaluate_conditional_ndu_shadow_v1(&changed),
        Err(ConditionalNduErrorShadowV1::HistoryMismatch)
    );
    changed.context.information_state_digest = Digest32::of_bytes(&changed.history_bytes);
    let new = evaluate_conditional_ndu_shadow_v1(&changed).unwrap();
    close(new.value, original.value);
    assert_ne!(new.input_digest, original.input_digest);
    changed.profile = ConditionalNduProfileShadowV1::EntropicFixedEta { eta: FixedQ32::ONE };
    let other = evaluate_conditional_ndu_shadow_v1(&changed).unwrap();
    close(other.value, original.value);
    assert_ne!(other.profile_digest, original.profile_digest);
    changed.complete_fee_evidence_digest = Digest32::ZERO;
    assert_eq!(
        evaluate_conditional_ndu_shadow_v1(&changed),
        Err(ConditionalNduErrorShadowV1::MissingIdentity)
    );
}

#[test]
fn invalid_profile_nonfinite_payoff_and_negative_fee_are_rejected() {
    let mut input = request(&[1.0], ConditionalNduProfileShadowV1::AdditiveExpected);
    for profile in [
        ConditionalNduProfileShadowV1::EntropicFixedEta {
            eta: FixedQ32::ZERO,
        },
        ConditionalNduProfileShadowV1::LinearYDiscountedExpected {
            beta: FixedQ32::from_raw(-1),
        },
    ] {
        input.profile = profile;
        assert_eq!(
            evaluate_conditional_ndu_shadow_v1(&input),
            Err(ConditionalNduErrorShadowV1::Profile)
        );
    }
    input.profile = ConditionalNduProfileShadowV1::AdditiveExpected;
    for invalid in [f64::NAN, f64::INFINITY, 65.0] {
        input.atoms[0].continuation = invalid;
        assert_eq!(
            evaluate_conditional_ndu_shadow_v1(&input),
            Err(ConditionalNduErrorShadowV1::NumericDomain)
        );
    }
    input.atoms[0].continuation = 1.0;
    input.atoms[0].terminal_fee = InformationCostObservationV1::Measured(FixedQ32::from_raw(-1));
    assert_eq!(
        evaluate_conditional_ndu_shadow_v1(&input),
        Err(ConditionalNduErrorShadowV1::NumericDomain)
    );
}

#[test]
fn entropic_anchor_uses_positive_mass_at_the_full_numeric_boundary() {
    let mut input = request(
        &[64.0],
        ConditionalNduProfileShadowV1::EntropicFixedEta {
            eta: FixedQ32::from_raw(16_i64 << 32),
        },
    );
    input.atoms.push(ConditionalNduAtomShadowV1 {
        atom_id: digest("impossible low payoff"),
        weight: ProbabilityQ32::from_raw(0).unwrap(),
        continuation: -64.0,
        terminal_fee: InformationCostObservationV1::Measured(FixedQ32::from_raw(64_i64 << 32)),
    });
    close(value(&input), 64.0);
    input.profile = ConditionalNduProfileShadowV1::EntropicFixedEta {
        eta: FixedQ32::from_raw(1_i64 << 24),
    };
    close(value(&input), 64.0);
}
