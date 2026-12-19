use super::*;
use crate::AffineYzAtomShadowV1;
use crate::InformationContextV1;
use pretty_assertions::assert_eq;

const Q32: i64 = 1_i64 << 32;

fn point(raw: i64) -> AffineYzIntervalQ32ShadowV1 {
    bounds(raw, raw)
}

fn bounds(lower: i64, upper: i64) -> AffineYzIntervalQ32ShadowV1 {
    AffineYzIntervalQ32ShadowV1 {
        lower: FixedQ32::from_raw(lower),
        upper: FixedQ32::from_raw(upper),
    }
}

fn request(raw: i64) -> MonotoneYzStepRequestShadowV1 {
    let history_bytes = b"fixed public nonlinear-step state".to_vec();
    let id = Digest32::of_bytes(b"declared nonlinear fixture facts");
    MonotoneYzStepRequestShadowV1 {
        gamma_q16: 32_768,
        affine: AffineYzStepRequestShadowV1 {
            context: InformationContextV1 {
                owner_epoch_digest: id,
                intent_digest: id,
                model_snapshot_digest: id,
                information_state_digest: Digest32::of_bytes(&history_bytes),
                objective_digest: id,
                theta_digest: id,
                numeric_profile_digest: id,
            },
            history_bytes,
            scalar_units_digest: id,
            conditional_law_digest: id,
            innovation_coordinates_digest: id,
            accounting_manifest_digest: id,
            complete_fee_evidence_digest: id,
            duration: AffineYzDurationShadowV1::KnownAtLeftMicros(1_000_000),
            beta_q16: 32_768,
            kappa_q16: vec![0],
            running_utility_rate: FixedQ32::ZERO,
            new_left_fee: InformationCostObservationV1::Measured(FixedQ32::ZERO),
            atoms: [65_536, -65_536]
                .into_iter()
                .enumerate()
                .map(|(index, w)| AffineYzAtomShadowV1 {
                    atom_id: Digest32::of_bytes(format!("atom-{index}").as_bytes()),
                    probability_q16: 32_768,
                    innovation_q16: vec![w],
                    continuation: point(raw),
                    right_fee: InformationCostObservationV1::Measured(FixedQ32::ZERO),
                })
                .collect(),
        },
    }
}

#[test]
fn monotone_yz_signed_analytic_roots_keep_left_fee_outside_driver() {
    for sign in [-1, 1] {
        let mut input = request(sign * 13 * Q32 / 32);
        input.affine.new_left_fee =
            InformationCostObservationV1::Measured(FixedQ32::from_raw(Q32 / 8));
        let result = evaluate_monotone_yz_step_shadow_v1(&input).unwrap();
        assert_eq!(
            (result.implicit_value, result.value, result.right_hand_side),
            (
                point(sign * Q32 / 4),
                point(sign * Q32 / 4 - Q32 / 8),
                point(sign * 13 * Q32 / 32)
            )
        );
        assert!(result.iterations <= 82);
        assert_eq!(
            (
                result.continuous_model_error_upper,
                result.continuous_discretization_error_upper,
                result.critic_error_upper,
                result.owner_evidence_error_upper,
                result.authority
            ),
            (None, None, None, None, AuthorityPosture::DENY_ALL)
        );
    }
    let mut right = request(13 * Q32 / 32);
    for atom in &mut right.affine.atoms {
        atom.right_fee = InformationCostObservationV1::Measured(FixedQ32::from_raw(Q32 / 8));
    }
    let result = evaluate_monotone_yz_step_shadow_v1(&right).unwrap();
    assert!(result.value.lower.raw() > Q32 / 8);
    assert!(result.value.upper.raw() < Q32 / 4);
}

