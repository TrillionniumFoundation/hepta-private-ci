use super::*;
use pretty_assertions::assert_eq;

fn digest(text: &str) -> Digest32 {
    Digest32::of_bytes(text.as_bytes())
}

fn rational(numerator: i64, denominator: i64) -> AffineYzIntervalQ32ShadowV1 {
    // Tiny independent fixture fractions: direct scaling fits i128 here.
    let scaled = i128::from(numerator) * Q;
    let divisor = i128::from(denominator);
    let floor = scaled.div_euclid(divisor);
    let ceil = floor
        + if scaled.rem_euclid(divisor) == 0 {
            0
        } else {
            1
        };
    AffineYzIntervalQ32ShadowV1 {
        lower: FixedQ32::from_raw(i64::try_from(floor).unwrap()),
        upper: FixedQ32::from_raw(i64::try_from(ceil).unwrap()),
    }
}

fn request() -> AffineYzStepRequestShadowV1 {
    let history_bytes = b"same public state; no new fee yet".to_vec();
    AffineYzStepRequestShadowV1 {
        context: InformationContextV1 {
            owner_epoch_digest: digest("owner"),
            intent_digest: digest("intent"),
            model_snapshot_digest: digest("model"),
            information_state_digest: Digest32::of_bytes(&history_bytes),
            objective_digest: digest("maximize utility"),
            theta_digest: digest("theta"),
            numeric_profile_digest: digest("affine-yz-q16-q32-outward-v1"),
        },
        history_bytes,
        scalar_units_digest: digest("utility; seconds"),
        conditional_law_digest: digest("two symmetric atoms"),
        innovation_coordinates_digest: digest("original innovation basis"),
        accounting_manifest_digest: digest("new left and right fee dates"),
        complete_fee_evidence_digest: digest("declared full fee evidence"),
        duration: AffineYzDurationShadowV1::KnownAtLeftMicros(250_000),
        beta_q16: 65_536,
        kappa_q16: vec![16_384],
        running_utility_rate: FixedQ32::ZERO,
        new_left_fee: InformationCostObservationV1::Measured(FixedQ32::ZERO),
        atoms: [1_i64, -1]
            .into_iter()
            .enumerate()
            .map(|(index, sign)| AffineYzAtomShadowV1 {
                atom_id: digest(&format!("atom-{index}")),
                probability_q16: 32_768,
                innovation_q16: vec![i32::try_from(sign * 32_768).unwrap()],
                continuation: rational(sign, /*denominator*/ 1),
                right_fee: InformationCostObservationV1::Measured(FixedQ32::ZERO),
            })
            .collect(),
    }
}

#[test]
fn affine_yz_equal_marginals_keep_the_joint_innovation_pairing() {
    let input = request();
    let matched = evaluate_affine_yz_step_shadow_v1(&input).unwrap();
    let mut reversed = input.clone();
    reversed.atoms[0].continuation = input.atoms[1].continuation;
    reversed.atoms[1].continuation = input.atoms[0].continuation;
    let reversed = evaluate_affine_yz_step_shadow_v1(&reversed).unwrap();
    let zero = rational(/*numerator*/ 0, /*denominator*/ 1);
    assert_eq!(
        (matched.value, matched.z, matched.orthogonal_remainder),
        (
            rational(/*numerator*/ 1, /*denominator*/ 10),
            vec![rational(/*numerator*/ 2, /*denominator*/ 1)],
            vec![zero; 2]
        )
    );
    assert_eq!(
        (reversed.value, reversed.z, reversed.orthogonal_remainder),
        (
            rational(/*numerator*/ -1, /*denominator*/ 10),
            vec![rational(/*numerator*/ -2, /*denominator*/ 1)],
            vec![zero; 2]
        )
    );
}

