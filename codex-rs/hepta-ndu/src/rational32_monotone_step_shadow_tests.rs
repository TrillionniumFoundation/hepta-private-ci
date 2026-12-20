use super::*;
use crate::AffineYzAtomShadowV1;
use crate::AffineYzDurationShadowV1;
use crate::AffineYzIntervalQ32ShadowV1;
use crate::AffineYzStepRequestShadowV1;
use crate::InformationContextV1;
use crate::InformationCostObservationV1;
use crate::Signed32MonotoneStepErrorShadowV1;
use crate::Signed32MonotoneStepRequestShadowV1;
use crate::Signed32MonotoneSuccessorShadowV1;
use crate::evaluate_signed32_monotone_step_shadow_v1;
use codex_hepta_types::FixedQ32;
use pretty_assertions::assert_eq;

const Q32: i64 = 1_i64 << 32;

fn point(raw: i64) -> AffineYzIntervalQ32ShadowV1 {
    AffineYzIntervalQ32ShadowV1 {
        lower: FixedQ32::from_raw(raw),
        upper: FixedQ32::from_raw(raw),
    }
}

fn rebind(input: &mut Rational32MonotoneStepRequestShadowV1) {
    input.successors = input
        .monotone
        .affine
        .atoms
        .iter()
        .map(|atom| Rational32MonotoneSuccessorShadowV1 {
            atom_id: atom.atom_id,
            public_history_bytes: atom.atom_id.as_array().to_vec(),
            promise_numerators: [0; 32],
        })
        .collect();
}

fn request() -> Rational32MonotoneStepRequestShadowV1 {
    let history_bytes = b"declared rational promise state".to_vec();
    let id = Digest32::of_bytes(b"fixed rational local fixture");
    let mut input = Rational32MonotoneStepRequestShadowV1 {
        promise_semantics_digest: id,
        public_information_digest: id,
        row_denominators: [1; 32],
        parent_promise_numerators: [0; 32],
        successors: Vec::new(),
        monotone: MonotoneYzStepRequestShadowV1 {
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
                atoms: [-65_536, 65_536]
                    .into_iter()
                    .enumerate()
                    .map(|(index, w)| AffineYzAtomShadowV1 {
                        atom_id: Digest32::of_bytes(format!("atom-{index}").as_bytes()),
                        probability_q16: 32_768,
                        innovation_q16: vec![w],
                        continuation: point(13 * Q32 / 32),
                        right_fee: InformationCostObservationV1::Measured(FixedQ32::ZERO),
                    })
                    .collect(),
            },
        },
    };
    rebind(&mut input);
    input
}

#[test]
fn rational32_preserves_native_receipt_input_and_unknown_errors() {
    let input = request();
    let before = input.clone();
    let native = evaluate_monotone_yz_step_shadow_v1(&input.monotone).unwrap();
    let result = evaluate_rational32_monotone_step_shadow_v1(&input).unwrap();
    assert_eq!(result.monotone, native);
    assert_eq!(input, before);
    assert_eq!(result.monotone.implicit_value, point(Q32 / 4));
    assert_eq!(result.physical_expected_numerators, [0; 32]);
    assert_eq!(result.physical_margin_numerators, [0; 32]);
    assert_eq!(result.physical_denominators, [1_u128 << 16; 32]);
    assert_eq!(result.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        (
            result.monotone.continuous_model_error_upper,
            result.monotone.continuous_discretization_error_upper,
            result.monotone.critic_error_upper,
            result.monotone.owner_evidence_error_upper
        ),
        (None, None, None, None)
    );
}

#[test]
fn rational32_embeds_actual_62_and_75_bit_training_grids() {
    // Saved-data report fd37e482: P06 image kappa and current audio slack.
    // The second D also covers the fixed H2/D16 catalog and a 1/8 root mix.
    for denominator in [
        3_377_596_642_099_200_000_u128,
        27_669_271_692_076_646_400_000_u128,
    ] {
        let mut input = request();
        input.row_denominators = [denominator; 32];
        let d = i128::try_from(denominator).unwrap();
        let image = 49_133_810_081_i128 * (d / 51_137_740_800);
        let audio_slack = 879_073_i128 * (d / 91_623_172_800_000);
        input.parent_promise_numerators[1] = image;
        for successor in &mut input.successors {
            successor.promise_numerators[1] = image;
            successor.promise_numerators[2] = audio_slack;
        }
        let result = evaluate_rational32_monotone_step_shadow_v1(&input).unwrap();
        assert_eq!(result.physical_denominators, [denominator << 16; 32]);
        assert_eq!(result.physical_expected_numerators[1], S * image);
        assert_eq!(result.physical_margin_numerators[1], 0);
        assert_eq!(result.physical_margin_numerators[2], S * audio_slack);
        assert_eq!(image * 51_137_740_800, 49_133_810_081 * d);
        assert_eq!(audio_slack * 91_623_172_800_000, 879_073 * d);
    }
}

