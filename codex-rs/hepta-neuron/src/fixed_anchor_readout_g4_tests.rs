use super::*;
use crate::HeadLearningContractV1;
use crate::HeadLearningErrorV1;
use crate::HeadRidgeErrorV1;
use crate::HeadTrainingRowV1;
use crate::ridge_objective_digest_v1;
use crate::ridge_prior_digest_v1;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::fmt;

const ONE: i64 = 1 << 24;
const LAMBDA: u64 = 2 * ONE as u64;

fn must<T, E: fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("fixture: {error:?}"),
    }
}

fn encoder() -> Digest32 {
    Digest32::of_bytes(b"fixed-readout-encoder")
}

fn head(
    generation: u64,
    cell: &str,
    encoder: Digest32,
    weights: &[i64],
    bias: &[i64],
    threshold: i64,
) -> CellHeadV1 {
    let cell = must(StableId::new(cell));
    let generation = must(Generation::new(generation));
    let width = weights.len() / bias.len();
    let actions = bias.len() - 2;
    let digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, width, actions, weights, bias, threshold,
    );
    must(CellHeadV1::new(
        cell,
        generation,
        encoder,
        digest,
        width,
        actions,
        weights.to_vec(),
        bias.to_vec(),
        threshold,
    ))
}

fn anchor() -> CellHeadV1 {
    head(
        /*generation*/ 1,
        "cell:fixed-readout",
        encoder(),
        &[0, 0, 0],
        &[0, ONE / 8, ONE / 16],
        ONE,
    )
}

fn deployed(weight: i64, bias: i64) -> CellHeadV1 {
    head(
        /*generation*/ 3,
        "cell:fixed-readout",
        encoder(),
        &[weight, ONE / 4, ONE / 8],
        &[bias, ONE / 3, ONE / 4],
        ONE / 2,
    )
}

fn rows(prefix: &str, scale: i64) -> Vec<HeadTrainingRowV1> {
    [-1_i64, 1]
        .into_iter()
        .enumerate()
        .map(|(index, sign)| HeadTrainingRowV1 {
            sample_id: Digest32::of_bytes(format!("{prefix}:{index}").as_bytes()),
            features_q24: vec![sign * ONE],
            targets_q24: vec![sign * scale],
        })
        .collect()
}

fn statistics(anchor: &CellHeadV1, prefix: &str, scale: i64) -> HeadStatisticsV1 {
    let action_ids = vec![must(StableId::new("action:a"))];
    let contract = HeadLearningContractV1 {
        encoder_digest: anchor.encoder_digest(),
        feature_schema_digest: Digest32::of_bytes(b"fixed-readout-feature"),
        normalization_digest: Digest32::of_bytes(b"fixed-readout-normalization"),
        target_units_digest: Digest32::of_bytes(b"fixed-readout-utility"),
        objective_digest: must(ridge_objective_digest_v1(LAMBDA)),
        prior_digest: must(ridge_prior_digest_v1(anchor, &action_ids)),
        generation: anchor.generation(),
        feature_width: 1,
        action_ids,
    };
    must(HeadStatisticsV1::from_rows(contract, &rows(prefix, scale)))
}