#[test]
fn affine_yz_left_right_and_already_paid_costs_have_distinct_dates() {
    let original = request();
    let mut right = original.clone();
    for atom in &mut right.atoms {
        atom.right_fee = InformationCostObservationV1::Measured(FixedQ32::ONE);
    }
    let mut left = original.clone();
    left.new_left_fee = InformationCostObservationV1::Measured(FixedQ32::ONE);
    assert_eq!(
        evaluate_affine_yz_step_shadow_v1(&right).unwrap().value,
        rational(/*numerator*/ -7, /*denominator*/ 10)
    );
    assert_eq!(
        evaluate_affine_yz_step_shadow_v1(&left).unwrap().value,
        rational(/*numerator*/ -9, /*denominator*/ 10)
    );
    let mut history = original.clone();
    history.history_bytes = b"already_paid=1; same declared current utility state".to_vec();
    history.context.information_state_digest = Digest32::of_bytes(&history.history_bytes);
    let unchanged = evaluate_affine_yz_step_shadow_v1(&history).unwrap();
    let before = evaluate_affine_yz_step_shadow_v1(&original).unwrap();
    assert_eq!(unchanged.value, before.value);
    assert_ne!(unchanged.input_digest, before.input_digest);
}

#[test]
fn affine_yz_exact_mean_and_covariance_are_not_renormalized() {
    let mut nonzero_mean = request();
    nonzero_mean.atoms[0].probability_q16 += 1;
    nonzero_mean.atoms[1].probability_q16 -= 1;
    assert_eq!(
        evaluate_affine_yz_step_shadow_v1(&nonzero_mean),
        Err(E::MeanMoment)
    );
    let mut wrong_covariance = request();
    wrong_covariance.duration = AffineYzDurationShadowV1::KnownAtLeftMicros(125_000);
    assert_eq!(
        evaluate_affine_yz_step_shadow_v1(&wrong_covariance),
        Err(E::CovarianceMoment)
    );
    let mut correlated = request();
    correlated.kappa_q16 = vec![0, 0];
    for atom in &mut correlated.atoms {
        atom.innovation_q16.push(atom.innovation_q16[0]);
    }
    assert_eq!(
        evaluate_affine_yz_step_shadow_v1(&correlated),
        Err(E::CovarianceMoment)
    );
    let mut wrong_mass = request();
    wrong_mass.atoms[0].probability_q16 -= 1;
    assert_eq!(
        evaluate_affine_yz_step_shadow_v1(&wrong_mass),
        Err(E::ProbabilityMass)
    );
}

#[test]
fn affine_yz_unsettled_fees_reject_even_zero_probability_rows() {
    for fee in [
        InformationCostObservationV1::Pending,
        InformationCostObservationV1::Unknown,
    ] {
        let mut input = request();
        let mut zero = input.atoms[0].clone();
        zero.atom_id = digest("zero probability unsettled");
        zero.probability_q16 = 0;
        zero.right_fee = fee;
        input.atoms.push(zero);
        assert_eq!(
            evaluate_affine_yz_step_shadow_v1(&input),
            Err(E::UnknownFee)
        );
        let mut left = request();
        left.new_left_fee = fee;
        assert_eq!(evaluate_affine_yz_step_shadow_v1(&left), Err(E::UnknownFee));
    }
}

#[test]
fn affine_yz_duration_is_predictable_and_numeric_domains_are_checked() {
    let mut input = request();
    input.duration = AffineYzDurationShadowV1::RandomMacro;
    assert_eq!(
        evaluate_affine_yz_step_shadow_v1(&input),
        Err(E::RandomDurationUnsupported)
    );
    for micros in [0, 1_000_001] {
        input.duration = AffineYzDurationShadowV1::KnownAtLeftMicros(micros);
        assert_eq!(evaluate_affine_yz_step_shadow_v1(&input), Err(E::Duration));
    }
    let mut invalid = vec![request(); 7];
    invalid[0].beta_q16 = 16 * 65_536 + 1;
    invalid[1].kappa_q16[0] = 16_385;
    invalid[2].atoms[0].innovation_q16[0] = 65_537;
    invalid[3].atoms[0].probability_q16 = 65_537;
    invalid[4].atoms[0].continuation = rational(/*numerator*/ 65, /*denominator*/ 1);
    invalid[5].atoms[0].right_fee = InformationCostObservationV1::Measured(FixedQ32::from_raw(-1));
    invalid[6].atoms[0].continuation.lower = FixedQ32::from_raw(2_i64 << 32);
    for input in invalid {
        assert_eq!(
            evaluate_affine_yz_step_shadow_v1(&input),
            Err(E::NumericDomain)
        );
    }
}

