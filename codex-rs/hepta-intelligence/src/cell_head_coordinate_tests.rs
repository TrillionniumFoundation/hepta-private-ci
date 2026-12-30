use std::fmt::Debug;

use codex_hepta_neuron::HeadLearningContractV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use pretty_assertions::assert_eq;

use super::*;

const S: i64 = 1 << 24;
use CellHeadCoordinateDispositionV1 as D;
use CellHeadCoordinateErrorV1 as E;

fn must<T, E: Debug>(value: Result<T, E>) -> T {
    value.unwrap_or_else(|error| panic!("fixture failure: {error:?}"))
}
fn id(value: &str) -> StableId {
    must(StableId::new(value))
}
fn head_rows(width: usize, weights: Vec<i64>, bias: Vec<i64>) -> CellHeadV1 {
    let cell = id("cell:coordinate");
    let generation = must(Generation::new(/*value*/ 7));
    let encoder = Digest32::of_bytes(b"synthetic-coordinate-identity-encoder");
    let actions = bias.len() - 2;
    let digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, width, actions, &weights, &bias,
        /*abstain_threshold_q24*/ 0,
    );
    must(CellHeadV1::new(
        cell, generation, encoder, digest, width, actions, weights, bias,
        /*abstain_threshold_q24*/ 0,
    ))
}
fn head(weight: i64, bias: i64) -> CellHeadV1 {
    head_rows(/*width*/ 1, vec![weight, 0, 0], vec![bias, 0, 0])
}
fn rows(xs: &[i64], targets: &[i64]) -> Vec<HeadTrainingRowV1> {
    xs.iter()
        .zip(targets)
        .enumerate()
        .map(|(i, (&x, &target))| HeadTrainingRowV1 {
            sample_id: Digest32::of_bytes(&(i as u64).to_be_bytes()),
            features_q24: vec![x],
            targets_q24: vec![target],
        })
        .collect()
}
fn statistics(base: &CellHeadV1, rows: &[HeadTrainingRowV1]) -> HeadStatisticsV1 {
    must(HeadStatisticsV1::from_rows(
        HeadLearningContractV1 {
            encoder_digest: base.encoder_digest(),
            feature_schema_digest: Digest32::of_bytes(b"declared-schema"),
            normalization_digest: Digest32::of_bytes(b"declared-normalization"),
            target_units_digest: Digest32::of_bytes(b"declared-target-units"),
            objective_digest: Digest32::of_bytes(b"declared-objective"),
            prior_digest: Digest32::of_bytes(b"declared-prior"),
            generation: base.generation(),
            feature_width: base.input_width(),
            action_ids: (0..base.action_width())
                .map(|i| id(&format!("action:{i}")))
                .collect(),
        },
        rows,
    ))
}
fn request(base: &CellHeadV1) -> CellHeadCoordinateRequestV1 {
    CellHeadCoordinateRequestV1 {
        expected_base_head_digest: base.head_digest(),
        candidate_generation: must(base.generation().next()),
        action_id: id("action:0"),
        address: CellHeadParameterAddressV1::Weight {
            row: CellHeadRowV1::Action(0),
            feature: 0,
        },
        layer_id: id("layer:declared"),
        parameter_id: id("parameter:declared"),
        lower_bound: FixedQ32::from_raw(i64::MIN),
        upper_bound: FixedQ32::from_raw(i64::MAX),
        evidence_digest: Digest32::of_bytes(b"untrusted-numerical-fixture"),
        output_difference_budget_q24: u64::MAX,
    }
}
struct SyntheticIdentity;
impl SharedEncoderDriver for SyntheticIdentity {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: r.request_id.clone(),
            generation: r.generation,
            encoder_digest: r.encoder_digest,
            input_digest: r.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&r.input_features_q24),
            feature_vector_q24: r.input_features_q24.clone(),
        })
    }
}
fn batches(head: &CellHeadV1, rows: &[HeadTrainingRowV1]) -> Vec<SharedFeatureBatchV1> {
    let mut owner = must(SharedEncoderOwnerV1::new(
        head.encoder_digest(),
        head.generation(),
        SyntheticIdentity,
    ));
    rows.iter()
        .enumerate()
        .map(|(i, row)| {
            must(owner.encode_for_cells(
                &SharedEncoderRequestV1 {
                    request_id: id(&format!("execution:coordinate:{i}")),
                    generation: head.generation(),
                    encoder_digest: head.encoder_digest(),
                    input_digest: canonical_shared_encoder_input_digest_v1(&row.features_q24),
                    input_features_q24: row.features_q24.clone(),
                },
                &[head.cell_id().clone()],
            ))
        })
        .collect()
}
fn actual(
    proposal: &CellHeadCoordinateProposalV1,
    rows: &[HeadTrainingRowV1],
) -> CellHeadCoordinateLossV1 {
    let candidate = proposal.candidate_head().expect("proposed head");
    let old = batches(proposal.base_head(), rows);
    let new = batches(candidate, rows);
    must(evaluate_cell_head_coordinate_rows_v1(
        proposal,
        rows,
        &old.iter().zip(&new).collect::<Vec<_>>(),
    ))
}