#[test]
fn monotone_yz_one_ulp_rhs_interval_gets_outward_signed_roots() {
    for sign in [-1, 1] {
        let mut input = request(sign * 13 * Q32 / 32);
        for atom in &mut input.affine.atoms {
            atom.continuation = bounds(sign * 13 * Q32 / 32 - 1, sign * 13 * Q32 / 32 + 1);
        }
        let result = evaluate_monotone_yz_step_shadow_v1(&input).unwrap();
        assert_eq!(
            result.implicit_value,
            bounds(sign * Q32 / 4 - 1, sign * Q32 / 4 + 1)
        );
        assert!(result.iterations <= 82);
    }
    let mut zero = request(/*raw*/ 0);
    assert_eq!(
        evaluate_monotone_yz_step_shadow_v1(&zero).unwrap().value,
        point(/*raw*/ 0)
    );
    for atom in &mut zero.affine.atoms {
        atom.continuation = bounds(/*lower*/ -1, /*upper*/ 1);
    }
    assert_eq!(
        evaluate_monotone_yz_step_shadow_v1(&zero).unwrap().value,
        bounds(/*lower*/ -1, /*upper*/ 1)
    );
}

#[test]
fn monotone_yz_gamma_zero_keeps_two_stage_enclosure_not_false_equality() {
    let mut input = request(/*raw*/ 1);
    input.gamma_q16 = 0;
    input.affine.beta_q16 = 131_072;
    input.affine.duration = AffineYzDurationShadowV1::KnownAtLeftMicros(250_000);
    for atom in &mut input.affine.atoms {
        atom.innovation_q16[0] /= 2;
    }
    input.affine.atoms[1].continuation = point(/*raw*/ 2);
    let direct = evaluate_affine_yz_step_shadow_v1(&input.affine).unwrap();
    let result = evaluate_monotone_yz_step_shadow_v1(&input).unwrap();
    // Exact C_raw=3/2, U_raw=1; rounded C=[1,2] yields a wider [0,2].
    assert_eq!(
        (direct.value, result.right_hand_side, result.value),
        (
            point(/*raw*/ 1),
            bounds(/*lower*/ 1, /*upper*/ 2),
            bounds(/*lower*/ 0, /*upper*/ 2)
        )
    );
    assert!(result.value.lower <= direct.value.lower && result.value.upper >= direct.value.upper);
}

#[test]
fn monotone_yz_extreme_rhs_and_maximal_coefficients_stay_in_domain() {
    for (continuation, fee, rate, expected) in [(-64, 64, -64, -192), (64, 0, 64, 128)] {
        let mut input = request(continuation * Q32);
        input.gamma_q16 = 0;
        input.affine.beta_q16 = 0;
        input.affine.running_utility_rate = FixedQ32::from_raw(rate * Q32);
        for atom in &mut input.affine.atoms {
            atom.right_fee = InformationCostObservationV1::Measured(FixedQ32::from_raw(fee * Q32));
        }
        input.affine.new_left_fee =
            InformationCostObservationV1::Measured(FixedQ32::from_raw(64 * Q32));
        let result = evaluate_monotone_yz_step_shadow_v1(&input).unwrap();
        assert_eq!(
            (result.implicit_value, result.value),
            (point(expected * Q32), point((expected - 64) * Q32))
        );
    }
    let mut input = request(-40 * Q32);
    input.gamma_q16 = 65_536;
    input.affine.beta_q16 = 16 * 65_536;
    input.affine.running_utility_rate = FixedQ32::from_raw(-64 * Q32);
    for atom in &mut input.affine.atoms {
        atom.right_fee = InformationCostObservationV1::Measured(FixedQ32::from_raw(64 * Q32));
    }
    let result = evaluate_monotone_yz_step_shadow_v1(&input).unwrap();
    // F(-7)=17*(-7)-49=-168, independently of the root-search implementation.
    assert_eq!(
        (result.right_hand_side, result.value),
        (point(-168 * Q32), point(-7 * Q32))
    );
    assert!(result.iterations <= 82);
}

