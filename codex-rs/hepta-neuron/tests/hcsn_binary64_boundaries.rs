use codex_hepta_neuron::hcsn_shadow_readout::FeatureOrigin;
use codex_hepta_neuron::hcsn_shadow_readout::FrozenFlowRow;
use codex_hepta_neuron::hcsn_shadow_readout::HcsnShadowReadoutV1;
use codex_hepta_neuron::hcsn_shadow_readout::ObservationLaw;
use codex_hepta_neuron::hcsn_shadow_readout::ReadoutError;
use codex_hepta_neuron::hcsn_shadow_readout::ReadoutScope;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use serde_json::Value;

const ARTIFACT: &[u8] = include_bytes!("fixtures/hcsn-readout-artifact.json");
const CONTRACT: &[u8] = include_bytes!("fixtures/hcsn-readout-contract.json");
const ROWS: &str = include_str!("fixtures/hcsn-readout-rows.json");

fn pin(s: &str) -> Digest32 {
    s.parse()
        .unwrap_or_else(|error| panic!("invalid frozen fixture digest: {error}"))
}

fn scope() -> ReadoutScope {
    ReadoutScope {
        artifact: pin("ab080b25cb96962c175cb94c99458024fdaa42b594510c63f046d38d83b153f4"),
        contract: pin("3938e14184cc480039927eaaf8f33254b66b54a172be9230da23dfee7119a0da"),
        origin: FeatureOrigin {
            observation_law: ObservationLaw::LegacyStepInitialActiveRisk,
            graph: pin("10cb32ee16ff7729f38d1841448e05cd76667b244dcd2d6d5d0f9b71e0157dad"),
            base_checkpoint: pin(
                "cfa0bb0d36956be45493263e34d3020b48a84f364f8a1d554d3beec65f4770e5",
            ),
        },
        support: pin("8e5aa7ea31bbb47c5d5f3a3bfcc60a7a1fd2f37f500c758629c320b30bac2926"),
        request: pin("16e61359d74386601a069a6ca2b07cf3ad061220cae4493eb443236eaca306c2"),
    }
}

fn row(v: &[f64]) -> FrozenFlowRow {
    FrozenFlowRow {
        expected_event_count: v[0],
        marked_event_count: [v[1], v[2]],
        initial_active_first_risk: v[3],
        margin: v[4],
        occupation_rate: v[5],
        continuation_value: v[6],
    }
}

fn with_head(bias: f64, weights: [f64; 7]) -> (HcsnShadowReadoutV1, FeatureOrigin) {
    let mut artifact: Value = serde_json::from_slice(ARTIFACT)
        .unwrap_or_else(|error| panic!("invalid frozen readout artifact: {error:?}"));
    artifact["readout"]["bias"]["bits"] = serde_json::json!([bias.to_bits()]);
    artifact["readout"]["weight"]["bits"] = serde_json::json!(weights.map(f64::to_bits));
    let bytes = serde_json::to_vec(&artifact)
        .unwrap_or_else(|error| panic!("could not encode readout fixture: {error:?}"));
    let s = ReadoutScope {
        artifact: Digest32::of_bytes(&bytes),
        ..scope()
    };
    (
        HcsnShadowReadoutV1::load(&bytes, CONTRACT, s)
            .unwrap_or_else(|error| panic!("could not load modified readout fixture: {error:?}")),
        s.origin,
    )
}

#[inline(never)]
fn original_fold(bias: f64, weights: [f64; 7], values: [f64; 7]) -> f64 {
    weights
        .iter()
        .zip(values)
        .fold(bias, |acc, (w, v)| acc + w * v)
}

fn compare(head: &HcsnShadowReadoutV1, origin: FeatureOrigin, values: [f64; 7], expected: f64) {
    let actual = head.predict(origin, row(&values));
    if expected.is_finite() {
        assert_eq!(
            actual
                .unwrap_or_else(|error| panic!(
                    "finite reference prediction was rejected: {error:?}"
                ))
                .to_bits(),
            expected.to_bits(),
        );
    } else {
        assert_eq!(actual, Err(ReadoutError::NonFinite));
    }
    assert_eq!(head.authority(), AuthorityPosture::DENY_ALL);
}

