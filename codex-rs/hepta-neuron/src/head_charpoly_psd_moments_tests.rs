use super::*;
use crate::CellHeadV1;
use crate::HeadPsdMomentSourceV1;
use crate::HeadPsdMomentSumErrorV1;
use crate::HeadPsdMomentSumV1;
use crate::HeadRidgeConfigV1;
use crate::HeadRidgeErrorV1;
use crate::HeadSddMomentsV1;
use crate::HeadStatisticsV1;
use crate::HeadTrainingRowV1;
use crate::canonical_cell_head_digest_v1;
use crate::compile_head_charpoly_psd_ridge_v1;
use crate::compile_head_psd_sum_ridge_v1;
use crate::compile_head_ridge_v1;
use crate::head_ridge_objective_digest_v1;
use crate::head_ridge_prior_digest_v1;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;

fn must<T, E: fmt::Debug>(value: Result<T, E>) -> T {
    value.unwrap_or_else(|error| panic!("fixture: {error:?}"))
}

fn fixture() -> (CellHeadV1, HeadLearningContractV1, HeadRidgeConfigV1) {
    let cell = must(StableId::new("cell:charpoly-psd"));
    let generation = must(Generation::new(/*value*/ 1));
    let encoder = Digest32::of_bytes(b"charpoly-psd:encoder");
    let weights = vec![Q / 8, Q / 4, 0];
    let bias = vec![Q / 16, Q / 8, Q / 4];
    let digest = canonical_cell_head_digest_v1(
        &cell,
        generation,
        encoder,
        /*input_width*/ 1,
        /*action_width*/ 1,
        &weights,
        &bias,
        /*abstain_threshold_q24*/ Q / 2,
    );
    let prior = must(CellHeadV1::new(
        cell,
        generation,
        encoder,
        digest,
        /*input_width*/ 1,
        /*action_width*/ 1,
        weights,
        bias,
        /*abstain_threshold_q24*/ Q / 2,
    ));
    let actions = vec![must(StableId::new("action:score"))];
    let contract = HeadLearningContractV1 {
        encoder_digest: encoder,
        feature_schema_digest: Digest32::of_bytes(b"charpoly-psd:features"),
        normalization_digest: Digest32::of_bytes(b"charpoly-psd:identity"),
        target_units_digest: Digest32::of_bytes(b"charpoly-psd:target"),
        objective_digest: head_ridge_objective_digest_v1(Q as u32),
        prior_digest: must(head_ridge_prior_digest_v1(&prior, &actions)),
        generation,
        feature_width: 1,
        action_ids: actions,
    };
    let config = HeadRidgeConfigV1 {
        regularization_q24: Q as u32,
        maximum_delta_squared_q48: 4 * (Q as u128).pow(2),
        maximum_per_action_error_q24: 256,
    };
    (prior, contract, config)
}

fn row(id: u8, feature: i64) -> HeadTrainingRowV1 {
    HeadTrainingRowV1 {
        sample_id: Digest32::of_bytes(&[id]),
        features_q24: vec![feature],
        targets_q24: vec![Q],
    }
}

fn declare(
    contract: HeadLearningContractV1,
    rows: &[HeadTrainingRowV1],
) -> HeadCharpolyPsdMomentsV1 {
    let statistics = must(HeadStatisticsV1::from_rows(contract.clone(), rows));
    must(HeadCharpolyPsdMomentsV1::from_declared_moments(
        contract,
        rows.iter().map(|row| row.sample_id).collect(),
        statistics.gram_q48().to_vec(),
        statistics.rhs_q48().to_vec(),
    ))
}

#[test]
fn proofless_rank_one_admission_compiles_the_same_complete_solution_as_rows() {
    let (prior, contract, config) = fixture();
    let rows = [row(/*id*/ 1, (1 << 20) + 1)];
    let moments = declare(contract.clone(), &rows);
    let statistics = must(HeadStatisticsV1::from_rows(contract, &rows));
    let actual = must(compile_head_charpoly_psd_ridge_v1(
        &moments, &prior, &config,
    ));
    let mut expected = must(compile_head_ridge_v1(&statistics, &prior, &config));
    assert_ne!(actual.statistics_digest, expected.statistics_digest);
    expected.statistics_digest = moments.digest();
    assert_eq!(actual, expected);
    assert_eq!(moments.rank(), 1);
    assert_eq!(
        (
            moments.gram_q48(),
            moments.rhs_q48(),
            moments.sample_count()
        ),
        (
            statistics.gram_q48(),
            statistics.rhs_q48(),
            statistics.sample_count()
        )
    );
}

#[test]
fn proofless_leaves_merge_original_moments_and_apply_nonzero_prior_once() {
    let (prior, contract, config) = fixture();
    let x = (1 << 20) + 1;
    let left_row = row(/*id*/ 1, x);
    let right_row = row(/*id*/ 2, -x);
    let left = declare(contract.clone(), std::slice::from_ref(&left_row));
    let right = declare(contract.clone(), std::slice::from_ref(&right_row));
    let a = HeadPsdMomentSumV1::from_source(HeadPsdMomentSourceV1::Charpoly(&left));
    let b = HeadPsdMomentSumV1::from_source(HeadPsdMomentSourceV1::Charpoly(&right));
    let merged = must(a.merge_exact(&b));
    assert_eq!(merged, must(b.merge_exact(&a)));
    assert_eq!(
        a.merge_exact(&a),
        Err(HeadPsdMomentSumErrorV1::DuplicateSample)
    );
    let rows = must(HeadStatisticsV1::from_rows(
        contract,
        &[left_row, right_row],
    ));
    let actual = must(compile_head_psd_sum_ridge_v1(&merged, &prior, &config));
    let mut expected = must(compile_head_ridge_v1(&rows, &prior, &config));
    expected.statistics_digest = merged.digest();
    assert_eq!(actual, expected);
}