#[test]
fn rational32_preserves_actual_p06_image_tie_rejected_by_q32_floor() {
    // 73 saved leaves grouped only by signed image q-kappa (count sum 1024).
    // Original tree SHA a9cc900a..., D=51137740800, kappa numerator 49133810081.
    // Each group is split into independent +/-1 fixture innovations. This
    // preserves its physical quality marginal; it is not an actual path clock.
    let groups: [(i128, u32); 11] = [
        (-519_841, 56),
        (-513_185, 12),
        (-496_801, 8),
        (-476_321, 8),
        (-239_521, 8),
        (-200_097, 8),
        (-147_873, 12),
        (-114_337, 12),
        (-29_857, 12),
        (37_471, 832),
        (337_503, 56),
    ];
    let mut input = request();
    let template = input.monotone.affine.atoms[0].clone();
    input.monotone.affine.atoms.clear();
    input.row_denominators[1] = 51_137_740_800;
    for (group, (_, count)) in groups.iter().enumerate() {
        for (sign, w) in [-65_536, 65_536].into_iter().enumerate() {
            let mut atom = template.clone();
            atom.atom_id = Digest32::of_bytes(format!("p06-image-{group}-{sign}").as_bytes());
            atom.probability_q16 = *count * 32;
            atom.innovation_q16 = vec![w];
            input.monotone.affine.atoms.push(atom);
        }
    }
    rebind(&mut input);
    for (index, successor) in input.successors.iter_mut().enumerate() {
        successor.promise_numerators[1] = groups[index / 2].0;
    }
    let result = evaluate_rational32_monotone_step_shadow_v1(&input).unwrap();
    assert_eq!(result.physical_expected_numerators, [0; 32]);
    assert_eq!(result.physical_margin_numerators, [0; 32]);
    let old = Signed32MonotoneStepRequestShadowV1 {
        monotone: input.monotone.clone(),
        promise_semantics_digest: input.promise_semantics_digest,
        public_information_digest: input.public_information_digest,
        parent_promise_q32: [FixedQ32::ZERO; 32],
        successors: input
            .successors
            .iter()
            .map(|successor| {
                let mut values = [FixedQ32::ZERO; 32];
                let raw = (successor.promise_numerators[1] * i128::from(Q32))
                    .div_euclid(/*rhs*/ 51_137_740_800);
                values[1] = FixedQ32::from_raw(i64::try_from(raw).unwrap());
                Signed32MonotoneSuccessorShadowV1 {
                    atom_id: successor.atom_id,
                    public_history_bytes: successor.public_history_bytes.clone(),
                    promise_q32: values,
                }
            })
            .collect(),
    };
    let rounded: i128 = old
        .successors
        .iter()
        .zip(&old.monotone.affine.atoms)
        .map(|(child, atom)| {
            i128::from(atom.probability_q16) * i128::from(child.promise_q32[1].raw())
        })
        .sum();
    // -11008 / 2^48 = -43 / 2^40, despite the exact unrounded zero above.
    assert_eq!(rounded, -11_008);
    assert_eq!(
        evaluate_signed32_monotone_step_shadow_v1(&old),
        Err(Signed32MonotoneStepErrorShadowV1::PromiseDecrease { row: 1 })
    );
}

#[test]
fn rational32_zero_tilt_keeps_positive_physical_obligation() {
    let mut input = request();
    input.monotone.affine.kappa_q16 = vec![16_384; 4];
    input.monotone.affine.atoms = (0..16)
        .map(|index| AffineYzAtomShadowV1 {
            atom_id: Digest32::of_bytes(format!("joint-{index}").as_bytes()),
            probability_q16: 4096,
            innovation_q16: (0..4)
                .map(|j| {
                    if index & (1 << j) == 0 {
                        -65_536
                    } else {
                        65_536
                    }
                })
                .collect(),
            continuation: point(Q32 / 8),
            right_fee: InformationCostObservationV1::Measured(FixedQ32::ZERO),
        })
        .collect();
    rebind(&mut input);
    input.row_denominators[7] = 16;
    input.successors[0].promise_numerators[7] = -16;
    assert_eq!(
        evaluate_rational32_monotone_step_shadow_v1(&input),
        Err(E::PromiseDecrease { row: 7 })
    );
    input.parent_promise_numerators[7] = -1;
    let result = evaluate_rational32_monotone_step_shadow_v1(&input).unwrap();
    assert_eq!(result.physical_expected_numerators[7], -65_536);
    assert_eq!(result.physical_margin_numerators[7], 0);
    assert_eq!(
        result.monotone,
        evaluate_monotone_yz_step_shadow_v1(&input.monotone).unwrap()
    );
}