#[test]
fn original_anchor_solve_preserves_the_deployed_auxiliary_head() {
    let anchor = head(
        /*generation*/ 1,
        "cell:fixed-readout",
        encoder(),
        &[ONE / 4, 0, 0],
        &[-ONE / 2, ONE / 8, ONE / 16],
        ONE,
    );
    let deployed = deployed(7 * ONE / 8, ONE / 4);
    let original = (anchor.clone(), deployed.clone());
    let statistics = statistics(&anchor, "observed", ONE);
    let fit = must(fit_fixed_anchor_readout_g4_v1(
        &statistics,
        &anchor,
        &deployed,
        LAMBDA,
    ));
    // X'X=2I and lambda=2: action weight=(2+2/4)/4, bias=(-1)/4.
    let expected = head(
        /*generation*/ 4,
        "cell:fixed-readout",
        encoder(),
        &[5 * ONE / 8, ONE / 4, ONE / 8],
        &[-ONE / 4, ONE / 3, ONE / 4],
        ONE / 2,
    );
    assert_eq!(fit.head(), &expected);
    assert_eq!(
        fit.training_fit().head,
        head(
            /*generation*/ 1,
            "cell:fixed-readout",
            encoder(),
            &[5 * ONE / 8, 0, 0],
            &[-ONE / 4, ONE / 8, ONE / 16],
            ONE
        )
    );
    assert_eq!(fit.training_fit().exact_normal_residual_q72, vec![0, 0]);
    assert_eq!(
        (
            fit.anchor_head_digest(),
            fit.deployed_head_digest(),
            fit.numeric_snapshot_digest(),
            fit.numeric_snapshot_bytes(),
            fit.regularization_q24()
        ),
        (
            anchor.head_digest(),
            deployed.head_digest(),
            must(statistics.snapshot_binding()).0,
            must(statistics.snapshot_binding()).1,
            LAMBDA
        )
    );
    assert!(fit.has_action_change());
    assert_eq!((anchor, deployed), original);
}

#[test]
fn no_update_is_relative_to_deployed_actions_despite_new_generation() {
    let anchor = anchor();
    let deployed = deployed(ONE / 2, /*bias*/ 0);
    let statistics = statistics(&anchor, "observed", ONE);
    let fit = must(fit_fixed_anchor_readout_g4_v1(
        &statistics,
        &anchor,
        &deployed,
        LAMBDA,
    ));
    assert!(!fit.has_action_change());
    assert_ne!(fit.head().head_digest(), deployed.head_digest());
    assert_ne!(
        fit.training_fit().head.weights_q24()[0],
        anchor.weights_q24()[0]
    );
    assert_eq!(
        fit.head(),
        &head(
            /*generation*/ 4,
            "cell:fixed-readout",
            encoder(),
            deployed.weights_q24(),
            deployed.bias_q24(),
            deployed.abstain_threshold_q24()
        )
    );
}

#[test]
fn change_back_to_anchor_is_not_mistaken_for_no_update() {
    let anchor = anchor();
    let deployed = deployed(ONE / 2, ONE / 4);
    let statistics = statistics(&anchor, "zero-target", /*scale*/ 0);
    let fit = must(fit_fixed_anchor_readout_g4_v1(
        &statistics,
        &anchor,
        &deployed,
        LAMBDA,
    ));
    assert_eq!(fit.training_fit().head, anchor);
    assert!(fit.has_action_change());
    assert_eq!(
        fit.head(),
        &head(
            /*generation*/ 4,
            "cell:fixed-readout",
            encoder(),
            &[0, ONE / 4, ONE / 8],
            &[0, ONE / 3, ONE / 4],
            ONE / 2
        )
    );
}

#[test]
fn distinct_snapshots_remain_bound_when_parameters_do_not_change() {
    let anchor = anchor();
    let deployed = deployed(ONE / 2, /*bias*/ 0);
    let left = statistics(&anchor, "left-source", ONE);
    let right = statistics(&anchor, "right-source", ONE);
    let left_fit = must(fit_fixed_anchor_readout_g4_v1(
        &left, &anchor, &deployed, LAMBDA,
    ));
    let right_fit = must(fit_fixed_anchor_readout_g4_v1(
        &right, &anchor, &deployed, LAMBDA,
    ));
    assert_eq!(left.contract(), right.contract());
    assert_eq!(left.sample_count(), right.sample_count());
    assert_eq!(left_fit.head(), right_fit.head());
    assert!(!left_fit.has_action_change());
    assert!(!right_fit.has_action_change());
    assert_ne!(
        left_fit.numeric_snapshot_digest(),
        right_fit.numeric_snapshot_digest()
    );
    assert_eq!(
        (
            left_fit.numeric_snapshot_digest(),
            left_fit.numeric_snapshot_bytes()
        ),
        must(left.snapshot_binding())
    );
    assert_eq!(
        (
            right_fit.numeric_snapshot_digest(),
            right_fit.numeric_snapshot_bytes()
        ),
        must(right.snapshot_binding())
    );
}