#[test]
fn proofless_contract_and_source_bindings_survive_solver_and_merge() {
    let (prior, contract, config) = fixture();
    let rows = [row(/*id*/ 1, (1 << 20) + 1)];
    let moments = declare(contract.clone(), &rows);
    let before = moments.clone();
    let mut changed_config = config.clone();
    changed_config.regularization_q24 += 1;
    assert_eq!(
        compile_head_charpoly_psd_ridge_v1(&moments, &prior, &changed_config),
        Err(HeadRidgeErrorV1::Binding)
    );
    let mut old_contract = contract.clone();
    old_contract.generation = must(Generation::new(/*value*/ 2));
    let stale = declare(old_contract, &[row(/*id*/ 2, (1 << 20) + 1)]);
    assert_eq!(
        compile_head_charpoly_psd_ridge_v1(&stale, &prior, &config),
        Err(HeadRidgeErrorV1::Binding)
    );
    let a = HeadPsdMomentSumV1::from_source(HeadPsdMomentSourceV1::Charpoly(&moments));
    let b = HeadPsdMomentSumV1::from_source(HeadPsdMomentSourceV1::Charpoly(&stale));
    assert_eq!(
        a.merge_exact(&b),
        Err(HeadPsdMomentSumErrorV1::ContractMismatch)
    );
    let mut altered = contract;
    altered.prior_digest = Digest32::of_bytes(b"different-prior");
    let other = declare(altered, &rows);
    assert_eq!(
        compile_head_charpoly_psd_ridge_v1(&other, &prior, &config),
        Err(HeadRidgeErrorV1::Binding)
    );
    assert_eq!(moments, before);
}

#[test]
fn proofless_declarations_reject_bad_shape_ids_bias_and_non_psd_grams() {
    use HeadCharpolyPsdMathErrorV1 as M;
    use HeadCharpolyPsdMomentsErrorV1 as E;
    let (_, contract, _) = fixture();
    let id = Digest32::of_bytes(b"sample");
    let q2 = i128::from(Q).pow(2);
    let admit = |ids, gram, rhs| {
        HeadCharpolyPsdMomentsV1::from_declared_moments(contract.clone(), ids, gram, rhs)
    };
    assert_eq!(
        admit(vec![id, id], vec![0, 0, 0, q2], vec![0, 0]),
        Err(E::DuplicateSample)
    );
    assert_eq!(admit(vec![id], vec![0, 0, q2], vec![0, 0]), Err(E::Shape));
    assert_eq!(admit(vec![id], vec![0, 0, 0, q2], vec![0]), Err(E::Shape));
    assert_eq!(
        admit(vec![id], vec![0, 0, 0, q2 - 1], vec![0, 0]),
        Err(E::BiasMoment)
    );
    assert_eq!(
        admit(vec![id], vec![0, 0, 0, q2], vec![0, 1]),
        Err(E::BiasMoment)
    );
    assert_eq!(
        admit(vec![id], vec![i128::MAX, 0, 0, q2], vec![0, 0]),
        Err(E::MomentRange)
    );
    assert_eq!(
        admit(vec![id], vec![1, i128::from(Q), 0, q2], vec![0, 0]),
        Err(E::Math(M::AsymmetricGram))
    );
    assert_eq!(
        admit(vec![id], vec![-1, 0, 0, q2], vec![0, 0]),
        Err(E::Math(M::NegativeCoefficient { degree: 0 }))
    );
}

#[test]
fn proofless_digest_is_canonical_and_binds_original_rhs_in_its_own_domain() {
    let (_, contract, _) = fixture();
    let rows = [row(/*id*/ 1, Q), row(/*id*/ 2, -Q)];
    let moments = declare(contract.clone(), &rows);
    let reverse = must(HeadCharpolyPsdMomentsV1::from_declared_moments(
        contract.clone(),
        rows.iter().rev().map(|row| row.sample_id).collect(),
        moments.gram_q48().to_vec(),
        moments.rhs_q48().to_vec(),
    ));
    assert_eq!(moments, reverse);
    let sdd = must(HeadSddMomentsV1::from_declared_moments(
        contract.clone(),
        rows.iter().map(|row| row.sample_id).collect(),
        moments.gram_q48().to_vec(),
        moments.rhs_q48().to_vec(),
    ));
    assert_ne!(moments.digest(), sdd.digest());
    let changed = must(HeadCharpolyPsdMomentsV1::from_declared_moments(
        contract,
        rows.iter().map(|row| row.sample_id).collect(),
        moments.gram_q48().to_vec(),
        moments.rhs_q48().iter().map(|value| value * 2).collect(),
    ));
    assert_ne!(moments.digest(), changed.digest());
}