#[test]
fn identical_moments_cannot_replace_original_rows_or_actual_integer_losses() {
    let base = head(/*weight*/ 1, /*bias*/ 0);
    let frozen = base.canonical_bytes();
    let a = rows(&[0, S / 2, S], &[0, 1, 2]);
    let b = rows(&[0, S / 2, S], &[2, -3, 4]);
    let sa = statistics(&base, &a);
    let sb = statistics(&base, &b);
    assert_eq!(sa, sb);
    let pa = must(propose_cell_head_coordinate_v1(
        &base,
        &sa,
        &a,
        &request(&base),
    ));
    let pb = must(propose_cell_head_coordinate_v1(
        &base,
        &sb,
        &b,
        &request(&base),
    ));
    assert_eq!(pa.decision(), pb.decision());
    assert_eq!(pa.decision().step_q24, Some(1));
    assert_eq!(
        pa.decision().surrogate_numerator_change,
        Some(-5 * SCALE * SCALE / 4)
    );
    assert_eq!(pa.candidate_head(), pb.candidate_head());
    assert_ne!(pa.rows_digest(), pb.rows_digest());
    assert_ne!(pa.statistics_digest(), pb.statistics_digest());
    assert_ne!(pa.proposal_digest(), pb.proposal_digest());
    let la = actual(&pa, &a);
    let lb = actual(&pb, &b);
    assert_eq!((la.base_loss_q48, la.candidate_loss_q48), (2, 0));
    assert_eq!((lb.base_loss_q48, lb.candidate_loss_q48), (22, 24));
    assert!(la.strictly_improves_provided_rows());
    assert!(!lb.strictly_improves_provided_rows());
    assert_eq!(
        evaluate_cell_head_coordinate_rows_v1(&pa, &b, &[]),
        Err(E::RowsChanged)
    );
    let mut reordered = rows(&[0, S / 2, S], &[0, 1, 2]);
    reordered.swap(0, 2);
    assert_eq!(statistics(&base, &reordered), sa);
    assert_eq!(
        evaluate_cell_head_coordinate_rows_v1(&pa, &reordered, &[]),
        Err(E::RowsChanged)
    );
    assert_eq!(base.canonical_bytes(), frozen);
    eprintln!(
        "HEPTA_COORDINATE_MOMENTS {{\"synthetic\":true,\"step\":1,\"surrogate_change\":{},\"a_losses\":[2,0],\"b_losses\":[22,24],\"a_rows\":\"{}\",\"b_rows\":\"{}\",\"candidate\":\"{}\"}}",
        pa.decision().surrogate_numerator_change.expect("change"),
        pa.rows_digest(),
        pb.rows_digest(),
        pa.candidate_head().expect("head").head_digest()
    );
}

#[test]
fn exact_optimizer_matches_direct_numerator_enumeration_with_signed_bounds() {
    let mut cases = 0;
    for old in -3..=3 {
        for target in -3..=3 {
            for x in [-3 * S, -S / 2, 0, S / 2, 3 * S] {
                let base = head(old, /*bias*/ 0);
                let data = rows(&[x], &[target]);
                let stats = statistics(&base, &data);
                let mut r = request(&base);
                r.lower_bound = FixedQ32::from_raw(-3 * 256 + 1);
                r.upper_bound = FixedQ32::from_raw(3 * 256 - 1);
                r.output_difference_budget_q24 = 23;
                let p = must(propose_cell_head_coordinate_v1(&base, &stats, &data, &r));
                assert_eq!(p.decision().feasible_step_q24, [-2, 2]);
                let before = (i128::from(x) * i128::from(old) - SCALE * i128::from(target)).pow(2);
                let (change, _, step) = (-2_i64..=2)
                    .map(|h| {
                        let after = (i128::from(x) * i128::from(old + h)
                            - SCALE * i128::from(target))
                        .pow(2);
                        (after - before, h.abs(), h)
                    })
                    .min()
                    .expect("five feasible integers");
                if x == 0 {
                    assert_eq!(
                        (p.decision().disposition, p.decision().step_q24),
                        (D::NoSignal, None)
                    );
                } else {
                    assert_eq!(
                        (
                            p.decision().step_q24,
                            p.decision().surrogate_numerator_change
                        ),
                        (Some(step), Some(change))
                    );
                }
                cases += 1;
            }
        }
    }
    assert_eq!(cases, 245);
    eprintln!(
        "HEPTA_COORDINATE_ENUMERATION {{\"cases\":245,\"steps_per_case\":5,\"direct_squared_numerator_oracle\":true}}"
    );
}

