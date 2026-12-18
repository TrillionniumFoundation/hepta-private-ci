use pretty_assertions::assert_eq;

use super::*;

fn artifact(weights: [[u64; 3]; 2]) -> (Vec<u8>, HcsnNative24CyclicScopeV1) {
    let mut scope = HcsnNative24CyclicScopeV1 {
        artifact: Digest32::ZERO,
        profile: HcsnNative24CyclicProfileV1::FixedUpwindHostF64,
        session: Digest32::of_bytes(b"independently retained session"),
        physical_source: Digest32::of_bytes(b"independently retained source"),
        owner_results: [
            Digest32::of_bytes(b"owner 0"),
            Digest32::of_bytes(b"owner 1"),
        ],
        boundary: Digest32::of_bytes(b"independently retained boundary"),
    };
    let mut bytes = MAGIC.to_vec();
    for pin in [
        scope.profile.digest(),
        scope.session,
        scope.physical_source,
        scope.owner_results[0],
        scope.owner_results[1],
        scope.boundary,
    ] {
        bytes.extend_from_slice(pin.as_array());
    }
    for value in weights.into_iter().flatten() {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    scope.artifact = Digest32::of_bytes(&bytes);
    (bytes, scope)
}

#[test]
fn half_cell_boundaries_match_zero_drift_harmonic_solution() -> Result<(), HcsnNative24CyclicErrorV1>
{
    // An unbiased first exit at the center of bin 11 has coordinate 23/48.
    // This catches missing/doubled half-cell boundary terms independently of
    // the copied tridiagonal implementation and its qualification fixtures.
    let center = native_upper(/*mu*/ 0.0)?;
    assert!((center - 23.0 / 48.0).abs() < 1e-14);
    assert!(native_upper(/*mu*/ -0.2)? < center && center < native_upper(/*mu*/ 0.2)?);
    Ok(())
}

#[test]
fn physical_final_parameters_preserve_all_three_fixed_boundary_targets()
-> Result<(), HcsnNative24CyclicErrorV1> {
    // Actual final F64 values and target bits from the fixed two-host session
    // 69a19c7a3f2887913fae4dc855019e247b42d3130b3007019ad9572cb4fe55cd.
    let cases: [([[u64; 3]; 2], [u64; 5]); 3] = [
        (
            [
                [0x3fe62e42eaa11b24, 0x3e5198b35728a82f, 0x3e53c94d15a7a443],
                [0x3fe62e4776435122, 0x3fd9f322d2592a9b, 0x3fcc8fecdda5ddb3],
            ],
            [
                0x3fedc1496e101a35,
                0x3fedd8fc25868353,
                0x3fedd31b3dc289d3,
                0x3feddc6d81dc08eb,
                0x3feddde4d18a5006,
            ],
        ),
        (
            [
                [0x3fe62e42bd8858ea, 0x3e77e7068256fab7, 0xbe64ef2912aabd9b],
                [0x3fe62e482eaae216, 0x3fd9f31606502fa2, 0x3fcc902b7e48df24],
            ],
            [
                0x3fedc149660284a0,
                0x3fedd8fc20281f9b,
                0x3fedd31b4320ed8b,
                0x3feddc6d7c7da533,
                0x3feddde4d6e8b3be,
            ],
        ),
        (
            [
                [0x3fe62e42be3050aa, 0x3e7ea92cc07c0926, 0xbe7b0b66ad0148cb],
                [0x3fe62e475c7c32b7, 0x3fd9f311282a4d5c, 0x3fcc904763ad9ecb],
            ],
            [
                0x3fedc14962c9e264,
                0x3fedd8fc213b0059,
                0x3fedd31b4433ce4a,
                0x3feddc6d794502f7,
                0x3feddde4dc471777,
            ],
        ),
    ];
    for (weights, targets) in cases {
        let (bytes, scope) = artifact(weights);
        let model = HcsnNative24CyclicV1::load(&bytes, scope)?;
        let outputs = model.predict_fixed_contexts()?;
        let squared: f64 = outputs
            .iter()
            .zip(targets)
            .map(|(row, target)| {
                (row.terminal - f64::from_bits(target)).powi(/*n*/ 2)
            })
            .sum();
        assert!(squared <= 1e-26);
        assert_eq!((model.scope(), model.parameter_bits()), (scope, weights));
    }
    Ok(())
}

#[test]
fn rejects_stale_hash_profile_provenance_and_invalid_scalar_domain() {
    let (bytes, scope) = artifact([[0; 3]; 2]);
    assert_eq!(
        HcsnNative24CyclicV1::load(&bytes[..247], scope).err(),
        Some(HcsnNative24CyclicErrorV1::ModelSize)
    );
    let mut changed = bytes.clone();
    changed[207] ^= 1;
    assert_eq!(
        HcsnNative24CyclicV1::load(&changed, scope).err(),
        Some(HcsnNative24CyclicErrorV1::Identity)
    );
    let mut wrong_scope = scope;
    wrong_scope.owner_results.swap(/*a*/ 0, /*b*/ 1);
    assert_eq!(
        HcsnNative24CyclicV1::load(&bytes, wrong_scope).err(),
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
            HcsnNative24CyclicV1::load(&candidate, repinned).err(),
            Some(error)
        );
    }
    for (value, error) in [
        (f64::NAN, HcsnNative24CyclicErrorV1::NonFinite),
        (4.0, HcsnNative24CyclicErrorV1::ParameterRange),
    ] {
        let (candidate, pin) = artifact([[value.to_bits(); 3]; 2]);
        assert_eq!(
            HcsnNative24CyclicV1::load(&candidate, pin).err(),
            Some(error)
        );
    }
}
