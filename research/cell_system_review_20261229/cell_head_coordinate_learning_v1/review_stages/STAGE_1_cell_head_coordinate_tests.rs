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

