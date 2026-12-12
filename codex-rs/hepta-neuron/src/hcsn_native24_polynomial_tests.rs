use pretty_assertions::assert_eq;

use super::*;

fn artifact(weights: [u64; 9]) -> (Vec<u8>, HcsnNative24PolynomialScopeV1) {
    let mut scope = HcsnNative24PolynomialScopeV1 {
        artifact: Digest32::ZERO,
        profile: HcsnNative24PolynomialProfileV1::ExpandedBasisHostF64,
        construction_source: Digest32::of_bytes(b"retained central source freeze"),
        construction_result: Digest32::of_bytes(b"retained central result"),
        construction_protocol: Digest32::of_bytes(b"retained construction protocol"),
        boundary: Digest32::of_bytes(b"retained target and observation panel"),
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
    for value in weights {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    scope.artifact = Digest32::of_bytes(&bytes);
    (bytes, scope)
}

#[test]
fn polynomial_candidates_match_six_targets_and_five_heldout_predictions()
-> Result<(), Box<dyn std::error::Error>> {
    // Formal central RESULT SHA312c17282b68add3f87514c6775937187e267e05db4a126cd1f047e1d9482071.
    // Unit fixtures use F64 midpoint references only. Cold verification retains
    // exact rational targets and the true original protected-output interval.
    // Held-out references are candidate predictions, never invariance targets.
    let cases: [([u64; 9], [u64; 6], [u64; 5]); 3] = [
        (
            [
                0x3fe6501dd19e24f4,
                0xbf79641dfaf045ba,
                0xbf70ed6951f58212,
                0x3f79641dfaf043dd,
                0x3f60ed6951f58504,
                0xbf60ed6951f58357,
                0x3fe62e42fefa39ef,
                0x3fd9f323ecbf984c,
                0x3fcc8ff7c79a9a22,
            ],
            [
                0x3fedc97a878d99bc,
                0x3fedd8fc25868353,
                0x3fedd31b3dc289d3,
                0x3feddc6d81dc08eb,
                0x3feddde4d18a5006,
                0x3feddeeab6c69ee5,
            ],
            [
                0x3fedd1cd7d0d1b17,
                0x3fedde211d5e13b6,
                0x3feddf7f6032c0d6,
                0x3fede734bf8cfa36,
                0x3feddfca6df6edae,
            ],
        ),
        (
            [
                0x3fe6501dd19e24f4,
                0xbf9131b892fad213,
                0x3f2035f425c27cfc,
                0x3f5fad9d31676880,
                0x3f814c448a252e81,
                0xbf610d23a2951704,
                0x3fe62e42fefa39ef,
                0x3fd9f323ecbf984c,
                0x3fcc8ff7c79a9a22,
            ],
            [
                0x3fedc97a878d99bc,
                0x3fedd0cafe9d0a7e,
                0x3feddb4c64ac02a8,
                0x3fedd43c5af29016,
                0x3fede615f873c8db,
                0x3feddeeab6c69ee5,
            ],
            [
                0x3fede228f1692093,
                0x3fedd5e9e3fe64b6,
                0x3fedd72814ab81f4,
                0x3fee14477e1a74f0,
                0x3fedfece8bf55501,
            ],
        ),
        (
            [
                0x3fe634fac8b7a04e,
                0xbf7bcdb07de2828f,
                0x3f5c3c4aba7160ea,
                0xbf6f4a0041c418d2,
                0x3f7180514a168eea,
                0x3f39e4921f7d6ae0,
                0x3fe62e42fefa39ef,
                0x3fd9f323ecbf984c,
                0x3fcc8ff7c79a9a22,
            ],
            [
                0x3fedc2ecced2d2ab,
                0x3fedd5b549291fcb,
                0x3fedd805884e9f1f,
                0x3fedd5dfc92141db,
                0x3fede615f873c8db,
                0x3feddeeab6c69ee5,
            ],
            [
                0x3fede1f2594c9535,
                0x3fedd4480bbccb41,
                0x3fedd72814ab81f4,
                0x3fee01d985025ed0,
                0x3fedf74c91a3a494,
            ],
        ),
    ];
    for (weights, targets, heldout) in cases {
        let (bytes, scope) = artifact(weights);
        let model = HcsnNative24PolynomialV1::load(&bytes, scope)?;
        let outputs = model.predict_fixed_contexts()?;
        let squared: f64 = outputs[..6]
            .iter()
            .zip(targets)
            .map(|(row, target)| (row.terminal - f64::from_bits(target)).powi(/*n*/ 2))
            .sum();
        assert!(squared <= 1e-26);
        for (row, expected) in outputs[6..].iter().zip(heldout) {
            assert!((row.terminal - f64::from_bits(expected)).abs() <= 1e-13);
        }
        assert_eq!((model.scope(), model.parameter_bits()), (scope, weights));
    }
    Ok(())
}

#[test]
fn polynomial_loader_rejects_stale_identity_wrong_provenance_and_invalid_coefficients() {
    let (bytes, scope) = artifact([0; 9]);
    assert_eq!(
        HcsnNative24PolynomialV1::load(&bytes[..239], scope).err(),
        Some(HcsnNative24CyclicErrorV1::ModelSize)
    );
    let mut changed = bytes.clone();
    changed[175] ^= 1;
    assert_eq!(
        HcsnNative24PolynomialV1::load(&changed, scope).err(),
        Some(HcsnNative24CyclicErrorV1::Identity)
    );
    let mut wrong_scope = scope;
    wrong_scope.construction_result = Digest32::of_bytes(b"different central result");
    assert_eq!(
        HcsnNative24PolynomialV1::load(&bytes, wrong_scope).err(),
        Some(HcsnNative24CyclicErrorV1::Identity)
    );
    for (offset, error) in [
        (0, HcsnNative24CyclicErrorV1::Format),
        (8, HcsnNative24CyclicErrorV1::Profile),
        (40, HcsnNative24CyclicErrorV1::Identity),
    ] {
        let mut candidate = bytes.clone();
        candidate[offset] ^= 1;
        let mut repinned = scope;
        repinned.artifact = Digest32::of_bytes(&candidate);
        assert_eq!(
            HcsnNative24PolynomialV1::load(&candidate, repinned).err(),
            Some(error)
        );
    }
    for (value, error) in [
        (f64::NAN, HcsnNative24CyclicErrorV1::NonFinite),
        (4.0, HcsnNative24CyclicErrorV1::ParameterRange),
    ] {
        let (candidate, pin) = artifact([value.to_bits(); 9]);
        assert_eq!(
            HcsnNative24PolynomialV1::load(&candidate, pin).err(),
            Some(error)
        );
    }
}
