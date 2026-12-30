use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

use super::*;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture id")
}

fn head(bias: i64, selected_weight: i64) -> CellHeadV1 {
    let cell = id("cell:observed-bias");
    let generation = Generation::new(/*value*/ 5).expect("generation");
    let encoder = Digest32::of_bytes(b"observed-bias-fixture-encoder");
    let weights = vec![selected_weight, 0, 2, 3, 4, 5, 6, 7];
    // The uncertainty radius is 8*(6+7)=104 over the full legal feature box.
    // Its intercept keeps the unchanged row nonnegative at every box vertex.
    let biases = vec![bias, 17, 19, 128];
    let digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, /*input_width*/ 2, /*action_width*/ 2, &weights,
        &biases, /*abstain_threshold_q24*/ 0,
    );
    CellHeadV1::new(
        cell, generation, encoder, digest, /*input_width*/ 2, /*action_width*/ 2,
        weights, biases, /*abstain_threshold_q24*/ 0,
    )
    .expect("head")
}

fn rows(targets: &[i64]) -> ObservedActionRowsV1 {
    ObservedActionRowsV1::new(
        Digest32::of_bytes(b"fixture-reward-units"),
        targets
            .iter()
            .enumerate()
            .map(|(index, target)| ObservedActionTargetV1 {
                sample_id: id(&format!("sample:{index}")),
                action_id: id("action:a"),
                target: FixedQ32::from_raw(target * 256),
                evidence_digest: Digest32::of_bytes(&(index as u64).to_be_bytes()),
            })
            .collect(),
    )
    .expect("rows")
}

fn request(base: &CellHeadV1) -> CellHeadCoordinateRequestV1 {
    CellHeadCoordinateRequestV1 {
        expected_base_head_digest: base.head_digest(),
        candidate_generation: base.generation().next().expect("next"),
        action_id: id("action:a"),
        address: CellHeadParameterAddressV1::Bias {
            row: CellHeadRowV1::Action(0),
        },
        layer_id: id("layer:action"),
        parameter_id: id("parameter:action-a-bias"),
        lower_bound: FixedQ32::from_raw(-4096),
        upper_bound: FixedQ32::from_raw(4096),
        evidence_digest: Digest32::of_bytes(b"numeric-fixture-not-authentication"),
        output_difference_budget_q24: 16,
    }
}

#[test]
fn observed_targets_change_exact_bias_and_leave_every_other_parameter_unchanged() {
    let base = head(/*bias*/ 0, /*selected_weight*/ 0);
    let frozen = base.clone();
    let first =
        propose_observed_action_bias_v1(&base, &rows(&[3, 6, 9]), &request(&base), &mut || Ok(()))
            .expect("proposal");
    let second =
        propose_observed_action_bias_v1(&base, &rows(&[-3, -6, -9]), &request(&base), &mut || {
            Ok(())
        })
        .expect("proposal");
    let first_head = first.candidate().expect("candidate").head();
    assert_eq!(first_head.weights_q24(), base.weights_q24());
    assert_eq!(first_head.bias_q24(), &[6, 17, 19, 128]);
    assert_eq!((first.base_loss_q48, first.candidate_loss_q48), (126, 18));
    assert_eq!(
        second.candidate().expect("candidate").head().bias_q24(),
        &[-6, 17, 19, 128]
    );
    assert_eq!(base, frozen);
    assert_ne!(first.rows_digest, second.rows_digest);
    assert_eq!(
        first_head.generation(),
        base.generation().next().expect("next")
    );
}

#[test]
fn exact_solver_matches_independent_enumeration_of_all_legal_integer_steps() {
    for old in -4..=4 {
        let base = head(old, /*selected_weight*/ 0);
        for targets in [vec![-7, 4, 1], vec![3, 4], vec![-4, -3], vec![old, old]] {
            for (lower, upper) in [(-9, 9), (-4, -1), (1, 7), (0, 0)] {
                let mut req = request(&base);
                req.lower_bound = FixedQ32::from_raw(lower * 256);
                req.upper_bound = FixedQ32::from_raw(upper * 256);
                let observed = rows(&targets);
                let found = propose_observed_action_bias_v1(&base, &observed, &req, &mut || Ok(()))
                    .expect("solve");
                let old_loss: u128 = targets
                    .iter()
                    .map(|target| {
                        (i128::from(*target) - i128::from(old))
                            .unsigned_abs()
                            .pow(2)
                    })
                    .sum();
                let best = (lower..=upper)
                    .map(|step| {
                        let loss: u128 = targets
                            .iter()
                            .map(|target| {
                                (i128::from(*target) - i128::from(old + step))
                                    .unsigned_abs()
                                    .pow(2)
                            })
                            .sum();
                        (loss, step.unsigned_abs(), step)
                    })
                    .min()
                    .expect("nonempty interval");
                if best.0 < old_loss && best.2 != 0 {
                    assert_eq!((found.candidate_loss_q48, found.step_q24), (best.0, best.2));
                    assert!(found.candidate().is_some());
                } else {
                    assert_eq!((found.candidate_loss_q48, found.step_q24), (old_loss, 0));
                    assert!(found.candidate().is_none());
                }
            }
        }
    }
}