#[test]
fn rational32_public_aliases_use_original_continuation() {
    let mut input = request();
    input.successors[1].public_history_bytes = input.successors[0].public_history_bytes.clone();
    input.monotone.affine.atoms[1].right_fee =
        InformationCostObservationV1::Measured(FixedQ32::from_raw(Q32 / 8));
    let result = evaluate_rational32_monotone_step_shadow_v1(&input).unwrap();
    assert_eq!(result.public_successor_count, 1);
    assert_eq!(
        result.monotone,
        evaluate_monotone_yz_step_shadow_v1(&input.monotone).unwrap()
    );
    let mut bad = input.clone();
    bad.successors[1].promise_numerators[0] = 1;
    assert_eq!(
        evaluate_rational32_monotone_step_shadow_v1(&bad),
        Err(E::PublicSuccessorConflict)
    );
    bad = input;
    // Equal net continuation after fee is insufficient: original values differ.
    bad.monotone.affine.atoms[1].continuation = point(17 * Q32 / 32);
    assert!(evaluate_monotone_yz_step_shadow_v1(&bad.monotone).is_ok());
    assert_eq!(
        evaluate_rational32_monotone_step_shadow_v1(&bad),
        Err(E::PublicSuccessorConflict)
    );
}

#[test]
fn rational32_checks_all_rows_and_exact_2pow96_extremes() {
    let bound = 1_i128 << 96;
    for numerator in [-bound, bound] {
        let mut input = request();
        input.row_denominators = [MAX_D; 32];
        input.parent_promise_numerators = [numerator; 32];
        for child in &mut input.successors {
            child.promise_numerators = [numerator; 32];
        }
        let result = evaluate_rational32_monotone_step_shadow_v1(&input).unwrap();
        assert_eq!(result.physical_expected_numerators, [S * numerator; 32]);
        assert_eq!(result.physical_margin_numerators, [0; 32]);
        assert_eq!(result.physical_denominators, [1_u128 << 112; 32]);
    }
    let mut input = request();
    input.row_denominators = [MAX_D; 32];
    input.parent_promise_numerators = [-bound; 32];
    for child in &mut input.successors {
        child.promise_numerators = [bound; 32];
    }
    assert_eq!(
        evaluate_rational32_monotone_step_shadow_v1(&input)
            .unwrap()
            .physical_margin_numerators,
        [1_i128 << 113; 32]
    );
    for row in 0..32 {
        let mut input = request();
        input.parent_promise_numerators[row] = 1;
        assert_eq!(
            evaluate_rational32_monotone_step_shadow_v1(&input),
            Err(E::PromiseDecrease { row: row as u8 })
        );
    }
}

#[test]
fn rational32_does_not_round_expectation_back_to_the_row_grid() {
    let mut input = request();
    input.successors[0].promise_numerators[0] = 1;
    let result = evaluate_rational32_monotone_step_shadow_v1(&input).unwrap();
    assert_eq!(
        (
            result.physical_expected_numerators[0],
            result.physical_denominators[0]
        ),
        (32_768, 65_536)
    );
    input.parent_promise_numerators[0] = 1;
    assert_eq!(
        evaluate_rational32_monotone_step_shadow_v1(&input),
        Err(E::PromiseDecrease { row: 0 })
    );
}

