use super::*;
use crate::AffineYzAtomShadowV1;
use crate::AffineYzDurationShadowV1;
use crate::AffineYzIntervalQ32ShadowV1;
use crate::AffineYzStepRequestShadowV1;
use crate::InformationContextV1;
use crate::InformationCostObservationV1;
use pretty_assertions::assert_eq;

const Q32: i64 = 1_i64 << 32;

fn point(raw: i64) -> AffineYzIntervalQ32ShadowV1 {
    AffineYzIntervalQ32ShadowV1 {
        lower: FixedQ32::from_raw(raw),
        upper: FixedQ32::from_raw(raw),
    }
}

fn rebind(input: &mut Signed32MonotoneStepRequestShadowV1) {
    input.successors = input
        .monotone
        .affine
        .atoms
        .iter()
        .map(|atom| Signed32MonotoneSuccessorShadowV1 {
            atom_id: atom.atom_id,
            public_history_bytes: atom.atom_id.as_array().to_vec(),
            promise_q32: [FixedQ32::ZERO; 32],
        })
        .collect();
}

fn request() -> Signed32MonotoneStepRequestShadowV1 {
    let history_bytes = b"declared public promise state".to_vec();
    let id = Digest32::of_bytes(b"fixed local promise fixture");
    let mut input = Signed32MonotoneStepRequestShadowV1 {
        promise_semantics_digest: id,
        public_information_digest: id,
        parent_promise_q32: [FixedQ32::ZERO; 32],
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
fn signed32_preserves_native_receipt_and_input() {
    let input = request();
    let before = input.clone();
    let native = evaluate_monotone_yz_step_shadow_v1(&input.monotone).unwrap();
    let result = evaluate_signed32_monotone_step_shadow_v1(&input).unwrap();
    assert_eq!(result.monotone, native);
    assert_eq!(input, before);
    assert_eq!(result.monotone.implicit_value, point(Q32 / 4));
    assert_eq!(result.physical_expected_numerators, [0; 32]);
    assert_eq!(result.physical_margin_numerators, [0; 32]);
    assert_eq!(result.physical_denominator, 1_u64 << 48);
    assert_eq!(result.public_successor_count, 2);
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
fn signed32_zero_tilt_keeps_positive_physical_obligation() {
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
    let native = evaluate_monotone_yz_step_shadow_v1(&input.monotone).unwrap();
    input.successors[0].promise_q32[7] = FixedQ32::from_raw(-Q32);
    assert_eq!(
        evaluate_signed32_monotone_step_shadow_v1(&input),
        Err(E::PromiseDecrease { row: 7 })
    );
    input.parent_promise_q32[7] = FixedQ32::from_raw(-Q32 / 16);
    let result = evaluate_signed32_monotone_step_shadow_v1(&input).unwrap();
    assert_eq!(result.physical_expected_numerators[7], -(1_i128 << 44));
    assert_eq!(result.physical_margin_numerators[7], 0);
    assert_eq!(result.monotone, native);
}

#[test]
fn signed32_public_aliases_compare_original_continuation() {
    let mut input = request();
    input.successors[1].public_history_bytes = input.successors[0].public_history_bytes.clone();
    input.monotone.affine.atoms[1].right_fee =
        InformationCostObservationV1::Measured(FixedQ32::from_raw(Q32 / 8));
    let result = evaluate_signed32_monotone_step_shadow_v1(&input).unwrap();
    assert_eq!(result.public_successor_count, 1);
    assert_eq!(
        result.monotone,
        evaluate_monotone_yz_step_shadow_v1(&input.monotone).unwrap()
    );
    let mut bad = input.clone();
    bad.successors[1].promise_q32[0] = FixedQ32::from_raw(/*raw*/ 1);
    assert_eq!(
        evaluate_signed32_monotone_step_shadow_v1(&bad),
        Err(E::PublicSuccessorConflict)
    );
    bad = input;
    bad.monotone.affine.atoms[1].continuation.upper = FixedQ32::from_raw(13 * Q32 / 32 + 1);
    assert_eq!(
        evaluate_signed32_monotone_step_shadow_v1(&bad),
        Err(E::PublicSuccessorConflict)
    );
}

#[test]
fn signed32_checks_all_rows_and_extreme_exact_margins() {
    for raw in [-Q32, Q32] {
        let mut input = request();
        input.parent_promise_q32 = [FixedQ32::from_raw(raw); 32];
        for successor in &mut input.successors {
            successor.promise_q32 = input.parent_promise_q32;
        }
        let result = evaluate_signed32_monotone_step_shadow_v1(&input).unwrap();
        assert_eq!(
            result.physical_expected_numerators,
            [i128::from(raw) << 16; 32]
        );
        assert_eq!(result.physical_margin_numerators, [0; 32]);
    }
    let mut input = request();
    input.parent_promise_q32 = [FixedQ32::from_raw(-Q32); 32];
    for successor in &mut input.successors {
        successor.promise_q32 = [FixedQ32::ONE; 32];
    }
    let result = evaluate_signed32_monotone_step_shadow_v1(&input).unwrap();
    assert_eq!(result.physical_margin_numerators, [1_i128 << 49; 32]);
    for row in 0..32 {
        let mut input = request();
        input.parent_promise_q32[row] = FixedQ32::from_raw(/*raw*/ 1);
        assert_eq!(
            evaluate_signed32_monotone_step_shadow_v1(&input),
            Err(E::PromiseDecrease { row: row as u8 })
        );
    }
}

#[test]
fn signed32_keeps_sub_ulp_expectations_exact() {
    let mut input = request();
    input.monotone.affine.duration = AffineYzDurationShadowV1::KnownAtLeftMicros(187_500);
    input.monotone.affine.atoms[0].probability_q16 = 16_384;
    input.monotone.affine.atoms[0].innovation_q16 = vec![49_152];
    input.monotone.affine.atoms[1].probability_q16 = 49_152;
    input.monotone.affine.atoms[1].innovation_q16 = vec![-16_384];
    input.successors[0].promise_q32[0] = FixedQ32::from_raw(/*raw*/ 1);
    let result = evaluate_signed32_monotone_step_shadow_v1(&input).unwrap();
    assert_eq!(result.physical_expected_numerators[0], 16_384);
    assert_eq!(result.physical_denominator, 1_u64 << 48);
    input.parent_promise_q32[0] = FixedQ32::from_raw(/*raw*/ 1);
    assert_eq!(
        evaluate_signed32_monotone_step_shadow_v1(&input),
        Err(E::PromiseDecrease { row: 0 })
    );
}

#[test]
fn signed32_rejects_shape_domain_and_atom_mismatch() {
    let mut input = request();
    input.successors.pop();
    assert_eq!(
        evaluate_signed32_monotone_step_shadow_v1(&input),
        Err(E::Shape)
    );
    let mut input = request();
    input.successors.push(input.successors[0].clone());
    assert_eq!(
        evaluate_signed32_monotone_step_shadow_v1(&input),
        Err(E::Shape)
    );
    let mut input = request();
    input.successors[0].public_history_bytes = vec![0; 2048];
    input.successors[1].public_history_bytes = vec![1; 2048];
    assert!(evaluate_signed32_monotone_step_shadow_v1(&input).is_ok());
    input.successors[1].public_history_bytes.push(/*value*/ 1);
    assert_eq!(
        evaluate_signed32_monotone_step_shadow_v1(&input),
        Err(E::Shape)
    );
    for raw in [i64::MIN, -Q32 - 1, Q32 + 1, i64::MAX] {
        let mut input = request();
        input.parent_promise_q32[31] = FixedQ32::from_raw(raw);
        assert_eq!(
            evaluate_signed32_monotone_step_shadow_v1(&input),
            Err(E::PromiseDomain)
        );
        input.parent_promise_q32[31] = FixedQ32::ZERO;
        input.successors[0].promise_q32[31] = FixedQ32::from_raw(raw);
        assert_eq!(
            evaluate_signed32_monotone_step_shadow_v1(&input),
            Err(E::PromiseDomain)
        );
    }
    let mut input = request();
    input.successors.reverse();
    assert_eq!(
        evaluate_signed32_monotone_step_shadow_v1(&input),
        Err(E::AtomBinding)
    );
}

#[test]
fn signed32_retains_native_error_priority_and_zero_mass_fee_checks() {
    let mut input = request();
    input.successors.clear();
    input.monotone.affine.duration = AffineYzDurationShadowV1::RandomMacro;
    assert_eq!(
        evaluate_signed32_monotone_step_shadow_v1(&input),
        Err(E::Step(
            AffineYzStepErrorShadowV1::RandomDurationUnsupported
        ))
    );
    let mut input = request();
    input.successors.clear();
    input.monotone.affine.atoms[0].probability_q16 = u32::MAX;
    assert_eq!(
        evaluate_signed32_monotone_step_shadow_v1(&input),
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
            evaluate_signed32_monotone_step_shadow_v1(&input),
            Err(E::Step(AffineYzStepErrorShadowV1::UnknownFee))
        );
    }
}

#[test]
fn signed32_strict_identity_binds_declared_semantics_and_public_data() {
    let input = request();
    let original = evaluate_signed32_monotone_step_shadow_v1(&input).unwrap();
    for variant in 0..4 {
        let mut changed = input.clone();
        match variant {
            0 => changed.promise_semantics_digest = Digest32::of_bytes(b"other ordered thresholds"),
            1 => changed.public_information_digest = Digest32::of_bytes(b"other observation rule"),
            2 => changed.successors[0].public_history_bytes.push(/*value*/ 9),
            3 => changed.successors[0].promise_q32[0] = FixedQ32::from_raw(/*raw*/ 1),
            _ => unreachable!(),
        }
        let result = evaluate_signed32_monotone_step_shadow_v1(&changed).unwrap();
        assert_eq!(result.monotone, original.monotone);
        assert_ne!(result.input_digest, original.input_digest);
        assert_ne!(result.evidence_digest, original.evidence_digest);
    }
    let mut reordered = input.clone();
    reordered.monotone.affine.atoms.reverse();
    reordered.successors.reverse();
    let result = evaluate_signed32_monotone_step_shadow_v1(&reordered).unwrap();
    assert_eq!(result.monotone.value, original.monotone.value);
    assert_eq!(
        result.physical_margin_numerators,
        original.physical_margin_numerators
    );
    assert_ne!(result.input_digest, original.input_digest);
    let mut input = input;
    input.promise_semantics_digest = Digest32::ZERO;
    assert_eq!(
        evaluate_signed32_monotone_step_shadow_v1(&input),
        Err(E::MissingIdentity)
    );
    input.promise_semantics_digest = Digest32::of_bytes(b"restored");
    input.public_information_digest = Digest32::ZERO;
    assert_eq!(
        evaluate_signed32_monotone_step_shadow_v1(&input),
        Err(E::MissingIdentity)
    );
}
