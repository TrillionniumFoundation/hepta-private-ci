use super::*;
use crate::CellHeadV1;
use crate::HeadRidgeConfigV1;
use crate::HeadRidgeErrorV1;
use crate::HeadStatisticsV1;
use crate::HeadTrainingRowV1;
use crate::canonical_cell_head_digest_v1;
use crate::compile_head_ridge_v1;
use crate::compile_head_sdd_ridge_v1;
use crate::head_ridge_objective_digest_v1;
use crate::head_ridge_prior_digest_v1;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;
const Q2: i128 = (Q as i128) * (Q as i128);

fn must<T, E: fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("fixture: {error:?}"),
    }
}

fn prior() -> CellHeadV1 {
    let id = must(StableId::new("cell:sdd"));
    let generation = must(Generation::new(1));
    let encoder = Digest32::of_bytes(b"sdd:synthetic-encoder");
    let weights = vec![Q / 2, Q / 4, 0];
    let bias = vec![-Q / 2, Q / 8, Q / 4];
    let digest =
        canonical_cell_head_digest_v1(&id, generation, encoder, 1, 1, &weights, &bias, Q / 2);
    must(CellHeadV1::new(
        id,
        generation,
        encoder,
        digest,
        1,
        1,
        weights,
        bias,
        Q / 2,
    ))
}

fn contract() -> HeadLearningContractV1 {
    let head = prior();
    let actions = vec![must(StableId::new("action:score"))];
    HeadLearningContractV1 {
        encoder_digest: head.encoder_digest(),
        feature_schema_digest: Digest32::of_bytes(b"sdd:x"),
        normalization_digest: Digest32::of_bytes(b"sdd:identity"),
        target_units_digest: Digest32::of_bytes(b"sdd:target"),
        objective_digest: head_ridge_objective_digest_v1(Q as u32),
        prior_digest: must(head_ridge_prior_digest_v1(&head, &actions)),
        generation: head.generation(),
        feature_width: 1,
        action_ids: actions,
    }
}

fn id(value: u8) -> Digest32 {
    Digest32::of_bytes(&[value])
}

fn rows() -> Vec<HeadTrainingRowV1> {
    vec![
        HeadTrainingRowV1 {
            sample_id: id(1),
            features_q24: vec![-Q],
            targets_q24: vec![-Q],
        },
        HeadTrainingRowV1 {
            sample_id: id(2),
            features_q24: vec![Q],
            targets_q24: vec![3 * Q],
        },
    ]
}

fn import(rows: &[HeadTrainingRowV1]) -> HeadSddMomentsV1 {
    let statistics = must(HeadStatisticsV1::from_rows(contract(), rows));
    must(HeadSddMomentsV1::from_declared_moments(
        contract(),
        rows.iter().map(|row| row.sample_id).collect(),
        statistics.gram_q48().to_vec(),
        statistics.rhs_q48().to_vec(),
    ))
}

fn config() -> HeadRidgeConfigV1 {
    HeadRidgeConfigV1 {
        regularization_q24: Q as u32,
        maximum_delta_squared_q48: (4 * Q2) as u128,
        maximum_per_action_error_q24: 0,
    }
}

#[test]
fn sdd_candidate_equals_row_witness_but_identity_domain_is_distinct() {
    let data = rows();
    let original = must(HeadStatisticsV1::from_rows(contract(), &data));
    let declared = import(&data);
    let actual = must(compile_head_sdd_ridge_v1(&declared, &prior(), &config()));
    let mut expected = must(compile_head_ridge_v1(&original, &prior(), &config()));
    assert_ne!(declared.digest(), must(original.digest()));
    expected.statistics_digest = declared.digest();
    assert_eq!(actual, expected);
    assert_eq!(actual.candidate.weights_q24(), &[5 * Q / 4, Q / 4, 0]);
    assert_eq!(actual.candidate.bias_q24(), &[Q / 4, Q / 8, Q / 4]);
    assert_eq!(declared.minimum_diagonal_margin_q48(), 2 * Q2);
}

#[test]
fn weak_sdd_shards_merge_in_either_order_with_identical_declaration() {
    let data = rows();
    let left = import(&data[..1]);
    let right = import(&data[1..]);
    assert_eq!(left.minimum_diagonal_margin_q48(), 0);
    assert_eq!(right.minimum_diagonal_margin_q48(), 0);
    let merged = must(left.merge_exact(&right));
    assert_eq!(merged, must(right.merge_exact(&left)));
    assert_eq!(merged, import(&data));
    assert_eq!(merged.digest(), import(&data).digest());
    assert_eq!(merged.sample_ids().len(), 2);
    assert_eq!(
        left.merge_exact(&left),
        Err(HeadSddMomentsErrorV1::DuplicateSample)
    );
    let mut other_contract = contract();
    other_contract.target_units_digest = Digest32::of_bytes(b"different-units");
    let other = must(HeadSddMomentsV1::from_declared_moments(
        other_contract,
        vec![id(3)],
        right.gram_q48().to_vec(),
        right.rhs_q48().to_vec(),
    ));
    assert_eq!(
        left.merge_exact(&other),
        Err(HeadSddMomentsErrorV1::ContractMismatch)
    );
}

