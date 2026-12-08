//! Bounded, immutable typed raw arrays. No numerical quantization or authority.

use std::error::Error;
use std::fmt;
use std::sync::Arc;

use codex_hepta_types::Digest32;
use serde::Deserialize;

pub const MAX_CELL_RAW_ARRAY_BYTES_V1: usize = 64 * 1024 * 1024;
const MAX_INDEX_BYTES: usize = 512 * 1024;

#[derive(Clone, Copy, Debug, Eq, PartialEq, Deserialize)]
pub enum CellRawArrayDTypeV1 {
    #[serde(rename = "<f8")]
    Float64Le,
    #[serde(rename = "<i8")]
    Int64Le,
    #[serde(rename = "|b1")]
    Bool,
}

#[derive(Clone, Debug, Eq, PartialEq, Deserialize)]
#[serde(deny_unknown_fields)]
struct Entry {
    name: String,
    dtype: CellRawArrayDTypeV1,
    shape: Vec<u64>,
    offset: usize,
    bytes: usize,
    sha256: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Index {
    schema: String,
    source_sha256: String,
    entries: Vec<Entry>,
}

#[derive(Clone, Eq, PartialEq)]
pub struct CellRawArrayBundleV1 {
    index: Arc<[u8]>,
    payload: Arc<[u8]>,
    entries: Vec<Entry>,
    source: Digest32,
    digest: Digest32,
}

impl fmt::Debug for CellRawArrayBundleV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("CellRawArrayBundleV1")
            .field("digest", &self.digest)
            .field("arrays", &self.entries.len())
            .field("payload_bytes", &self.payload.len())
            .finish()
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellRawArrayViewV1<'a> {
    pub name: &'a str,
    pub dtype: CellRawArrayDTypeV1,
    pub shape: &'a [u64],
    pub bytes: &'a [u8],
}

impl CellRawArrayBundleV1 {
    /// Bind every supplied byte to a sorted, complete, nonoverlapping typed
    /// index. The source digest names the original NPZ; it is not a source grant.
    pub fn from_parts(index: Vec<u8>, payload: Vec<u8>) -> Result<Self, CellRawArrayErrorV1> {
        if index.len() > MAX_INDEX_BYTES || payload.len() > MAX_CELL_RAW_ARRAY_BYTES_V1 {
            return Err(CellRawArrayErrorV1::ByteLimit);
        }
        let parsed: Index =
            serde_json::from_slice(&index).map_err(|_| CellRawArrayErrorV1::Index)?;
        if parsed.schema != "hepta.raw-array-bundle.v1"
            || !(1..=512).contains(&parsed.entries.len())
        {
            return Err(CellRawArrayErrorV1::Index);
        }
        let source: Digest32 = parsed
            .source_sha256
            .parse()
            .map_err(|_| CellRawArrayErrorV1::Identity)?;
        if source.is_zero() {
            return Err(CellRawArrayErrorV1::Identity);
        }
        let mut cursor = 0_usize;
        let mut previous = "";
        for entry in &parsed.entries {
            if entry.name.is_empty()
                || entry.name.len() > 256
                || entry.name.as_str() <= previous
                || !entry
                    .name
                    .bytes()
                    .all(|c| c.is_ascii_alphanumeric() || b"_.:-".contains(&c))
                || entry.shape.len() > 8
            {
                return Err(CellRawArrayErrorV1::Index);
            }
            previous = &entry.name;
            let width = match entry.dtype {
                CellRawArrayDTypeV1::Float64Le | CellRawArrayDTypeV1::Int64Le => 8_usize,
                CellRawArrayDTypeV1::Bool => 1,
            };
            let bytes = entry.shape.iter().try_fold(width, |bytes, dimension| {
                usize::try_from(*dimension)
                    .ok()
                    .and_then(|dimension| bytes.checked_mul(dimension))
            });
            if bytes != Some(entry.bytes) || entry.offset != cursor {
                return Err(CellRawArrayErrorV1::Geometry);
            }
            let end = cursor
                .checked_add(entry.bytes)
                .filter(|end| *end <= payload.len())
                .ok_or(CellRawArrayErrorV1::Geometry)?;
            let raw = &payload[cursor..end];
            let expected: Digest32 = entry
                .sha256
                .parse()
                .map_err(|_| CellRawArrayErrorV1::Identity)?;
            if Digest32::of_bytes(raw) != expected {
                return Err(CellRawArrayErrorV1::Identity);
            }
            match entry.dtype {
                CellRawArrayDTypeV1::Float64Le => {
                    for chunk in raw.chunks_exact(8) {
                        let bits = chunk
                            .try_into()
                            .map_err(|_| CellRawArrayErrorV1::Geometry)?;
                        if !f64::from_le_bytes(bits).is_finite() {
                            return Err(CellRawArrayErrorV1::NonFinite);
                        }
                    }
                }
                CellRawArrayDTypeV1::Bool if raw.iter().any(|value| *value > 1) => {
                    return Err(CellRawArrayErrorV1::Boolean);
                }
                CellRawArrayDTypeV1::Int64Le | CellRawArrayDTypeV1::Bool => {}
            }
            cursor = end;
        }
        if cursor != payload.len() {
            return Err(CellRawArrayErrorV1::Geometry);
        }
        let mut identity = b"hepta.cell.raw-array-bundle.v1".to_vec();
        identity.extend_from_slice(Digest32::of_bytes(&index).as_array());
        identity.extend_from_slice(Digest32::of_bytes(&payload).as_array());
        Ok(Self {
            index: index.into(),
            payload: payload.into(),
            entries: parsed.entries,
            source,
            digest: Digest32::of_bytes(&identity),
        })
    }

    pub fn digest(&self) -> Digest32 {
        self.digest
    }

    pub fn source_digest(&self) -> Digest32 {
        self.source
    }

    pub fn encoded_parts(&self) -> (&[u8], &[u8]) {
        (&self.index, &self.payload)
    }

    pub fn arrays(&self) -> impl ExactSizeIterator<Item = CellRawArrayViewV1<'_>> {
        self.entries.iter().map(|entry| CellRawArrayViewV1 {
            name: &entry.name,
            dtype: entry.dtype,
            shape: &entry.shape,
            bytes: &self.payload[entry.offset..entry.offset + entry.bytes],
        })
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellRawArrayErrorV1 {
    ByteLimit,
    Index,
    Identity,
    Geometry,
    NonFinite,
    Boolean,
}

impl fmt::Display for CellRawArrayErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for CellRawArrayErrorV1 {}

#[cfg(test)]
#[path = "cell_raw_arrays_tests.rs"]
mod tests;
