use super::*;
use crate::weight_edit::WeightEditBindingV1;
use pretty_assertions::assert_eq;

fn must<T, E: std::fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(result) => result,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

fn fixture() -> (
    FrozenAffineHeadV1,
    BarrierOutputGroupsV1,
    Digest32,
    BarrierEditConstraintV1,
) {
    let groups = vec![
        WeightOutputGroupV1 {
            target: WeightTargetV1::FirstHitSide,
            decoder: WeightDecoderV1::FirstHitWithSurvival,
            width: 3,
        },
        WeightOutputGroupV1 {
            target: WeightTargetV1::EverHit,
            decoder: WeightDecoderV1::JointEverHit,
            width: 4,
        },
        WeightOutputGroupV1 {
            target: WeightTargetV1::EverHit,
            decoder: WeightDecoderV1::IndependentBernoulliPair,
            width: 2,
        },
    ];
    let selected = BarrierOutputGroupsV1 {
        first_hit: 0,
        joint_ever: 1,
        marginal_ever: 2,
    };
    let pin = Digest32::of_bytes(b"test-owned-fixture");
    let arithmetic = Digest32::of_bytes(b"test-owned-runtime-math-profile");
    let binding = WeightEditBindingV1 {
        checkpoint: pin,
        encoder: pin,
        state_schema: pin,
        objective: pin,
        decoder: must(joint_barrier_decoder_digest_v1(
            &groups, selected, arithmetic,
        )),
    };
    let scope = BarrierEventScopeV1 {
        state: pin,
        window: pin,
        clock: pin,
        barriers: pin,
        horizon: pin,
        reset: pin,
    };
    let mut target = vec![0.25_f64.ln(), 0.375_f64.ln(), 0.375_f64.ln()];
    target.extend_from_slice(&[0.0; 6]);
    let row = BarrierEditConstraintV1 {
        affine: AffineEditConstraintV1 {
            binding: binding.clone(),
            features: vec![0.0],
            goal: AffineEditGoalV1::ReplaceOutputs(target),
        },
        scopes: [scope.clone(), scope.clone(), scope],
    };
    (
        FrozenAffineHeadV1 {
            binding,
            groups,
            feature_width: 1,
            parameters: vec![0.0; 18],
        },
        selected,
        arithmetic,
        row,
    )
}

#[test]
fn wrapper_rejects_the_jointly_inconsistent_candidate_the_generic_compiler_accepts() {
    let (head, selected, arithmetic, mut row) = fixture();
    row.affine.goal = AffineEditGoalV1::ReplaceOutputs(vec![0.0; 9]);
    assert!(
        compile_affine_weight_edit_v1(
            &head,
            std::slice::from_ref(&row.affine),
            /*maximum_delta_l2*/ 10.0
        )
        .is_ok()
    );
    assert_eq!(
        compile_joint_barrier_weight_edit_v1(
            &head,
            selected,
            arithmetic,
            &[row],
            /*maximum_delta_l2*/ 10.0,
            BarrierToleranceV1::AbsoluteResidual(1e-12),
        ),
        Err(BarrierEditErrorV1::Events(BarrierEventErrorV1::Survival))
    );
}

#[test]
fn every_event_scope_component_is_enforced_and_hashed() {
    let (head, selected, arithmetic, row) = fixture();
    let original = must(compile_joint_barrier_weight_edit_v1(
        &head,
        selected,
        arithmetic,
        std::slice::from_ref(&row),
        /*maximum_delta_l2*/ 10.0,
        BarrierToleranceV1::AbsoluteResidual(1e-12),
    ));
    for field in 0..6 {
        let mut changed = row.clone();
        let scope = &mut changed.scopes[2];
        let pointer = match field {
            0 => &mut scope.state,
            1 => &mut scope.window,
            2 => &mut scope.clock,
            3 => &mut scope.barriers,
            4 => &mut scope.horizon,
            5 => &mut scope.reset,
            _ => unreachable!(),
        };
        *pointer = Digest32::of_bytes(b"other-event");
        assert_eq!(
            compile_joint_barrier_weight_edit_v1(
                &head,
                selected,
                arithmetic,
                std::slice::from_ref(&changed),
                /*maximum_delta_l2*/ 10.0,
                BarrierToleranceV1::AbsoluteResidual(1e-12),
            ),
            Err(BarrierEditErrorV1::Scope)
        );
        changed.scopes = [
            changed.scopes[2].clone(),
            changed.scopes[2].clone(),
            changed.scopes[2].clone(),
        ];
        let new = must(compile_joint_barrier_weight_edit_v1(
            &head,
            selected,
            arithmetic,
            &[changed],
            /*maximum_delta_l2*/ 10.0,
            BarrierToleranceV1::AbsoluteResidual(1e-12),
        ));
        assert_eq!(new.affine, original.affine);
        assert_ne!(new.guarded_request_digest, original.guarded_request_digest);
        assert_ne!(
            new.guarded_candidate_digest,
            original.guarded_candidate_digest
        );
    }
}