#[test]
fn declaration_rejects_sample_shape_and_contract_boundaries() {
    use HeadSddMomentsErrorV1 as E;
    let good = import(&rows());
    let check_ids = |ids| {
        HeadSddMomentsV1::from_declared_moments(
            contract(),
            ids,
            good.gram_q48().to_vec(),
            good.rhs_q48().to_vec(),
        )
    };
    assert_eq!(check_ids(vec![]), Err(E::Capacity));
    assert_eq!(check_ids(vec![id(1); MAX_ROWS + 1]), Err(E::Capacity));
    assert_eq!(check_ids(vec![id(1), id(1)]), Err(E::DuplicateSample));
    assert_eq!(
        check_ids(vec![id(1), Digest32::ZERO]),
        Err(E::InvalidSample)
    );
    assert_eq!(
        HeadSddMomentsV1::from_declared_moments(
            contract(),
            vec![id(1), id(2)],
            vec![Q2; 3],
            vec![0; 2]
        ),
        Err(E::Shape)
    );
    assert_eq!(
        HeadSddMomentsV1::from_declared_moments(
            contract(),
            vec![id(1), id(2)],
            good.gram_q48().to_vec(),
            vec![0]
        ),
        Err(E::Shape)
    );
    let mut bad = contract();
    bad.feature_width = 65;
    assert_eq!(
        HeadSddMomentsV1::from_declared_moments(bad, vec![id(1)], vec![], vec![]),
        Err(E::InvalidContract)
    );
}

#[test]
fn exact_moment_gate_rejects_invalid_bias_units_range_symmetry_and_sdd() {
    use HeadSddMomentsErrorV1 as E;
    let check =
        |g, t| HeadSddMomentsV1::from_declared_moments(contract(), vec![id(1), id(2)], g, t);
    let g = vec![2 * Q2, 0, 0, 2 * Q2];
    let cases = [
        (vec![2 * Q2, Q as i128, 0, 2 * Q2], E::AsymmetricGram),
        (vec![-Q2, 0, 0, 2 * Q2], E::NotDiagonallyDominant),
        (vec![Q2, 2 * Q2, 2 * Q2, 2 * Q2], E::NotDiagonallyDominant),
        (vec![i128::MIN, 0, 0, 2 * Q2], E::MomentRange),
        (vec![129 * Q2, 0, 0, 2 * Q2], E::MomentRange),
        (vec![2 * Q2, 0, 0, 2 * Q2 + 1], E::BiasMoment),
        (vec![2 * Q2, 1, 1, 2 * Q2], E::BiasMoment),
    ];
    for (bad, error) in cases {
        assert_eq!(check(bad, vec![0, 0]), Err(error));
    }
    assert_eq!(check(g.clone(), vec![0, 1]), Err(E::BiasMoment));
    assert_eq!(check(g.clone(), vec![129 * Q2, 0]), Err(E::MomentRange));
    assert_eq!(check(g, vec![0, 16 * Q2 + Q as i128]), Err(E::MomentRange));
}

#[test]
fn true_row_psd_without_sdd_is_explicitly_rejected_by_restricted_import() {
    let data = [HeadTrainingRowV1 {
        sample_id: id(8),
        features_q24: vec![2 * Q],
        targets_q24: vec![Q],
    }];
    let actual = must(HeadStatisticsV1::from_rows(contract(), &data));
    // (2,1)(2,1)^T is PSD, but its bias row has 1 < |2|.
    assert_eq!(
        HeadSddMomentsV1::from_declared_moments(
            contract(),
            vec![id(8)],
            actual.gram_q48().to_vec(),
            actual.rhs_q48().to_vec()
        ),
        Err(HeadSddMomentsErrorV1::NotDiagonallyDominant)
    );
}

#[test]
fn sdd_does_not_assert_joint_row_realizability_or_honest_moments() {
    // n=1 and zero feature mean would force x=0, yet Gxx=Q² here.
    // The admitted 2x2 positive-definite quadratic has rank 2 > n.
    let declaration = must(HeadSddMomentsV1::from_declared_moments(
        contract(),
        vec![id(9)],
        vec![Q2, 0, 0, Q2],
        vec![0, 0],
    ));
    assert_eq!(declaration.minimum_diagonal_margin_q48(), Q2);
    let good = import(&rows());
    let mut forged_g = good.gram_q48().to_vec();
    forged_g[0] += 4 * Q2;
    let forged = must(HeadSddMomentsV1::from_declared_moments(
        contract(),
        good.sample_ids().iter().copied().collect(),
        forged_g,
        good.rhs_q48().to_vec(),
    ));
    assert_ne!(good.digest(), forged.digest());
    let a = must(compile_head_sdd_ridge_v1(&good, &prior(), &config()));
    let b = must(compile_head_sdd_ridge_v1(&forged, &prior(), &config()));
    assert_ne!(a.candidate.head_digest(), b.candidate.head_digest());
    assert_eq!(b.candidate.weights_q24()[0], 5 * Q / 8);
}

#[test]
fn imported_path_keeps_actual_lambda_prior_and_delta_gates() {
    let good = import(&rows());
    let mut cfg = config();
    cfg.regularization_q24 = 0;
    assert_eq!(
        compile_head_sdd_ridge_v1(&good, &prior(), &cfg),
        Err(HeadRidgeErrorV1::InvalidRegularization)
    );
    cfg = config();
    cfg.regularization_q24 += 1;
    assert_eq!(
        compile_head_sdd_ridge_v1(&good, &prior(), &cfg),
        Err(HeadRidgeErrorV1::Binding)
    );
    cfg = config();
    cfg.maximum_delta_squared_q48 = 0;
    assert_eq!(
        compile_head_sdd_ridge_v1(&good, &prior(), &cfg),
        Err(HeadRidgeErrorV1::TrustRegion)
    );
}