#[test]
fn zero_signal_zero_step_forced_worsening_and_empty_intersection_are_distinct() {
    let base = head(/*weight*/ 0, /*bias*/ 0);
    let no_signal = rows(&[0], &[1]);
    let signal = rows(&[S], &[0]);
    let mut r = request(&base);
    assert_eq!(
        must(propose_cell_head_coordinate_v1(
            &base,
            &statistics(&base, &no_signal),
            &no_signal,
            &r
        ))
        .decision()
        .disposition,
        D::NoSignal
    );
    let unchanged = must(propose_cell_head_coordinate_v1(
        &base,
        &statistics(&base, &signal),
        &signal,
        &r,
    ));
    assert_eq!(unchanged.decision().disposition, D::NoChange);
    assert!(unchanged.candidate_head().is_none());
    assert_eq!(
        evaluate_cell_head_coordinate_rows_v1(&unchanged, &signal, &[]),
        Err(E::NoCandidate)
    );
    r.lower_bound = FixedQ32::from_raw(1);
    r.upper_bound = FixedQ32::from_raw(512);
    let forced = must(propose_cell_head_coordinate_v1(
        &base,
        &statistics(&base, &signal),
        &signal,
        &r,
    ));
    assert_eq!(
        (
            forced.decision().disposition,
            forced.decision().step_q24,
            forced.decision().surrogate_numerator_change
        ),
        (D::SurrogateNotImproved, Some(1), Some(SCALE * SCALE))
    );
    assert!(forced.candidate_head().is_none());
    assert_eq!(
        must(propose_cell_head_coordinate_v1(
            &base,
            &statistics(&base, &no_signal),
            &no_signal,
            &r
        ))
        .decision()
        .disposition,
        D::NoSignal
    );
    r.output_difference_budget_q24 = 7;
    assert_eq!(
        propose_cell_head_coordinate_v1(&base, &statistics(&base, &signal), &signal, &r),
        Err(E::NoFeasibleStep)
    );
}

#[test]
fn bias_and_weight_proposals_use_actual_single_truncation_and_full_box_limits() {
    let base = head(/*weight*/ 1, /*bias*/ 0);
    let data = rows(&[-S / 2], &[1]);
    let mut r = request(&base);
    r.address = CellHeadParameterAddressV1::Bias {
        row: CellHeadRowV1::Action(0),
    };
    let p = must(propose_cell_head_coordinate_v1(
        &base,
        &statistics(&base, &data),
        &data,
        &r,
    ));
    assert_eq!(p.decision().step_q24, Some(1));
    let loss = actual(&p, &data);
    assert_eq!((loss.base_loss_q48, loss.candidate_loss_q48), (1, 1));
    assert!(!loss.strictly_improves_provided_rows());
    let base = head(S - 1, /*bias*/ 0);
    let data = rows(&[S], &[S]);
    let mut r = request(&base);
    r.output_difference_budget_q24 = 8;
    let p = must(propose_cell_head_coordinate_v1(
        &base,
        &statistics(&base, &data),
        &data,
        &r,
    ));
    assert_eq!(p.decision().step_q24, Some(1));
    assert_eq!(
        p.bounds().expect("bounds").action_rows()[0].absolute_difference_bound_q24,
        8
    );
    let endpoints = rows(&[-8 * S, 8 * S], &[0, 0]);
    let candidate = p.candidate_head().expect("head");
    let actual_endpoints: Vec<_> = batches(candidate, &endpoints)
        .iter()
        .map(|batch| must(candidate.evaluate(batch)).action_logits_q24[0])
        .collect();
    assert_eq!(actual_endpoints, [-8 * S, 8 * S]);
    assert!(actual(&p, &data).strictly_improves_provided_rows());
    eprintln!(
        "HEPTA_COORDINATE_TRUNCATION {{\"bias_step\":1,\"actual_losses\":[1,1],\"weight_step\":1,\"weight_budget\":8,\"candidate_endpoints\":[{},{}]}}",
        -8 * S,
        8 * S
    );
}