#[test]
fn affine_yz_rotation_transforms_innovation_driver_and_z_together() {
    let mut input = request();
    input.duration = AffineYzDurationShadowV1::KnownAtLeftMicros(125_000);
    input.kappa_q16 = vec![16_384, 8_192];
    let specification = [
        ([32_768, 0], 2),
        ([-32_768, 0], -2),
        ([0, 32_768], 1),
        ([0, -32_768], -1),
    ];
    input.atoms = specification
        .into_iter()
        .enumerate()
        .map(|(index, (w, v))| AffineYzAtomShadowV1 {
            atom_id: digest(&format!("rotation-atom-{index}")),
            probability_q16: 16_384,
            innovation_q16: w.to_vec(),
            continuation: rational(v, /*denominator*/ 1),
            right_fee: InformationCostObservationV1::Measured(FixedQ32::ZERO),
        })
        .collect();
    let before = evaluate_affine_yz_step_shadow_v1(&input).unwrap();
    let mut rotated = input.clone();
    rotated.innovation_coordinates_digest = digest("Q=[[0,-1],[1,0]] original basis");
    rotated.kappa_q16 = vec![-8_192, 16_384];
    for atom in &mut rotated.atoms {
        atom.innovation_q16 = vec![-atom.innovation_q16[1], atom.innovation_q16[0]];
    }
    let after = evaluate_affine_yz_step_shadow_v1(&rotated).unwrap();
    assert_eq!(before.value, rational(/*numerator*/ 5, /*denominator*/ 36));
    assert_eq!(after.value, before.value);
    assert_eq!(
        before.z,
        vec![
            rational(/*numerator*/ 4, /*denominator*/ 1),
            rational(/*numerator*/ 2, /*denominator*/ 1)
        ]
    );
    assert_eq!(
        after.z,
        vec![
            rational(/*numerator*/ -2, /*denominator*/ 1),
            rational(/*numerator*/ 4, /*denominator*/ 1)
        ]
    );
    assert_ne!(after.input_digest, before.input_digest);
    rotated.kappa_q16 = input.kappa_q16;
    assert_ne!(
        evaluate_affine_yz_step_shadow_v1(&rotated).unwrap().value,
        before.value
    );
}

#[test]
fn affine_yz_three_atoms_keep_the_nonzero_orthogonal_remainder() {
    let mut input = request();
    input.beta_q16 = 0;
    input.kappa_q16 = vec![0];
    input.duration = AffineYzDurationShadowV1::KnownAtLeftMicros(125_000);
    input.atoms[0].probability_q16 = 16_384;
    input.atoms[1].probability_q16 = 16_384;
    input.atoms[1].continuation = rational(/*numerator*/ 1, /*denominator*/ 1);
    let mut center = input.atoms[0].clone();
    center.atom_id = digest("center atom");
    center.probability_q16 = 32_768;
    center.innovation_q16[0] = 0;
    center.continuation = rational(/*numerator*/ 0, /*denominator*/ 1);
    input.atoms.push(center);
    let result = evaluate_affine_yz_step_shadow_v1(&input).unwrap();
    let half = rational(/*numerator*/ 1, /*denominator*/ 2);
    assert_eq!(
        (
            result.value,
            result.mean_net,
            result.z,
            result.orthogonal_remainder
        ),
        (
            half,
            half,
            vec![rational(/*numerator*/ 0, /*denominator*/ 1)],
            vec![half, half, rational(/*numerator*/ -1, /*denominator*/ 2)]
        )
    );
}

