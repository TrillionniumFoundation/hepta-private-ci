use super::descriptor;
use super::TailError;
use super::TailV1;
use super::DESCRIPTOR_LEN;
use super::MODEL_LEN;

const ID: [u8; 32] = [0x57; 32];

fn loaded() -> Result<TailV1, TailError> {
    TailV1::bind(&descriptor(ID), MODEL_LEN, ID)
}

#[test]
fn exact_bytes_and_roundtrip() -> Result<(), TailError> {
    let id = core::array::from_fn(|i| i as u8);
    let policy = descriptor(id);
    assert_eq!(&policy[..8], b"HTC1\x0a\x03\x01\x01");
    assert_eq!(&policy[8..], &id);
    assert_eq!(policy.len(), 40);
    let bound = TailV1::bind(&policy, MODEL_LEN, id)?;
    assert_eq!(bound.model_sha256(), id);
    assert_eq!(descriptor(bound.model_sha256()), policy);
    Ok(())
}

#[test]
fn size_identity_and_version_are_required() {
    let policy = descriptor(ID);
    for n in 0..DESCRIPTOR_LEN {
        assert_eq!(
            TailV1::bind(&policy[..n], MODEL_LEN, ID).err(),
            Some(TailError::DescriptorSize)
        );
    }
    let mut longer = policy.to_vec();
    longer.push(0);
    assert_eq!(
        TailV1::bind(&longer, MODEL_LEN, ID).err(),
        Some(TailError::DescriptorSize)
    );
    assert_eq!(
        TailV1::bind(&policy, MODEL_LEN + 1, ID).err(),
        Some(TailError::ModelSize)
    );
    for index in 0..policy.len() {
        let mut other = policy;
        other[index] ^= 1;
        let expected = if index < 8 {
            TailError::UnsupportedDescriptor
        } else {
            TailError::ModelIdentity
        };
        assert_eq!(TailV1::bind(&other, MODEL_LEN, ID).err(), Some(expected));
    }
}

#[test]
fn clips_only_below_third_and_keeps_order() -> Result<(), TailError> {
    let raw = [0.5, 4.0, 1.0, 0.0, 0.75, -2.0, 2.0, 0.25, 1.0, -0.25];
    let expected = [0.0, 4.0, 1.0, -1.0, 0.5, -3.0, 2.0, -0.5, 1.0, -1.25];
    assert_eq!(loaded()?.apply(raw)?, expected);
    assert_eq!(loaded()?.apply([11.0; 10])?, [11.0; 10]);
    Ok(())
}

#[test]
fn signed_zero_subnormals_and_extremes() -> Result<(), TailError> {
    let tiny = f32::from_bits(1);
    let inputs = [
        f32::MAX,
        -f32::MAX,
        -0.0,
        -tiny,
        0.0,
        -0.0,
        -0.0,
        0.0,
        -0.0,
        tiny,
    ];
    let out = loaded()?.apply(inputs)?;
    for (i, x) in inputs.iter().enumerate() {
        let expected = if i == 3 {
            -2.0 * f64::from(tiny)
        } else {
            f64::from(*x)
        };
        assert_eq!(out[i].to_bits(), expected.to_bits());
    }
    Ok(())
}

#[test]
fn output_needs_the_promised_precision() -> Result<(), TailError> {
    let mut raw = [1.0; 10];
    raw[0] = 1.0 / 67_108_864.0;
    let out = loaded()?.apply(raw)?;
    assert_eq!(out[0], -1.0 + 1.0 / 33_554_432.0);
    assert_ne!(out[0], f64::from(out[0] as f32));
    Ok(())
}

#[test]
fn non_finite_is_declined() -> Result<(), TailError> {
    for bad in [f32::NAN, f32::INFINITY, f32::NEG_INFINITY] {
        for idx in 0..10 {
            let mut raw = [0.0; 10];
            raw[idx] = bad;
            assert_eq!(loaded()?.apply(raw), Err(TailError::NonFiniteScore));
        }
    }
    Ok(())
}

#[test]
fn exhaustive_three_level_rows_use_rank_with_multiplicity() -> Result<(), TailError> {
    let bound = loaded()?;
    for mut code in 0..3_u32.pow(10) {
        let row: [f32; 10] = core::array::from_fn(|_| {
            let value = [0.0, 0.5, 2.0][(code % 3) as usize];
            code /= 3;
            value
        });
        let high = row.iter().filter(|&&v| v == 2.0).count();
        let above_zero = row.iter().filter(|&&v| v > 0.0).count();
        let expected = row.map(|v| {
            if high >= 3 && v < 2.0 {
                f64::from(v) - 1.0
            } else if high < 3 && above_zero >= 3 && v == 0.0 {
                -0.5
            } else {
                f64::from(v)
            }
        });
        assert_eq!(bound.apply(row)?, expected);
    }
    Ok(())
}