fn next(seed: &mut u64) -> u64 {
    *seed = seed.wrapping_add(0x9e37_79b9_7f4a_7c15);
    let mut value = *seed;
    value = (value ^ (value >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
    value = (value ^ (value >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
    value ^ (value >> 31)
}

fn next_finite(seed: &mut u64) -> f64 {
    loop {
        let value = f64::from_bits(next(seed));
        if value.is_finite() {
            return value;
        }
    }
}

#[test]
fn all_48_original_rows_retain_exact_rust_fold_bits() {
    let artifact: Value = serde_json::from_slice(ARTIFACT).unwrap();
    let bias = f64::from_bits(artifact["readout"]["bias"]["bits"][0].as_u64().unwrap());
    let weights: [f64; 7] = std::array::from_fn(|i| {
        f64::from_bits(artifact["readout"]["weight"]["bits"][i].as_u64().unwrap())
    });
    let s = scope();
    let head = HcsnShadowReadoutV1::load(ARTIFACT, CONTRACT, s).unwrap();
    let rows: Vec<[u64; 10]> = serde_json::from_str(ROWS).unwrap();
    assert_eq!(rows.len(), 48);
    for raw in rows {
        let values: [f64; 7] = std::array::from_fn(|i| f64::from_bits(raw[i]));
        compare(
            &head,
            s.origin,
            values,
            original_fold(bias, weights, values),
        );
    }
}

#[test]
fn boundary_values_retain_subnormal_normal_and_signed_zero_rounding() {
    let positive = [
        0,
        1,
        2,
        3,
        0x0007_ffff_ffff_ffff,
        0x0008_0000_0000_0000,
        0x000f_ffff_ffff_fffe,
        0x000f_ffff_ffff_ffff,
        0x0010_0000_0000_0000,
        0x0010_0000_0000_0001,
        0x3c9f_ffff_ffff_ffff,
        0x3ca0_0000_0000_0000,
        0x3ca0_0000_0000_0001,
        0x3fdf_ffff_ffff_ffff,
        0x3fe0_0000_0000_0000,
        0x3fef_ffff_ffff_ffff,
        0x3ff0_0000_0000_0000,
        0x3ff0_0000_0000_0001,
        0x3ff0_0000_0000_0002,
        0x3ff0_0000_0000_0003,
        0x3ff7_ffff_ffff_ffff,
        0x3ff8_0000_0000_0000,
        0x3ff8_0000_0000_0001,
        0x4000_0000_0000_0000,
        0x7fdf_ffff_ffff_ffff,
        0x7fe0_0000_0000_0000,
        0x7fef_ffff_ffff_fffe,
        0x7fef_ffff_ffff_ffff,
    ];
    let values: Vec<_> = positive
        .into_iter()
        .flat_map(|bits| [f64::from_bits(bits), f64::from_bits(bits | (1 << 63))])
        .collect();
    assert_eq!(values.len(), 56);
    for a in &values {
        let mut weights = [-0.0; 7];
        weights[0] = *a;
        let (head, origin) = with_head(-0.0, weights);
        for b in &values {
            let mut input = [1.0; 7];
            input[0] = *b;
            compare(&head, origin, input, original_fold(-0.0, weights, input));
        }
    }
}

#[test]
fn separate_multiply_and_ordered_accumulation_are_not_fused_or_reassociated() {
    let a = 1.0 + 2_f64.powi(-27);
    let b = 1.0 - 2_f64.powi(-27);
    let mut weights = [0.0; 7];
    let mut values = [0.0; 7];
    weights[0] = a;
    values[0] = b;
    let expected = original_fold(-1.0, weights, values);
    assert_eq!(expected.to_bits(), 0);
    assert_ne!(a.mul_add(b, -1.0).to_bits(), expected.to_bits());
    let (head, origin) = with_head(-1.0, weights);
    compare(&head, origin, values, expected);
    for (bias, weights, values) in [
        (-f64::MAX, [f64::MAX; 7], [2.0; 7]),
        (
            f64::MAX,
            [f64::MAX, -f64::MAX, 0.0, 0.0, 0.0, 0.0, 0.0],
            [1.0; 7],
        ),
        (-0.0, [-0.0; 7], [1.0; 7]),
        (
            1.0,
            [
                f64::from_bits(0x3ca0_0000_0000_0000),
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
            ],
            [1.0; 7],
        ),
        (
            f64::from_bits(0x3ff0_0000_0000_0001),
            [
                f64::from_bits(0x3ca0_0000_0000_0000),
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
            ],
            [1.0; 7],
        ),
    ] {
        let (head, origin) = with_head(bias, weights);
        compare(&head, origin, values, original_fold(bias, weights, values));
    }
}

#[test]
fn deterministic_full_bit_patterns_keep_the_original_finite_or_error_result() {
    let mut seed = 0xd67b_49c3_319a_b52e;
    for _ in 0..512 {
        let bias = next_finite(&mut seed);
        let weights = std::array::from_fn(|_| next_finite(&mut seed));
        let values = std::array::from_fn(|_| f64::from_bits(next(&mut seed)));
        let (head, origin) = with_head(bias, weights);
        compare(&head, origin, values, original_fold(bias, weights, values));
    }
}

#[test]
fn original_identity_rejection_precedes_nonfinite_and_overflow_together() {
    for weights in [[1.0; 7], [f64::MAX; 7]] {
        let (head, origin) = with_head(f64::MAX, weights);
        let wrong = FeatureOrigin {
            graph: Digest32::of_bytes(b"wrong origin"),
            ..origin
        };
        for value in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY, f64::MAX, 2.0] {
            assert_eq!(
                head.predict(wrong, row(&[value; 7])),
                Err(ReadoutError::Identity)
            );
        }
        assert_eq!(head.authority(), AuthorityPosture::DENY_ALL);
    }
}
