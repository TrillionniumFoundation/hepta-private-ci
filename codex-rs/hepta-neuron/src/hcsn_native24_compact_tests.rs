use pretty_assertions::assert_eq;

use super::*;

fn fixture(weights: [f64; 9]) -> (Vec<u8>, HcsnNative24CompactScopeV1) {
    let mut scope = HcsnNative24CompactScopeV1 {
        artifact: Digest32::of_bytes(b"pending"),
        profile: HcsnNative24CompactProfileV1::CompactNodalHostF64,
        construction_source: Digest32::of_bytes(b"test-source"),
        construction_result: Digest32::of_bytes(b"test-result"),
        construction_protocol: Digest32::of_bytes(b"test-protocol"),
        boundary: Digest32::of_bytes(b"test-boundary"),
    };
    let mut bytes = MAGIC.to_vec();
    for pin in [
        scope.profile.digest(),
        scope.construction_source,
        scope.construction_result,
        scope.construction_protocol,
        scope.boundary,
    ] {
        bytes.extend_from_slice(pin.as_array());
    }
    for weight in weights {
        bytes.extend_from_slice(&weight.to_bits().to_be_bytes());
    }
    scope.artifact = Digest32::of_bytes(&bytes);
    (bytes, scope)
}

#[test]
fn compact_field_preserves_nodal_bits_and_constant_complement() {
    let w = [
        1.0,
        f64::from_bits(1),
        0.25,
        -0.5,
        0.75,
        -0.0,
        0.5,
        0.0,
        0.0,
    ];
    for (index, center) in CENTERS.into_iter().enumerate() {
        assert_eq!(compact_drive(&w, center).to_bits(), w[index + 1].to_bits());
    }
    for point in [
        [0.25, 0.0],
        [0.25, 0.25],
        [1.25, 0.0],
        [2.0, 1.0],
        [0.0, 2.0],
        [1.0, 2.0],
        [2.0, 2.0],
        [3.0, 0.0],
        [3.0, 1.0],
        [f64::MAX, -f64::MAX],
    ] {
        assert_eq!(compact_drive(&w, point).to_bits(), w[0].to_bits());
    }
    let mut w = w;
    w[0] = -0.0;
    assert_eq!(
        compact_drive(&w, [3.0, 1.0]).to_bits(),
        (-0.0_f64).to_bits()
    );
    w[0] = 1.0;
    // Half radius: phi=(3/4)^3; (1-phi)*1 + phi*(1/4) = 175/256.
    assert_eq!(compact_drive(&w, [1.125, 0.0]), 175.0 / 256.0);
}

#[test]
fn compact_support_distinguishes_exact_dyadic_disk_edges() {
    let almost_one = f64::from_bits(1.0_f64.to_bits() - 1);
    let two_pow_minus_26 = f64::from_bits(0x3e50_0000_0000_0000);
    let just_below = f64::from_bits(two_pow_minus_26.to_bits() - 1);
    // (1-2^-53)^2 + (2^-26)^2 = 1+2^-106, strictly outside.
    assert!(!inside_unit_disk(almost_one, two_pow_minus_26));
    assert!(inside_unit_disk(almost_one, just_below));
    assert!(inside_unit_disk(almost_one, f64::from_bits(1)));
    assert!(inside_unit_disk(/*u*/ 0.5, /*v*/ 0.5));
    let below_sqrt_half = f64::from_bits(0x3fe6_a09e_667f_3bcc);
    let above_sqrt_half = f64::from_bits(0x3fe6_a09e_667f_3bcd);
    assert!(inside_unit_disk(below_sqrt_half, below_sqrt_half));
    assert!(!inside_unit_disk(above_sqrt_half, above_sqrt_half));
}

#[test]
fn compact_loading_and_drive_failures_preserve_attempt_counts() -> Result<(), Box<dyn StdError>> {
    let (bytes, scope) = fixture([0.5; 9]);
    let mut changed = bytes.clone();
    changed[175] ^= 1;
    assert!(matches!(
        HcsnNative24CompactV1::load(&changed, scope),
        Err(HcsnNative24CyclicErrorV1::Identity)
    ));
    assert!(matches!(
        HcsnNative24CompactV1::load(&bytes[..239], scope),
        Err(HcsnNative24CyclicErrorV1::ModelSize)
    ));
    let mut stale = scope;
    stale.construction_result = Digest32::of_bytes(b"wrong-result");
    assert!(matches!(
        HcsnNative24CompactV1::load(&bytes, stale),
        Err(HcsnNative24CyclicErrorV1::Identity)
    ));
    for (value, expected) in [
        (f64::NAN, HcsnNative24CyclicErrorV1::NonFinite),
        (3.5, HcsnNative24CyclicErrorV1::ParameterRange),
    ] {
        let mut weights = [0.5; 9];
        weights[2] = value;
        let (invalid, pin) = fixture(weights);
        assert!(
            matches!(HcsnNative24CompactV1::load(&invalid, pin), Err(cause) if cause == expected)
        );
    }
    let model = HcsnNative24CompactV1::load(&bytes, scope)?;
    assert_eq!(
        model.predict_contexts([[f64::INFINITY, 0.0]]).err(),
        Some(HcsnNative24CompactPredictionErrorV1 {
            cause: HcsnNative24CyclicErrorV1::NonFinite,
            native_upper_attempts: 0,
            completed_outputs: 0
        })
    );
    let (large, pin) = fixture([3.0; 9]);
    let large = HcsnNative24CompactV1::load(&large, pin)?;
    assert_eq!(
        large.predict_contexts([[f64::MAX, 0.0]]).err(),
        Some(HcsnNative24CompactPredictionErrorV1 {
            cause: HcsnNative24CyclicErrorV1::NonFinite,
            native_upper_attempts: 0,
            completed_outputs: 0
        })
    );
    // Exactly two real resolvents complete before the second input is rejected.
    assert_eq!(
        model.predict_contexts([[0.0, 0.0], [0.0, f64::NAN]]).err(),
        Some(HcsnNative24CompactPredictionErrorV1 {
            cause: HcsnNative24CyclicErrorV1::NonFinite,
            native_upper_attempts: 2,
            completed_outputs: 1
        })
    );
    Ok(())
}