#[test]
fn fractional_bounds_are_inward_rounded_without_rounding_targets() {
    let base = head(/*bias*/ 0, /*selected_weight*/ 0);
    let mut req = request(&base);
    req.lower_bound = FixedQ32::from_raw(-511);
    req.upper_bound = FixedQ32::from_raw(511);
    let found = propose_observed_action_bias_v1(&base, &rows(&[9]), &req, &mut || Ok(()))
        .expect("bounded solve");
    assert_eq!(found.step_q24, 1);
    let mut nonexact = rows(&[9]).observations().to_vec();
    nonexact[0].target = FixedQ32::from_raw(9 * 256 + 1);
    let nonexact =
        ObservedActionRowsV1::new(Digest32::of_bytes(b"units"), nonexact).expect("numeric rows");
    assert_eq!(
        propose_observed_action_bias_v1(&base, &nonexact, &req, &mut || Ok(()))
            .expect_err("no implicit quantization"),
        ObservedActionBiasErrorV1::NonExactTarget
    );
}

#[test]
fn nonconstant_row_wrong_action_and_duplicate_samples_are_rejected() {
    let base = head(/*bias*/ 0, /*selected_weight*/ 1);
    assert_eq!(
        propose_observed_action_bias_v1(&base, &rows(&[3]), &request(&base), &mut || Ok(()))
            .expect_err("not constant"),
        ObservedActionBiasErrorV1::NonConstantAction
    );
    let base = head(/*bias*/ 0, /*selected_weight*/ 0);
    let mut req = request(&base);
    req.action_id = id("action:b");
    assert_eq!(
        propose_observed_action_bias_v1(&base, &rows(&[3]), &req, &mut || Ok(()))
            .expect_err("action differs"),
        ObservedActionBiasErrorV1::ActionMismatch
    );
    let one = rows(&[3]).observations()[0].clone();
    assert_eq!(
        ObservedActionRowsV1::new(Digest32::of_bytes(b"units"), vec![one.clone(), one])
            .expect_err("duplicate observation"),
        ObservedActionBiasErrorV1::InvalidRows
    );
}

#[test]
fn cancellation_during_observation_scan_never_materializes_a_candidate() {
    let base = head(/*bias*/ 0, /*selected_weight*/ 0);
    let mut calls = 0;
    let result =
        propose_observed_action_bias_v1(&base, &rows(&[1, 2, 3]), &request(&base), &mut || {
            calls += 1;
            if calls == 3 {
                Err(ObservedActionBiasErrorV1::WorkStopped)
            } else {
                Ok(())
            }
        });
    assert_eq!(
        result.expect_err("cancelled"),
        ObservedActionBiasErrorV1::WorkStopped
    );
    assert_eq!(calls, 3);
}

#[test]
fn maximum_legal_loss_and_step_fit_exactly_without_clipping_or_overflow() {
    let limit = MAX_CELL_HEAD_Q24_V1;
    let base = head(-limit, /*selected_weight*/ 0);
    let mut req = request(&base);
    req.lower_bound = FixedQ32::from_raw(i64::MIN);
    req.upper_bound = FixedQ32::from_raw(i64::MAX);
    req.output_difference_budget_q24 = u64::MAX;
    let observed = rows(&vec![limit; 4096]);
    let proposed = propose_observed_action_bias_v1(&base, &observed, &req, &mut || Ok(()))
        .expect("extreme exact solve");
    assert_eq!(proposed.base_loss_q48, 1_u128 << 68);
    assert_eq!(proposed.candidate_loss_q48, 0);
    assert_eq!(proposed.step_q24, 2 * limit);
    assert_eq!(
        proposed.candidate().expect("candidate").head().bias_q24()[0],
        limit
    );
    assert_eq!(
        propose_observed_action_bias_v1(&base, &rows(&[limit + 1]), &req, &mut || Ok(()))
            .expect_err("out-of-domain target"),
        ObservedActionBiasErrorV1::TargetOutOfRange
    );
}