#[test]
fn rejects_wrong_generations_and_deployed_identity_or_geometry() {
    let anchor = anchor();
    let valid = deployed(ONE / 2, /*bias*/ 0);
    let statistics = statistics(&anchor, "observed", ONE);
    assert_eq!(
        crate::fit_fixed_anchor_readout_successor_v1(&statistics, &anchor, &valid, LAMBDA).err(),
        Some(FixedAnchorReadoutErrorV1::GenerationMismatch)
    );
    for generation in [1, 2, 4] {
        let wrong = head(
            generation,
            "cell:fixed-readout",
            encoder(),
            valid.weights_q24(),
            valid.bias_q24(),
            valid.abstain_threshold_q24(),
        );
        assert_eq!(
            fit_fixed_anchor_readout_g4_v1(&statistics, &anchor, &wrong, LAMBDA,).err(),
            Some(FixedAnchorReadoutErrorV1::GenerationMismatch)
        );
    }
    assert_eq!(
        fit_fixed_anchor_readout_g4_v1(&statistics, &valid, &valid, LAMBDA,).err(),
        Some(FixedAnchorReadoutErrorV1::GenerationMismatch)
    );
    for wrong in [
        head(
            /*generation*/ 3,
            "cell:other",
            encoder(),
            valid.weights_q24(),
            valid.bias_q24(),
            valid.abstain_threshold_q24(),
        ),
        head(
            /*generation*/ 3,
            "cell:fixed-readout",
            Digest32::of_bytes(b"other-encoder"),
            valid.weights_q24(),
            valid.bias_q24(),
            valid.abstain_threshold_q24(),
        ),
        head(
            /*generation*/ 3,
            "cell:fixed-readout",
            encoder(),
            &[0; 6],
            &[0; 3],
            ONE,
        ),
        head(
            /*generation*/ 3,
            "cell:fixed-readout",
            encoder(),
            &[0; 4],
            &[0; 4],
            ONE,
        ),
    ] {
        assert_eq!(
            fit_fixed_anchor_readout_g4_v1(&statistics, &anchor, &wrong, LAMBDA,).err(),
            Some(FixedAnchorReadoutErrorV1::DeployedHeadMismatch)
        );
    }
}

#[test]
fn moving_prior_cannot_be_relabelled_as_the_original_anchor() {
    let anchor = anchor();
    let deployed = deployed(ONE / 2, /*bias*/ 0);
    let moving = statistics(&deployed, "observed", ONE);
    assert_eq!(
        fit_fixed_anchor_readout_g4_v1(&moving, &anchor, &deployed, LAMBDA,).err(),
        Some(FixedAnchorReadoutErrorV1::Fit(HeadRidgeErrorV1::Contract(
            HeadLearningErrorV1::HeadMismatch
        ),))
    );
    let mut renamed = moving.contract().clone();
    renamed.generation = anchor.generation();
    let renamed = must(HeadStatisticsV1::from_rows(renamed, &rows("observed", ONE)));
    assert_eq!(
        fit_fixed_anchor_readout_g4_v1(&renamed, &anchor, &deployed, LAMBDA,).err(),
        Some(FixedAnchorReadoutErrorV1::Fit(
            HeadRidgeErrorV1::PriorMismatch
        ))
    );
    let original = statistics(&anchor, "observed", ONE);
    assert_eq!(
        fit_fixed_anchor_readout_g4_v1(&original, &anchor, &deployed, ONE as u64,).err(),
        Some(FixedAnchorReadoutErrorV1::Fit(
            HeadRidgeErrorV1::ObjectiveMismatch
        ))
    );
}