#[test]
fn monotone_yz_joint_z_and_two_level_values_use_actual_continuations() {
    let mut input = request(/*raw*/ 0);
    input.affine.kappa_q16[0] = 16_384;
    input.affine.atoms[0].continuation = point(Q32 / 2);
    input.affine.atoms[1].continuation = point(Q32 / 4);
    let first = evaluate_monotone_yz_step_shadow_v1(&input).unwrap();
    assert_eq!(
        (
            first.value,
            first.mean_net,
            first.z,
            first.orthogonal_remainder
        ),
        (
            point(Q32 / 4),
            point(3 * Q32 / 8),
            vec![point(Q32 / 8)],
            vec![point(/*raw*/ 0); 2]
        )
    );
    let mut second = request(/*raw*/ 0);
    for atom in &mut second.affine.atoms {
        atom.continuation = first.value;
    }
    second.affine.running_utility_rate = FixedQ32::from_raw(-7 * Q32 / 128);
    let second = evaluate_monotone_yz_step_shadow_v1(&second).unwrap();
    assert_eq!(
        (second.right_hand_side, second.value),
        (point(25 * Q32 / 128), point(Q32 / 8))
    );
    for atom in &mut input.affine.atoms {
        let center = atom.continuation.lower.raw();
        atom.continuation = bounds(center - 1, center + 1);
    }
    let uncertain_first = evaluate_monotone_yz_step_shadow_v1(&input).unwrap();
    assert_eq!(uncertain_first.value, bounds(Q32 / 4 - 1, Q32 / 4 + 1));
    let mut uncertain_second = request(/*raw*/ 0);
    for atom in &mut uncertain_second.affine.atoms {
        atom.continuation = uncertain_first.value;
    }
    uncertain_second.affine.running_utility_rate = FixedQ32::from_raw(-7 * Q32 / 128);
    let uncertain_second = evaluate_monotone_yz_step_shadow_v1(&uncertain_second).unwrap();
    assert_eq!(uncertain_second.value, bounds(Q32 / 8 - 1, Q32 / 8 + 1));
}

#[test]
fn monotone_yz_three_atoms_keep_nonzero_orthogonal_remainder() {
    let mut input = request(/*raw*/ 0);
    input.gamma_q16 = 65_536;
    input.affine.beta_q16 = 0;
    input.affine.duration = AffineYzDurationShadowV1::KnownAtLeftMicros(500_000);
    let mut middle = input.affine.atoms[0].clone();
    middle.atom_id = Digest32::of_bytes(b"middle");
    middle.probability_q16 = 32_768;
    middle.innovation_q16[0] = 0;
    middle.continuation = point(-7 * Q32 / 32);
    for atom in &mut input.affine.atoms {
        atom.probability_q16 = 16_384;
        atom.continuation = point(25 * Q32 / 32);
    }
    input.affine.atoms.push(middle);
    let result = evaluate_monotone_yz_step_shadow_v1(&input).unwrap();
    assert_eq!(
        (
            result.mean_net,
            result.value,
            result.z,
            result.orthogonal_remainder
        ),
        (
            point(9 * Q32 / 32),
            point(Q32 / 4),
            vec![point(/*raw*/ 0)],
            vec![point(Q32 / 2), point(Q32 / 2), point(-Q32 / 2)]
        )
    );
}

#[test]
fn monotone_yz_rejects_original_parameters_before_normalization() {
    for fee in [
        InformationCostObservationV1::Unknown,
        InformationCostObservationV1::Pending,
        InformationCostObservationV1::Measured(FixedQ32::from_raw(/*raw*/ -1)),
        InformationCostObservationV1::Measured(FixedQ32::from_raw(65 * Q32)),
    ] {
        let error = match fee {
            InformationCostObservationV1::Measured(_) => E::NumericDomain,
            InformationCostObservationV1::Unknown | InformationCostObservationV1::Pending => {
                E::UnknownFee
            }
        };
        let mut input = request(/*raw*/ 0);
        input.affine.new_left_fee = fee;
        assert_eq!(evaluate_monotone_yz_step_shadow_v1(&input), Err(error));
    }
    let mut beta = request(/*raw*/ 0);
    beta.affine.beta_q16 = 16 * 65_536 + 1;
    assert_eq!(
        evaluate_monotone_yz_step_shadow_v1(&beta),
        Err(E::NumericDomain)
    );
    let mut gamma = request(/*raw*/ 0);
    gamma.gamma_q16 = 65_537;
    assert_eq!(
        evaluate_monotone_yz_step_shadow_v1(&gamma),
        Err(E::NumericDomain)
    );
}