#[test]
fn affine_yz_two_levels_enclose_the_exact_recursive_rational() {
    let mut left_request = request();
    left_request.history_bytes = b"root; observed left".to_vec();
    left_request.context.information_state_digest = Digest32::of_bytes(&left_request.history_bytes);
    let left = evaluate_affine_yz_step_shadow_v1(&left_request).unwrap();
    let mut right_request = request();
    right_request.history_bytes = b"root; observed right".to_vec();
    right_request.context.information_state_digest =
        Digest32::of_bytes(&right_request.history_bytes);
    for atom in &mut right_request.atoms {
        atom.continuation = rational(
            -atom.continuation.lower.raw() / (1_i64 << 32),
            /*denominator*/ 1,
        );
    }
    let right = evaluate_affine_yz_step_shadow_v1(&right_request).unwrap();
    let mut root = request();
    root.atoms[0].continuation = left.value;
    root.atoms[1].continuation = right.value;
    let result = evaluate_affine_yz_step_shadow_v1(&root).unwrap();
    // Exact point recursion is 1/100; child rounding yields the wider 2-ulp box.
    assert_eq!(
        result.value,
        AffineYzIntervalQ32ShadowV1 {
            lower: FixedQ32::from_raw(42_949_672),
            upper: FixedQ32::from_raw(42_949_674),
        }
    );
    let exact = rational(/*numerator*/ 1, /*denominator*/ 100);
    assert!(result.value.lower <= exact.lower && result.value.upper >= exact.upper);
}

#[test]
fn affine_yz_extreme_net_minus_128_fits_without_clamping() {
    let mut input = request();
    input.duration = AffineYzDurationShadowV1::KnownAtLeftMicros(1_000_000);
    input.beta_q16 = 16 * 65_536;
    input.running_utility_rate = FixedQ32::from_raw(-64_i64 << 32);
    input.new_left_fee = InformationCostObservationV1::Measured(FixedQ32::from_raw(64_i64 << 32));
    for atom in &mut input.atoms {
        atom.innovation_q16[0] *= 2;
        atom.continuation = rational(/*numerator*/ -64, /*denominator*/ 1);
        atom.right_fee = InformationCostObservationV1::Measured(FixedQ32::from_raw(64_i64 << 32));
    }
    assert_eq!(
        evaluate_affine_yz_step_shadow_v1(&input).unwrap().value,
        rational(/*numerator*/ -1280, /*denominator*/ 17)
    );
    input.beta_q16 = 0;
    assert_eq!(
        evaluate_affine_yz_step_shadow_v1(&input).unwrap().value,
        rational(/*numerator*/ -256, /*denominator*/ 1)
    );
}

#[test]
fn affine_yz_zero_tilt_does_not_erase_unsettled_fee_obligations() {
    let mut input = request();
    input.duration = AffineYzDurationShadowV1::KnownAtLeftMicros(1_000_000);
    input.kappa_q16 = vec![16_384; 4];
    input.atoms = (0..16)
        .map(|bits| AffineYzAtomShadowV1 {
            atom_id: digest(&format!("corner-{bits}")),
            probability_q16: 4_096,
            innovation_q16: (0..4)
                .map(|j| {
                    if bits & (1 << j) == 0 {
                        -65_536
                    } else {
                        65_536
                    }
                })
                .collect(),
            continuation: rational(if bits == 0 { -64 } else { 0 }, /*denominator*/ 1),
            right_fee: InformationCostObservationV1::Measured(FixedQ32::ZERO),
        })
        .collect();
    assert_eq!(
        evaluate_affine_yz_step_shadow_v1(&input).unwrap().value,
        rational(/*numerator*/ 0, /*denominator*/ 1)
    );
    input.atoms[0].right_fee = InformationCostObservationV1::Unknown;
    assert_eq!(
        evaluate_affine_yz_step_shadow_v1(&input),
        Err(E::UnknownFee)
    );
}