#[test]
fn multiple_action_rows_and_biases_preserve_every_g3_auxiliary_parameter() {
    let anchor = head(
        /*generation*/ 1,
        "cell:wide-readout",
        encoder(),
        &[ONE / 4, 0, 0, ONE / 2, 0, 0, 0, 0],
        &[0, 0, ONE / 8, ONE / 16],
        ONE,
    );
    let deployed = head(
        /*generation*/ 3,
        "cell:wide-readout",
        encoder(),
        &[
            3 * ONE / 4,
            -ONE / 2,
            ONE / 8,
            -ONE,
            3 * ONE / 8,
            -ONE / 8,
            ONE / 16,
            ONE / 8,
        ],
        &[ONE / 4, -ONE / 4, ONE / 2, ONE / 4],
        ONE / 3,
    );
    let actions = vec![
        must(StableId::new("action:a")),
        must(StableId::new("action:b")),
    ];
    let contract = HeadLearningContractV1 {
        encoder_digest: encoder(),
        feature_schema_digest: Digest32::of_bytes(b"wide-features"),
        normalization_digest: Digest32::of_bytes(b"wide-normalization"),
        target_units_digest: Digest32::of_bytes(b"wide-targets"),
        objective_digest: must(ridge_objective_digest_v1(LAMBDA)),
        prior_digest: must(ridge_prior_digest_v1(&anchor, &actions)),
        generation: anchor.generation(),
        feature_width: 2,
        action_ids: actions,
    };
    let rows: Vec<_> = [[ONE, 0], [-ONE, 0], [0, ONE], [0, -ONE]]
        .into_iter()
        .enumerate()
        .map(|(index, x)| HeadTrainingRowV1 {
            sample_id: Digest32::of_bytes(format!("wide:{index}").as_bytes()),
            features_q24: x.to_vec(),
            targets_q24: vec![x[0], 2 * x[1]],
        })
        .collect();
    let statistics = must(HeadStatisticsV1::from_rows(contract, &rows));
    let original = (anchor.clone(), deployed.clone());
    let fit = must(fit_fixed_anchor_readout_g4_v1(
        &statistics,
        &anchor,
        &deployed,
        LAMBDA,
    ));
    assert_eq!(
        fit.head(),
        &head(
            /*generation*/ 4,
            "cell:wide-readout",
            encoder(),
            &[
                5 * ONE / 8,
                0,
                0,
                5 * ONE / 4,
                3 * ONE / 8,
                -ONE / 8,
                ONE / 16,
                ONE / 8
            ],
            &[0, 0, ONE / 2, ONE / 4],
            ONE / 3,
        )
    );
    assert_eq!(fit.training_fit().exact_normal_residual_q72, vec![0; 6]);
    assert_eq!((anchor, deployed), original);
}

#[test]
fn new_unique_members_remain_bound_when_the_g4_parameters_do_not_change() {
    let anchor = anchor();
    let deployed = deployed(/*weight*/ 0, /*bias*/ 0);
    let original = statistics(&anchor, "retained", /*scale*/ 0);
    let mut cumulative_rows = rows("retained", /*scale*/ 0);
    cumulative_rows.push(HeadTrainingRowV1 {
        sample_id: Digest32::of_bytes(b"new-unique-member"),
        features_q24: vec![0],
        targets_q24: vec![0],
    });
    let cumulative = must(HeadStatisticsV1::from_rows(
        original.contract().clone(),
        &cumulative_rows,
    ));
    let before = must(fit_fixed_anchor_readout_g4_v1(
        &original, &anchor, &deployed, LAMBDA,
    ));
    let after = must(fit_fixed_anchor_readout_g4_v1(
        &cumulative,
        &anchor,
        &deployed,
        LAMBDA,
    ));
    assert_eq!(before.head(), after.head());
    assert!(!before.has_action_change());
    assert!(!after.has_action_change());
    assert_eq!((original.sample_count(), cumulative.sample_count()), (2, 3));
    assert_ne!(
        before.numeric_snapshot_digest(),
        after.numeric_snapshot_digest()
    );
    assert!(before.numeric_snapshot_bytes() < after.numeric_snapshot_bytes());
    assert_eq!(
        (
            after.numeric_snapshot_digest(),
            after.numeric_snapshot_bytes()
        ),
        must(cumulative.snapshot_binding())
    );
    // Reusing an existing member identity with changed values cannot add a row.
    cumulative_rows[2].sample_id = cumulative_rows[0].sample_id;
    assert!(HeadStatisticsV1::from_rows(original.contract().clone(), &cumulative_rows).is_err());
}