#[test]
fn decoder_identity_and_zero_scope_are_rejected() {
    let (mut head, selected, arithmetic, mut row) = fixture();
    head.binding.decoder = Digest32::of_bytes(b"different-temperature");
    assert_eq!(
        compile_joint_barrier_weight_edit_v1(
            &head,
            selected,
            arithmetic,
            std::slice::from_ref(&row),
            /*maximum_delta_l2*/ 10.0,
            BarrierToleranceV1::AbsoluteResidual(1e-12),
        ),
        Err(BarrierEditErrorV1::Decoder)
    );
    head.binding.decoder = row.affine.binding.decoder;
    for scope in &mut row.scopes {
        scope.horizon = Digest32::ZERO;
    }
    assert_eq!(
        compile_joint_barrier_weight_edit_v1(
            &head,
            selected,
            arithmetic,
            &[row],
            /*maximum_delta_l2*/ 10.0,
            BarrierToleranceV1::AbsoluteResidual(1e-12),
        ),
        Err(BarrierEditErrorV1::Scope)
    );
}

#[test]
fn quantized_readback_requires_its_own_requalification() {
    let (mut head, selected, arithmetic, mut row) = fixture();
    let edit = must(compile_joint_barrier_weight_edit_v1(
        &head,
        selected,
        arithmetic,
        std::slice::from_ref(&row),
        /*maximum_delta_l2*/ 10.0,
        BarrierToleranceV1::AbsoluteResidual(1e-12),
    ));
    head.parameters = edit
        .affine
        .parameters
        .iter()
        .map(|value| f64::from(*value as f32))
        .collect();
    row.affine.goal = AffineEditGoalV1::PreserveOutputs;
    assert_eq!(
        compile_joint_barrier_weight_edit_v1(
            &head,
            selected,
            arithmetic,
            &[row],
            /*maximum_delta_l2*/ 0.0,
            BarrierToleranceV1::AbsoluteResidual(1e-12),
        ),
        Err(BarrierEditErrorV1::Events(BarrierEventErrorV1::Survival))
    );
}

#[test]
fn finite_extreme_logits_have_a_strict_decoded_boundary_case() {
    let (head, selected, arithmetic, mut row) = fixture();
    row.affine.goal = AffineEditGoalV1::ReplaceOutputs(vec![
        1000.0, -1000.0, -1000.0, 1000.0, -1000.0, -1000.0, -1000.0, -1000.0, -1000.0,
    ]);
    let edit = must(compile_joint_barrier_weight_edit_v1(
        &head,
        selected,
        arithmetic,
        &[row],
        /*maximum_delta_l2*/ 10_000.0,
        BarrierToleranceV1::ExactDyadic,
    ));
    assert_eq!(edit.maximum_projection_residual, 0.0);
}

#[test]
fn original_shape_and_nonfinite_failures_propagate() {
    let (head, selected, arithmetic, mut row) = fixture();
    row.affine.goal = AffineEditGoalV1::ReplaceOutputs(vec![f64::NAN; 9]);
    assert_eq!(
        compile_joint_barrier_weight_edit_v1(
            &head,
            selected,
            arithmetic,
            &[row],
            /*maximum_delta_l2*/ 10.0,
            BarrierToleranceV1::AbsoluteResidual(1e-12),
        ),
        Err(BarrierEditErrorV1::Compile(WeightEditErrorV1::NonFinite))
    );
}

#[test]
fn arithmetic_profile_is_required_and_part_of_decoder_identity() {
    let (head, selected, arithmetic, row) = fixture();
    assert_eq!(
        compile_joint_barrier_weight_edit_v1(
            &head,
            selected,
            Digest32::ZERO,
            std::slice::from_ref(&row),
            /*maximum_delta_l2*/ 10.0,
            BarrierToleranceV1::AbsoluteResidual(1e-12)
        ),
        Err(BarrierEditErrorV1::Decoder)
    );
    let other = Digest32::of_bytes(b"other-runtime-math-profile");
    assert_ne!(
        joint_barrier_decoder_digest_v1(&head.groups, selected, arithmetic),
        joint_barrier_decoder_digest_v1(&head.groups, selected, other)
    );
    assert_eq!(
        compile_joint_barrier_weight_edit_v1(
            &head,
            selected,
            other,
            &[row],
            /*maximum_delta_l2*/ 10.0,
            BarrierToleranceV1::AbsoluteResidual(1e-12)
        ),
        Err(BarrierEditErrorV1::Decoder)
    );
}
