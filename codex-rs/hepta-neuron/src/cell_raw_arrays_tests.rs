use super::*;
use pretty_assertions::assert_eq;
use serde_json::json;

fn parts(raw: Vec<u8>, dtype: &str) -> (serde_json::Value, Vec<u8>) {
    let index = json!({
        "schema": "hepta.raw-array-bundle.v1",
        "source_sha256": Digest32::of_bytes(b"retained-npz").to_string(),
        "entries": [{"name": "context__fast.real", "dtype": dtype, "shape": [],
            "offset": 0, "bytes": raw.len(), "sha256": Digest32::of_bytes(&raw).to_string()}]
    });
    (index, raw)
}

#[test]
fn preserves_full_float_bits_and_returns_consumable_typed_bytes() -> Result<(), Box<dyn Error>> {
    let value = 0.123456789012345_f64;
    let (index, raw) = parts(value.to_le_bytes().to_vec(), "<f8");
    let encoded = serde_json::to_vec(&index)?;
    let bundle = CellRawArrayBundleV1::from_parts(encoded.clone(), raw.clone())?;
    let views: Vec<_> = bundle.arrays().collect();
    assert_eq!(
        views,
        vec![CellRawArrayViewV1 {
            name: "context__fast.real",
            dtype: CellRawArrayDTypeV1::Float64Le,
            shape: &[],
            bytes: &raw,
        }]
    );
    assert_eq!(bundle.encoded_parts(), (encoded.as_slice(), raw.as_slice()));
    assert_eq!(bundle, CellRawArrayBundleV1::from_parts(encoded, raw)?);
    Ok(())
}

#[test]
fn rehashed_shape_overflow_offsets_and_duplicate_names_fail() -> Result<(), Box<dyn Error>> {
    let (index, raw) = parts(1.0_f64.to_le_bytes().to_vec(), "<f8");
    for (field, value, error) in [
        ("shape", json!([u64::MAX, 2]), CellRawArrayErrorV1::Geometry),
        ("offset", json!(1), CellRawArrayErrorV1::Geometry),
        ("bytes", json!(7), CellRawArrayErrorV1::Geometry),
        ("name", json!("../state"), CellRawArrayErrorV1::Index),
    ] {
        let mut changed = index.clone();
        changed["entries"][0][field] = value;
        assert_eq!(
            CellRawArrayBundleV1::from_parts(serde_json::to_vec(&changed)?, raw.clone()),
            Err(error)
        );
    }
    let mut duplicated = index.clone();
    duplicated["entries"] = json!([index["entries"][0], index["entries"][0]]);
    assert_eq!(
        CellRawArrayBundleV1::from_parts(serde_json::to_vec(&duplicated)?, raw),
        Err(CellRawArrayErrorV1::Index)
    );
    Ok(())
}

#[test]
fn altered_payload_and_self_consistent_nonfinite_or_boolean_fail() -> Result<(), Box<dyn Error>> {
    let (index, mut raw) = parts(1.0_f64.to_le_bytes().to_vec(), "<f8");
    raw[0] ^= 1;
    assert_eq!(
        CellRawArrayBundleV1::from_parts(serde_json::to_vec(&index)?, raw),
        Err(CellRawArrayErrorV1::Identity)
    );
    for value in [f64::INFINITY, f64::NAN] {
        let (index, raw) = parts(value.to_le_bytes().to_vec(), "<f8");
        assert_eq!(
            CellRawArrayBundleV1::from_parts(serde_json::to_vec(&index)?, raw),
            Err(CellRawArrayErrorV1::NonFinite)
        );
    }
    let (index, raw) = parts(vec![2], "|b1");
    assert_eq!(
        CellRawArrayBundleV1::from_parts(serde_json::to_vec(&index)?, raw),
        Err(CellRawArrayErrorV1::Boolean)
    );
    Ok(())
}