#[test]
fn monotone_yz_bounds_clone_inputs_and_retains_affine_rejections() {
    let original = request(/*raw*/ 0);
    let mut empty = original.clone();
    empty.affine.atoms.clear();
    let mut atoms = original.clone();
    atoms
        .affine
        .atoms
        .resize(/*new_len*/ 129, original.affine.atoms[0].clone());
    let mut dimensions = original.clone();
    dimensions.affine.kappa_q16 = vec![0; 5];
    let mut history = original.clone();
    history.affine.history_bytes.resize(/*new_len*/ 4097, b'x');
    let mut innovation = original.clone();
    innovation.affine.atoms[0].innovation_q16.push(/*value*/ 0);
    for input in [empty, atoms, dimensions, history, innovation] {
        assert_eq!(evaluate_monotone_yz_step_shadow_v1(&input), Err(E::Shape));
    }
    let mut duration = original.clone();
    duration.affine.duration = AffineYzDurationShadowV1::RandomMacro;
    assert_eq!(
        evaluate_monotone_yz_step_shadow_v1(&duration),
        Err(E::RandomDurationUnsupported)
    );
    duration.affine.duration = AffineYzDurationShadowV1::KnownAtLeftMicros(0);
    assert_eq!(
        evaluate_monotone_yz_step_shadow_v1(&duration),
        Err(E::Duration)
    );
    duration.affine.duration = AffineYzDurationShadowV1::KnownAtLeftMicros(500_000);
    assert_eq!(
        evaluate_monotone_yz_step_shadow_v1(&duration),
        Err(E::CovarianceMoment)
    );
    for fee in [
        InformationCostObservationV1::Pending,
        InformationCostObservationV1::Unknown,
    ] {
        let mut zero = original.affine.atoms[0].clone();
        zero.atom_id = Digest32::of_bytes(b"zero-mass unsettled row");
        zero.probability_q16 = 0;
        zero.right_fee = fee;
        let mut input = original.clone();
        input.affine.atoms.push(zero);
        assert_eq!(
            evaluate_monotone_yz_step_shadow_v1(&input),
            Err(E::UnknownFee)
        );
    }
}

#[test]
fn monotone_yz_original_beta_gamma_and_left_fee_bind_new_identity() {
    let original = request(13 * Q32 / 32);
    let before = evaluate_monotone_yz_step_shadow_v1(&original).unwrap();
    let mut beta = original.clone();
    beta.affine.beta_q16 += 1;
    let mut gamma = original.clone();
    gamma.gamma_q16 += 1;
    let mut left = original.clone();
    left.affine.new_left_fee = InformationCostObservationV1::Measured(FixedQ32::from_raw(Q32 / 8));
    for input in [beta, gamma, left] {
        let after = evaluate_monotone_yz_step_shadow_v1(&input).unwrap();
        assert_eq!(
            (
                after.rhs_input_digest,
                after.rhs_evidence_digest,
                after.profile_digest
            ),
            (
                before.rhs_input_digest,
                before.rhs_evidence_digest,
                before.profile_digest
            )
        );
        assert_ne!(after.input_digest, before.input_digest);
        assert_ne!(after.evidence_digest, before.evidence_digest);
    }
    let mut linear = original;
    linear.gamma_q16 = 0;
    let linear = evaluate_monotone_yz_step_shadow_v1(&linear).unwrap();
    assert!(linear.value.lower > before.value.upper);
}
