// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! New fixed F32-only tensor admission; the old 1024-element API is unchanged.

use super::*;

pub(in crate::mcp) fn prepare(
    source_sha256: &str,
    tensor_name: &str,
    expected_shape: &[u64],
    edits: &[ExactElementEdit],
    report: &Value,
) -> Result<TensorPatch> {
    if !super::super::weight_config::valid_sha256(source_sha256)
        || tensor_name.is_empty() || tensor_name.len() > 256
        || !(1..=3072).contains(&edits.len())
        || expected_shape.is_empty() || expected_shape.len() > 8
    {
        bail!("cohort3072 requires a full source SHA, bounded name/shape and 1..=3072 edits");
    }
    let elements = expected_shape.iter().try_fold(1_u64, |n, size| {
        if *size == 0 { bail!("empty tensor shape is not admitted"); }
        n.checked_mul(*size).ok_or_else(|| anyhow!("tensor shape overflow"))
    })?;
    let declared_bytes = elements.checked_mul(4).ok_or_else(|| anyhow!("tensor byte length overflow"))?;
    if report["format"] != "safetensors" {
        bail!("cohort3072 requires a validated safetensors descriptor");
    }
    let tensor = &report["result"]["tensor"];
    // The admitted descriptor uses canonical decimal strings so dimensions
    // remain exact above JavaScript's integer range. Match that versioned
    // representation exactly; do not coerce numbers or parse loose strings.
    let descriptor_shape: Vec<String> = expected_shape.iter().map(u64::to_string).collect();
    if tensor["name"] != tensor_name || tensor["dtype"] != "F32"
        || tensor["shape"] != serde_json::to_value(descriptor_shape)?
        || tensor["storage_length_verified"] != true
    {
        bail!("cohort3072 tensor name, F32 dtype, exact shape or storage admission differs");
    }
    let file_offset = tensor["file_offset"].as_u64().ok_or_else(|| anyhow!("missing tensor offset"))?;
    let byte_length = tensor["byte_length"].as_u64().ok_or_else(|| anyhow!("missing tensor length"))?;
    let size = report["source"]["size_bytes"].as_u64().ok_or_else(|| anyhow!("missing source size"))?;
    let header_bytes = report["source"]["header_bytes"].as_u64().ok_or_else(|| anyhow!("missing header extent"))?;
    if byte_length != declared_bytes || file_offset < header_bytes || file_offset > size
        || byte_length > size - file_offset
    {
        bail!("cohort3072 exact shape and admitted tensor extent disagree");
    }
    let mut ordered = edits.to_vec();
    ordered.sort_by_key(|edit| edit.index);
    let mut changes = Vec::with_capacity(ordered.len());
    let mut previous = None;
    for edit in ordered {
        if edit.index >= elements || previous == Some(edit.index) {
            bail!("cohort3072 tensor index is out of range or repeated");
        }
        let expected = unhex(&edit.expected_hex)?;
        let replacement = unhex(&edit.replacement_hex)?;
        if expected.len() != 4 || replacement.len() != 4
            || !finite("F32", &expected)? || !finite("F32", &replacement)?
        {
            bail!("cohort3072 requires exactly four finite F32 bytes per before/after word");
        }
        let offset = edit.index.checked_mul(4).and_then(|n| file_offset.checked_add(n))
            .ok_or_else(|| anyhow!("tensor edit offset overflow"))?;
        changes.push(ByteChange { index: edit.index, file_offset: offset,
            expected_hex: edit.expected_hex, replacement_hex: edit.replacement_hex });
        previous = Some(edit.index);
    }
    Ok(TensorPatch { tensor_name: tensor_name.into(), dtype: "F32".into(),
        tensor_file_offset: file_offset, tensor_byte_length: byte_length,
        source_size_bytes: size, changes })
}