#[test]
fn rational32_rejects_shape_denominator_numerator_and_atom_mismatch() {
    let mut input = request();
    input.successors.pop();
    assert_eq!(
        evaluate_rational32_monotone_step_shadow_v1(&input),
        Err(E::Shape)
    );
    let mut input = request();
    input.successors.push(input.successors[0].clone());
    assert_eq!(
        evaluate_rational32_monotone_step_shadow_v1(&input),
        Err(E::Shape)
    );
    let mut input = request();
    input.successors[0].public_history_bytes = vec![0; 2048];
    input.successors[1].public_history_bytes = vec![1; 2048];
    assert!(evaluate_rational32_monotone_step_shadow_v1(&input).is_ok());
    input.successors[1].public_history_bytes.push(/*value*/ 1);
    assert_eq!(
        evaluate_rational32_monotone_step_shadow_v1(&input),
        Err(E::Shape)
    );
    for denominator in [0, MAX_D + 1, u128::MAX] {
        let mut input = request();
        input.row_denominators[31] = denominator;
        assert_eq!(
            evaluate_rational32_monotone_step_shadow_v1(&input),
            Err(E::DenominatorDomain { row: 31 })
        );
    }
    for numerator in [i128::MIN, -2, 2, i128::MAX] {
        let mut input = request();
        input.parent_promise_numerators[31] = numerator;
        assert_eq!(
            evaluate_rational32_monotone_step_shadow_v1(&input),
            Err(E::PromiseDomain)
        );
        input.parent_promise_numerators[31] = 0;
        input.successors[0].promise_numerators[31] = numerator;
        assert_eq!(
            evaluate_rational32_monotone_step_shadow_v1(&input),
            Err(E::PromiseDomain)
        );
    }
    let mut input = request();
    input.successors.reverse();
    assert_eq!(
        evaluate_rational32_monotone_step_shadow_v1(&input),
        Err(E::AtomBinding)
    );
}

#[test]
fn rational32_keeps_native_error_priority_and_zero_mass_unknown_fees() {
    let mut input = request();
    input.successors.clear();
    input.row_denominators[0] = 0;
    input.monotone.affine.duration = AffineYzDurationShadowV1::RandomMacro;
    assert_eq!(
        evaluate_rational32_monotone_step_shadow_v1(&input),
        Err(E::Step(
            AffineYzStepErrorShadowV1::RandomDurationUnsupported
        ))
    );
    let mut input = request();
    input.successors.clear();
    input.monotone.affine.atoms[0].probability_q16 = u32::MAX;
    assert_eq!(
        evaluate_rational32_monotone_step_shadow_v1(&input),
        Err(E::Step(AffineYzStepErrorShadowV1::NumericDomain))
    );
    for fee in [
        InformationCostObservationV1::Pending,
        InformationCostObservationV1::Unknown,
    ] {
        let mut input = request();
        let mut atom = input.monotone.affine.atoms[0].clone();
        atom.atom_id = Digest32::of_bytes(b"zero physical mass");
        atom.probability_q16 = 0;
        atom.right_fee = fee;
        input.monotone.affine.atoms.push(atom);
        input.successors.clear();
        assert_eq!(
            evaluate_rational32_monotone_step_shadow_v1(&input),
            Err(E::Step(AffineYzStepErrorShadowV1::UnknownFee))
        );
    }
}

#[test]
fn rational32_identity_binds_each_denominator_and_declared_public_data() {
    let mut input = request();
    input.row_denominators[0] = 2;
    input.row_denominators[1] = 3;
    let original = evaluate_rational32_monotone_step_shadow_v1(&input).unwrap();
    let mut variants: [Rational32MonotoneStepRequestShadowV1; 7] =
        std::array::from_fn(|_| input.clone());
    variants[0].row_denominators.swap(/*a*/ 0, /*b*/ 1);
    variants[1].row_denominators[31] = MAX_D;
    variants[2].promise_semantics_digest = Digest32::of_bytes(b"other rational thresholds");
    variants[3].public_information_digest = Digest32::of_bytes(b"other observation rule");
    variants[4].successors[0]
        .public_history_bytes
        .push(/*value*/ 9);
    variants[5].successors[0].promise_numerators[0] = 1;
    variants[6].parent_promise_numerators[0] = -1;
    for changed in variants {
        let result = evaluate_rational32_monotone_step_shadow_v1(&changed).unwrap();
        assert_eq!(result.monotone, original.monotone);
        assert_ne!(result.input_digest, original.input_digest);
        assert_ne!(result.evidence_digest, original.evidence_digest);
    }
    let mut reordered = input.clone();
    reordered.monotone.affine.atoms.reverse();
    reordered.successors.reverse();
    let result = evaluate_rational32_monotone_step_shadow_v1(&reordered).unwrap();
    assert_eq!(result.monotone.value, original.monotone.value);
    assert_eq!(result.physical_denominators, original.physical_denominators);
    assert_ne!(result.input_digest, original.input_digest);
    input.promise_semantics_digest = Digest32::ZERO;
    assert_eq!(
        evaluate_rational32_monotone_step_shadow_v1(&input),
        Err(E::MissingIdentity)
    );
    input.promise_semantics_digest = Digest32::of_bytes(b"restored");
    input.public_information_digest = Digest32::ZERO;
    assert_eq!(
        evaluate_rational32_monotone_step_shadow_v1(&input),
        Err(E::MissingIdentity)
    );
}