#[test]
fn binding_rejects_substitution_and_never_relabels_old_batches() {
    let base = head(/*weight*/ 0, /*bias*/ 0);
    let data = rows(&[S], &[1]);
    let stats = statistics(&base, &data);
    let r = request(&base);
    let p = must(propose_cell_head_coordinate_v1(&base, &stats, &data, &r));
    let old = batches(&base, &data);
    assert!(matches!(
        evaluate_cell_head_coordinate_rows_v1(&p, &data, &[(&old[0], &old[0])]),
        Err(E::Evaluate(CellHeadError::GenerationMismatch))
    ));
    let different = rows(&[2 * S], &[1]);
    let new_wrong = batches(p.candidate_head().expect("head"), &different);
    assert_eq!(
        evaluate_cell_head_coordinate_rows_v1(&p, &data, &[(&old[0], &new_wrong[0])]),
        Err(E::BatchMismatch)
    );
    assert_eq!(
        propose_cell_head_coordinate_v1(&base, &stats, &[], &r),
        Err(E::EmptyStatistics)
    );
    assert_eq!(
        propose_cell_head_coordinate_v1(&base, &stats, &different, &r),
        Err(E::StatisticsMismatch)
    );
    for variant in 0..7 {
        let mut invalid = r.clone();
        match variant {
            0 => invalid.expected_base_head_digest = Digest32::of_bytes(b"wrong-head"),
            1 => invalid.candidate_generation = base.generation(),
            2 => invalid.evidence_digest = Digest32::ZERO,
            3 => {
                invalid.lower_bound = FixedQ32::ONE;
                invalid.upper_bound = FixedQ32::ZERO;
            }
            4 => invalid.action_id = id("action:wrong"),
            5 => {
                invalid.address = CellHeadParameterAddressV1::Bias {
                    row: CellHeadRowV1::Value,
                }
            }
            6 => {
                invalid.address = CellHeadParameterAddressV1::Weight {
                    row: CellHeadRowV1::Action(0),
                    feature: 1,
                }
            }
            _ => unreachable!(),
        }
        assert!(propose_cell_head_coordinate_v1(&base, &stats, &data, &invalid).is_err());
    }
    for variant in 0..4 {
        let mut changed = r.clone();
        match variant {
            0 => changed.layer_id = id("layer:other"),
            1 => changed.parameter_id = id("parameter:other"),
            2 => changed.evidence_digest = Digest32::of_bytes(b"other-evidence"),
            3 => changed.output_difference_budget_q24 = 8,
            _ => unreachable!(),
        }
        let q = must(propose_cell_head_coordinate_v1(
            &base, &stats, &data, &changed,
        ));
        assert_eq!(p.candidate_head(), q.candidate_head());
        assert_ne!(p.proposal_digest(), q.proposal_digest());
    }
    let invalid_base = head(S + 1, /*bias*/ 0);
    assert_eq!(
        propose_cell_head_coordinate_v1(
            &invalid_base,
            &statistics(&invalid_base, &data),
            &data,
            &request(&invalid_base)
        ),
        Err(E::BaseOutputsOutOfRange)
    );
}

#[test]
fn action_identity_selects_the_correct_rhs_and_keeps_other_rows_unchanged() {
    let base = head_rows(/*width*/ 1, vec![0, 0, 0, 0], vec![0, 0, 0, 0]);
    let mut data = rows(&[S], &[0]);
    data[0].targets_q24 = vec![-7, 3];
    let mut r = request(&base);
    r.action_id = id("action:1");
    r.address = CellHeadParameterAddressV1::Weight {
        row: CellHeadRowV1::Action(1),
        feature: 0,
    };
    let p = must(propose_cell_head_coordinate_v1(
        &base,
        &statistics(&base, &data),
        &data,
        &r,
    ));
    assert_eq!(p.decision().step_q24, Some(3));
    assert_eq!(
        p.candidate_head().expect("head").weights_q24(),
        &[0, 3, 0, 0]
    );
    let loss = actual(&p, &data);
    assert_eq!((loss.base_loss_q48, loss.candidate_loss_q48), (9, 0));
}

#[test]
fn maximum_row_count_and_both_coordinate_kinds_fit_checked_i128() {
    for is_bias in [false, true] {
        let base = if is_bias {
            head(/*weight*/ 0, -8 * S)
        } else {
            head(-S, /*bias*/ 0)
        };
        let data = rows(&vec![8 * S; 65_536], &vec![8 * S; 65_536]);
        let mut r = request(&base);
        if is_bias {
            r.address = CellHeadParameterAddressV1::Bias {
                row: CellHeadRowV1::Action(0),
            };
        }
        let p = must(propose_cell_head_coordinate_v1(
            &base,
            &statistics(&base, &data),
            &data,
            &r,
        ));
        assert_eq!(
            p.decision().step_q24,
            Some(if is_bias { 16 * S } else { 2 * S })
        );
        assert_eq!(
            p.decision().surrogate_numerator_change,
            Some(-(1_i128 << 120))
        );
        assert!(p.bounds().expect("bounds").candidate_outputs_in_range());
        eprintln!(
            "HEPTA_COORDINATE_I128 {{\"bias\":{is_bias},\"rows\":65536,\"a\":{},\"b\":{},\"step\":{},\"surrogate_change\":{}}}",
            p.decision().gram_diagonal_q48,
            p.decision().residual_q72,
            p.decision().step_q24.expect("step"),
            p.decision().surrogate_numerator_change.expect("change")
        );
    }
}