#[test]
fn affine_yz_bounded_history_identity_and_deny_all_are_preserved() {
    let input = request();
    let before = evaluate_affine_yz_step_shadow_v1(&input).unwrap();
    assert_eq!(evaluate_affine_yz_step_shadow_v1(&input).unwrap(), before);
    assert_eq!(
        (
            before.continuous_model_error_upper,
            before.continuous_discretization_error_upper,
            before.critic_error_upper,
            before.owner_evidence_error_upper,
            before.authority
        ),
        (None, None, None, None, AuthorityPosture::DENY_ALL)
    );
    let mut mismatch = input.clone();
    mismatch.history_bytes.push(0);
    assert_eq!(
        evaluate_affine_yz_step_shadow_v1(&mismatch),
        Err(E::HistoryMismatch)
    );
    let mut too_large = input.clone();
    too_large.history_bytes = vec![0; 4_097];
    assert_eq!(evaluate_affine_yz_step_shadow_v1(&too_large), Err(E::Shape));
    let mut duplicate = input.clone();
    duplicate.atoms[1].atom_id = duplicate.atoms[0].atom_id;
    assert_eq!(
        evaluate_affine_yz_step_shadow_v1(&duplicate),
        Err(E::DuplicateAtom)
    );
    let mut largest = input.clone();
    largest.atoms = (0..128)
        .map(|i| {
            let mut atom = input.atoms[i % 2].clone();
            atom.atom_id = digest(&format!("bounded-atom-{i}"));
            atom.probability_q16 = 512;
            atom
        })
        .collect();
    assert_eq!(
        evaluate_affine_yz_step_shadow_v1(&largest).unwrap().value,
        before.value
    );
    largest.atoms.push(largest.atoms[0].clone());
    assert_eq!(evaluate_affine_yz_step_shadow_v1(&largest), Err(E::Shape));
    let mut missing = input;
    missing.complete_fee_evidence_digest = Digest32::ZERO;
    assert_eq!(
        evaluate_affine_yz_step_shadow_v1(&missing),
        Err(E::MissingIdentity)
    );
}

#[test]
fn affine_yz_saved_multimodal_tree_step_matches_fraction_reference() {
    // Saved train_initial/tree_00, profile 3, node 1, action 0; numeric replay only.
    // Fixture Git: ad257a203710731b422a64b3d0a70ceaff65a77f.
    // Independent Fraction JSONL line 114 SHA256:
    // cd48ceed62f0944f00114dae7ac9472d7f54e63167fa551632f788fa94854d7e.
    let mut input = request();
    input.history_bytes =
        b"saved H2 step: train_initial/tree_00/profile_3/node_1/action_0".to_vec();
    input.context.information_state_digest = Digest32::of_bytes(&input.history_bytes);
    input.duration = AffineYzDurationShadowV1::KnownAtLeftMicros(15_625);
    input.beta_q16 = 65_536;
    input.kappa_q16 = vec![16_384];
    input.running_utility_rate = FixedQ32::ZERO;
    input.new_left_fee = InformationCostObservationV1::Measured(FixedQ32::ZERO);
    input.atoms = [
        (-8_192, 1_568_222_288, 1_568_222_289),
        (8_192, 1_759_961_899, 1_759_961_900),
    ]
    .into_iter()
    .enumerate()
    .map(|(index, (innovation, lower, upper))| AffineYzAtomShadowV1 {
        atom_id: digest(&format!("saved-tree-atom-{index}")),
        probability_q16: 32_768,
        innovation_q16: vec![innovation],
        continuation: AffineYzIntervalQ32ShadowV1 {
            lower: FixedQ32::from_raw(lower),
            upper: FixedQ32::from_raw(upper),
        },
        right_fee: InformationCostObservationV1::Measured(FixedQ32::from_raw(
            /*raw*/ 268_435_456,
        )),
    })
    .collect();
    let result = evaluate_affine_yz_step_shadow_v1(&input).unwrap();
    assert_eq!(
        (result.value, result.mean_net, result.z),
        (
            AffineYzIntervalQ32ShadowV1 {
                lower: FixedQ32::from_raw(/*raw*/ 1_377_134_837),
                upper: FixedQ32::from_raw(/*raw*/ 1_377_134_839),
            },
            AffineYzIntervalQ32ShadowV1 {
                lower: FixedQ32::from_raw(/*raw*/ 1_395_656_637),
                upper: FixedQ32::from_raw(/*raw*/ 1_395_656_639),
            },
            vec![AffineYzIntervalQ32ShadowV1 {
                lower: FixedQ32::from_raw(/*raw*/ 766_958_440),
                upper: FixedQ32::from_raw(/*raw*/ 766_958_448),
            }]
        )
    );
    assert_eq!(result.orthogonal_remainder.len(), 2);
    for remainder in &result.orthogonal_remainder {
        assert!(remainder.lower <= FixedQ32::ZERO && remainder.upper >= FixedQ32::ZERO);
    }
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
