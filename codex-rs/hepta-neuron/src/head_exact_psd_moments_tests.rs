use super::*;
use crate::CellHeadV1;
use crate::HeadPsdIntegerSignV1;
use crate::HeadPsdMomentSourceV1;
use crate::HeadPsdMomentSumErrorV1;
use crate::HeadPsdMomentSumV1;
use crate::HeadRidgeConfigV1;
use crate::HeadStatisticsV1;
use crate::HeadTrainingRowV1;
use crate::canonical_cell_head_digest_v1;
use crate::compile_head_exact_psd_ridge_v1;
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

fn integer(value: i128) -> HeadPsdIntegerV1 {
    let sign = if value < 0 {
        HeadPsdIntegerSignV1::Negative
    } else {
        HeadPsdIntegerSignV1::Nonnegative
    };
    let mut word = value.unsigned_abs();
    let mut words = Vec::new();
    while word != 0 {
        words.push(word as u32);
        word >>= 32;
    }
    must(HeadPsdIntegerV1::from_le_words(sign, words))
}

fn fixture() -> (CellHeadV1, HeadLearningContractV1, HeadRidgeConfigV1) {
    let cell = must(StableId::new("cell:exact-psd"));
    let generation = must(Generation::new(/*value*/ 1));
    let encoder = Digest32::of_bytes(b"exact-psd:encoder");
    let weights = vec![0, Q / 4, 0];
    let bias = vec![0, Q / 8, Q / 4];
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
    let head = must(CellHeadV1::new(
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
    let action_ids = vec![must(StableId::new("action:score"))];
    let contract = HeadLearningContractV1 {
        encoder_digest: encoder,
        feature_schema_digest: Digest32::of_bytes(b"exact-psd:features"),
        normalization_digest: Digest32::of_bytes(b"exact-psd:identity"),
        target_units_digest: Digest32::of_bytes(b"exact-psd:target"),
        objective_digest: head_ridge_objective_digest_v1(Q as u32),
        prior_digest: must(head_ridge_prior_digest_v1(&head, &action_ids)),
        generation,
        feature_width: 1,
        action_ids,
    };
    let config = HeadRidgeConfigV1 {
        regularization_q24: Q as u32,
        maximum_delta_squared_q48: u128::MAX,
        maximum_per_action_error_q24: 256,
    };
    (head, contract, config)
}

fn row(id: u8, feature: i64) -> HeadTrainingRowV1 {
    HeadTrainingRowV1 {
        sample_id: Digest32::of_bytes(&[id]),
        features_q24: vec![feature],
        targets_q24: vec![Q],
    }
}

fn declare(contract: HeadLearningContractV1, id: u8, x: i64) -> HeadExactPsdMomentsV1 {
    let stats = must(HeadStatisticsV1::from_rows(contract.clone(), &[row(id, x)]));
    let signed_q = if x > 0 { -Q } else { Q };
    must(HeadExactPsdMomentsV1::from_declared_moments(
        contract,
        vec![Digest32::of_bytes(&[id])],
        stats.gram_q48().to_vec(),
        stats.rhs_q48().to_vec(),
        [1, 0, i128::from(signed_q), i128::from(x.abs())]
            .map(integer)
            .to_vec(),
        [i128::from(x).pow(2), 0].map(integer).to_vec(),
    ))
}

#[test]
fn exact_ingress_compiles_the_same_candidate_as_original_native_rows() {
    let (prior, contract, config) = fixture();
    let x = (1 << 20) + 1;
    let moments = declare(contract.clone(), 1, x);
    let rows = must(HeadStatisticsV1::from_rows(contract, &[row(1, x)]));
    let actual = must(compile_head_exact_psd_ridge_v1(&moments, &prior, &config));
    let mut expected = must(compile_head_ridge_v1(&rows, &prior, &config));
    assert_ne!(actual.statistics_digest, expected.statistics_digest);
    expected.statistics_digest = moments.digest();
    assert_eq!(actual, expected);
    assert_eq!(moments.rank(), 1);
}

#[test]
fn distinct_large_congruences_merge_in_canonical_coordinates() {
    let (prior, contract, config) = fixture();
    let x = (1 << 20) + 1;
    let left = declare(contract.clone(), 1, x);
    let right = declare(contract.clone(), 2, -x);
    let a = HeadPsdMomentSumV1::from_source(HeadPsdMomentSourceV1::Exact(&left));
    let b = HeadPsdMomentSumV1::from_source(HeadPsdMomentSourceV1::Exact(&right));
    let merged = must(a.merge_exact(&b));
    assert_eq!(merged, must(b.merge_exact(&a)));
    assert_eq!(
        a.merge_exact(&a),
        Err(HeadPsdMomentSumErrorV1::DuplicateSample)
    );
    let rows = must(HeadStatisticsV1::from_rows(
        contract,
        &[row(1, x), row(2, -x)],
    ));
    let actual = must(compile_head_psd_sum_ridge_v1(&merged, &prior, &config));
    let mut expected = must(compile_head_ridge_v1(&rows, &prior, &config));
    expected.statistics_digest = merged.digest();
    assert_eq!(actual, expected);
}

#[test]
fn original_source_generation_and_regularization_binding_are_preserved() {
    let (prior, contract, mut config) = fixture();
    let moments = declare(contract.clone(), 1, (1 << 20) + 1);
    let before = moments.clone();
    config.regularization_q24 += 1;
    assert_eq!(
        compile_head_exact_psd_ridge_v1(&moments, &prior, &config),
        Err(crate::HeadRidgeErrorV1::Binding)
    );
    let mut altered = contract;
    altered.generation = must(Generation::new(/*value*/ 2));
    let stale = declare(altered, 2, (1 << 20) + 1);
    let a = HeadPsdMomentSumV1::from_source(HeadPsdMomentSourceV1::Exact(&moments));
    let b = HeadPsdMomentSumV1::from_source(HeadPsdMomentSourceV1::Exact(&stale));
    assert_eq!(
        a.merge_exact(&b),
        Err(HeadPsdMomentSumErrorV1::ContractMismatch)
    );
    assert_eq!(moments, before);
}
