use std::sync::Arc;

use codex_hepta_types::ContractRegistryV1;
use codex_hepta_types::NumericProfileDefinitionV1;
use codex_hepta_types::NumericProfileV1;
use codex_hepta_types::RegistryDefinitionV1;
use codex_hepta_types::RegistryKindV1;
use pretty_assertions::assert_eq;

use super::*;
use crate::cell_test_support::checked;
use crate::cell_test_support::id;

const Q: i64 = 1 << 24;

fn profile(name: &str) -> HcsnNumeric32ProfileV1 {
    let normalization = checked(RegistryDefinitionV1::new(
        RegistryKindV1::Normalization,
        id(&format!("normalization:affine-{name}")),
        /*version*/ 1,
        "explicit dimensionless box1 numeric32",
    ));
    let digest = normalization.digest();
    let schema = checked(HcsnNumeric32ProfileV1::schema_definition(digest));
    let registry = checked(ContractRegistryV1::new_with_numeric_profiles(
        vec![normalization, schema],
        vec![checked(NumericProfileDefinitionV1::canonical(
            NumericProfileV1::SignedQ24NearestTiesEven,
        ))],
    ));
    checked(HcsnNumeric32ProfileV1::bind(Arc::new(registry), digest))
}

#[test]
fn affine_half_ties_round_the_complete_sum_including_bias() {
    let mut weights = vec![0; 1024];
    let mut bias = vec![0; 32];
    for (row, value) in [1, 3, 1, 3, -1, -3].into_iter().enumerate() {
        weights[row * 32] = value;
    }
    bias[..6].copy_from_slice(&[1, 1, 0, 0, -1, -1]);
    bias[31] = Q;
    let model = checked(HcsnQ24Affine32V1::new(
        profile("input"),
        profile("output"),
        weights,
        bias,
    ));
    let mut input = [0; 32];
    input[0] = Q / 2;
    let mut expected = [0; 32];
    expected[..6].copy_from_slice(&[2, 2, 0, 2, -2, -2]);
    expected[31] = Q;
    assert_eq!(checked(model.project(&input)), expected);
    input[0] = -Q / 2;
    expected[..6].copy_from_slice(&[0, 0, 0, -2, 0, 0]);
    assert_eq!(checked(model.project(&input)), expected);
}

#[test]
fn dense_1024_weight_box_extremes_remain_exact_without_clipping() {
    let sign = |index: usize| if index.is_multiple_of(2) { 1 } else { -1 };
    let weights = (0..32)
        .flat_map(|row| (0..32).map(move |column| sign(row) * sign(column) * (Q / 64)))
        .collect();
    let bias = (0..32).map(|row| sign(row) * (Q / 2)).collect();
    let model = checked(HcsnQ24Affine32V1::new(
        profile("input"),
        profile("output"),
        weights,
        bias,
    ));
    let input: [i64; 32] = std::array::from_fn(|column| sign(column) * Q);
    let expected: [i64; 32] = std::array::from_fn(|row| sign(row) * Q);
    assert_eq!(checked(model.project(&input)), expected);
    assert_eq!(checked(model.project(&input.map(|value| -value))), [0; 32]);
    assert!(model.project(&[Q + 1; 32]).is_err());
    assert!(model.project(&input[..31]).is_err());
}

#[test]
fn malformed_tensors_and_l1_violations_reject_before_arithmetic() {
    let input = profile("input");
    let output = profile("output");
    let mut cases = vec![
        (vec![0; 1023], vec![0; 32]),
        (vec![0; 1025], vec![0; 32]),
        (vec![0; 1024], vec![0; 31]),
    ];
    for value in [i64::MIN, Q + 1, -(Q + 1)] {
        let mut weights = vec![0; 1024];
        weights[0] = value;
        cases.push((weights, vec![0; 32]));
    }
    let mut weights = vec![0; 1024];
    weights[..2].copy_from_slice(&[Q, 1]);
    cases.push((weights, vec![0; 32]));
    let mut weights = vec![0; 1024];
    weights[0] = Q;
    let mut bias = vec![0; 32];
    bias[0] = 1;
    cases.push((weights, bias));
    for (weights, bias) in cases {
        assert!(HcsnQ24Affine32V1::new(input.clone(), output.clone(), weights, bias).is_err());
    }
}

#[test]
fn actual_tensors_and_both_registered_profiles_are_independently_bound() {
    let input = profile("input");
    let output = profile("output");
    let original = checked(HcsnQ24Affine32V1::new(
        input.clone(),
        output.clone(),
        vec![0; 1024],
        vec![0; 32],
    ));
    let other_profile = checked(HcsnQ24Affine32V1::new(
        output.clone(),
        input.clone(),
        vec![0; 1024],
        vec![0; 32],
    ));
    assert_eq!(original.weights_digest(), other_profile.weights_digest());
    assert_ne!(original.head_digest(), other_profile.head_digest());
    let mut weights = vec![0; 1024];
    weights[1023] = 1;
    let changed_weight = checked(HcsnQ24Affine32V1::new(
        input.clone(),
        output.clone(),
        weights,
        vec![0; 32],
    ));
    let mut bias = vec![0; 32];
    bias[31] = 1;
    let changed_bias = checked(HcsnQ24Affine32V1::new(input, output, vec![0; 1024], bias));
    assert_ne!(original.weights_digest(), changed_weight.weights_digest());
    assert_ne!(original.weights_digest(), changed_bias.weights_digest());
    assert_ne!(
        changed_weight.weights_digest(),
        changed_bias.weights_digest()
    );
    assert_ne!(original.head_digest(), changed_weight.head_digest());
}
