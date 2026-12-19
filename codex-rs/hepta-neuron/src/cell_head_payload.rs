//! Canonical bytes for the existing immutable CellHead V1 affine parameters.
//!
//! The payload SHA-256 covers the entire versioned byte stream. It differs
//! from the existing semantic head digest, which `CellHeadV1::new` recomputes.
//! A host supplies independent expected identity and content pins after its
//! existing artifact-owner/pinned-load checks. This decoder does not publish,
//! select, authenticate a registry, or grant permission to use an artifact.

use std::fmt;
use std::mem::size_of;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::CellHeadError;
use crate::CellHeadV1;
use crate::MAX_CELL_HEAD_ACTION_WIDTH_V1;
use crate::MAX_CELL_HEAD_INPUT_WIDTH_V1;
use crate::MAX_CELL_HEAD_PARAMS_V1;

const MAGIC: &[u8; 8] = b"HPTACHD\0";
const VERSION: u16 = 1;
// The StableId V1 bound in hepta-types/identity.rs is 128 bytes. This wire
// profile preserves that bound; identity bytes must equal the typed host pin.
const MAX_ID_BYTES: usize = 128;
const FIXED_HEADER_BYTES: usize = MAGIC.len()
    + 2 * size_of::<u16>() // version and identifier length
    + size_of::<u64>() // generation
    + 2 * size_of::<[u8; 32]>() // encoder and semantic head digests
    + 2 * size_of::<u32>() // input and action widths
    + size_of::<i64>(); // abstain threshold
const MAX_ROWS: usize = MAX_CELL_HEAD_ACTION_WIDTH_V1 + 2;
const SHAPE_WEIGHT_LIMIT: usize = MAX_ROWS * MAX_CELL_HEAD_INPUT_WIDTH_V1;
const MAX_WEIGHTS: usize = if SHAPE_WEIGHT_LIMIT < MAX_CELL_HEAD_PARAMS_V1 {
    SHAPE_WEIGHT_LIMIT
} else {
    MAX_CELL_HEAD_PARAMS_V1
};

/// A compile-time overflow-checked bound from the original head/StableId caps:
/// fixed header + identifier + 8 * (row-major weights + biases). It is 590196
/// bytes for the current V1 limits. Runtime lengths also use checked arithmetic.
pub const MAX_CELL_HEAD_PAYLOAD_BYTES_V1: usize =
    FIXED_HEADER_BYTES + MAX_ID_BYTES + size_of::<i64>() * (MAX_WEIGHTS + MAX_ROWS);

/// Expected values supplied independently of the bytes being decoded.
/// `payload_digest` names exact stored bytes; `head_digest` is the existing
/// semantic parameter digest. The widths pin the corresponding CellHead fields.
/// A caller-created value is not itself a verified registry or current-use grant.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadPayloadPinV1 {
    pub payload_digest: Digest32,
    pub cell_id: StableId,
    pub generation: Generation,
    pub encoder_digest: Digest32,
    pub head_digest: Digest32,
    pub input_width: usize,
    pub action_width: usize,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellHeadPayloadErrorV1 {
    InvalidPin,
    CapacityExceeded,
    PayloadDigestMismatch,
    InvalidHeader,
    UnsupportedVersion(u16),
    Truncated,
    TrailingBytes,
    IdentityMismatch,
    ShapeMismatch,
    InvalidShape,
    Arithmetic,
    Head(CellHeadError),
}

impl fmt::Display for CellHeadPayloadErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for CellHeadPayloadErrorV1 {}

/// Encode one validated head without changing its semantic digest or ABI.
///
/// Wire order: magic[8], version:u16, cell-id byte length:u16, cell-id bytes,
/// generation:u64, encoder[32], head[32], input-width:u32, action-width:u32,
/// threshold:i64, then (A+2)*D weights and A+2 biases. All integers are big
/// endian; signed parameters retain their exact two's-complement Q24 words.
/// Shape determines both vector lengths, and the format has no optional suffix.
pub fn encode_cell_head_payload_v1(
    head: &CellHeadV1,
) -> Result<Vec<u8>, CellHeadPayloadErrorV1> {
    let layout = layout(head.input_width(), head.action_width())?;
    let id = head.cell_id().as_str().as_bytes();
    if !(1..=MAX_ID_BYTES).contains(&id.len()) {
        return Err(CellHeadPayloadErrorV1::InvalidHeader);
    }
    let length = FIXED_HEADER_BYTES.checked_add(id.len())
        .and_then(|length| length.checked_add(layout.parameter_bytes))
        .filter(|length| *length <= MAX_CELL_HEAD_PAYLOAD_BYTES_V1)
        .ok_or(CellHeadPayloadErrorV1::CapacityExceeded)?;
    let mut bytes = Vec::with_capacity(length);
    bytes.extend_from_slice(MAGIC);
    bytes.extend_from_slice(&VERSION.to_be_bytes());
    bytes.extend_from_slice(
        &u16::try_from(id.len())
            .map_err(|_| CellHeadPayloadErrorV1::Arithmetic)?
            .to_be_bytes(),
    );
    bytes.extend_from_slice(id);
    bytes.extend_from_slice(&head.generation().get().to_be_bytes());
    bytes.extend_from_slice(head.encoder_digest().as_array());
    bytes.extend_from_slice(head.head_digest().as_array());
    for width in [head.input_width(), head.action_width()] {
        bytes.extend_from_slice(
            &u32::try_from(width)
                .map_err(|_| CellHeadPayloadErrorV1::Arithmetic)?
                .to_be_bytes(),
        );
    }
    bytes.extend_from_slice(&head.abstain_threshold_q24().to_be_bytes());
    for parameter in head.weights_q24().iter().chain(head.bias_q24()) {
        bytes.extend_from_slice(&parameter.to_be_bytes());
    }
    Ok(bytes)
}

/// Load the exact externally pinned payload into the existing immutable head.
///
/// Size and full-byte hash checks precede parsing. The complete header must
/// match the independent pin, and bounded shape plus exact remaining length
/// are checked before either parameter vector is allocated. The original head
/// constructor then checks every parameter, threshold and semantic digest.
/// Existing `CellHeadV1::evaluate` retains its feature and output-domain checks.
pub fn load_pinned_cell_head_payload_v1(
    bytes: &[u8],
    expected: &CellHeadPayloadPinV1,
) -> Result<CellHeadV1, CellHeadPayloadErrorV1> {
    if bytes.len() > MAX_CELL_HEAD_PAYLOAD_BYTES_V1 {
        return Err(CellHeadPayloadErrorV1::CapacityExceeded);
    }
    if expected.payload_digest.is_zero()
        || expected.encoder_digest.is_zero()
        || expected.head_digest.is_zero()
        || layout(expected.input_width, expected.action_width).is_err()
    {
        return Err(CellHeadPayloadErrorV1::InvalidPin);
    }
    if Digest32::of_bytes(bytes) != expected.payload_digest {
        return Err(CellHeadPayloadErrorV1::PayloadDigestMismatch);
    }
    let mut cursor = Cursor { bytes, offset: 0 };
    if cursor.array::<8>()? != *MAGIC {
        return Err(CellHeadPayloadErrorV1::InvalidHeader);
    }
    let version = u16::from_be_bytes(cursor.array()?);
    if version != VERSION {
        return Err(CellHeadPayloadErrorV1::UnsupportedVersion(version));
    }
    let id_length = usize::from(u16::from_be_bytes(cursor.array()?));
    if !(1..=MAX_ID_BYTES).contains(&id_length) {
        return Err(CellHeadPayloadErrorV1::InvalidHeader);
    }
    let cell_id = cursor.take(id_length)?;
    let generation = u64::from_be_bytes(cursor.array()?);
    let encoder = cursor.array::<32>()?;
    let head = cursor.array::<32>()?;
    let input_width = usize::try_from(u32::from_be_bytes(cursor.array()?))
        .map_err(|_| CellHeadPayloadErrorV1::Arithmetic)?;
    let action_width = usize::try_from(u32::from_be_bytes(cursor.array()?))
        .map_err(|_| CellHeadPayloadErrorV1::Arithmetic)?;
    let threshold = i64::from_be_bytes(cursor.array()?);
    let layout = layout(input_width, action_width)?;
    if cell_id != expected.cell_id.as_str().as_bytes()
        || generation != expected.generation.get()
        || encoder != expected.encoder_digest.into_array()
        || head != expected.head_digest.into_array()
    {
        return Err(CellHeadPayloadErrorV1::IdentityMismatch);
    }
    if input_width != expected.input_width || action_width != expected.action_width {
        return Err(CellHeadPayloadErrorV1::ShapeMismatch);
    }
    let remaining = bytes.len().checked_sub(cursor.offset)
        .ok_or(CellHeadPayloadErrorV1::Arithmetic)?;
    if remaining < layout.parameter_bytes {
        return Err(CellHeadPayloadErrorV1::Truncated);
    }
    if remaining > layout.parameter_bytes {
        return Err(CellHeadPayloadErrorV1::TrailingBytes);
    }
    let mut weights = Vec::with_capacity(layout.weights);
    for _ in 0..layout.weights {
        weights.push(i64::from_be_bytes(cursor.array()?));
    }
    let mut bias = Vec::with_capacity(layout.rows);
    for _ in 0..layout.rows {
        bias.push(i64::from_be_bytes(cursor.array()?));
    }
    CellHeadV1::new(
        expected.cell_id.clone(),
        expected.generation,
        expected.encoder_digest,
        expected.head_digest,
        input_width,
        action_width,
        weights,
        bias,
        threshold,
    )
    .map_err(CellHeadPayloadErrorV1::Head)
}

struct Layout {
    rows: usize,
    weights: usize,
    parameter_bytes: usize,
}

fn layout(input: usize, actions: usize) -> Result<Layout, CellHeadPayloadErrorV1> {
    if !(1..=MAX_CELL_HEAD_INPUT_WIDTH_V1).contains(&input)
        || !(1..=MAX_CELL_HEAD_ACTION_WIDTH_V1).contains(&actions)
    {
        return Err(CellHeadPayloadErrorV1::InvalidShape);
    }
    let rows = actions.checked_add(2).ok_or(CellHeadPayloadErrorV1::Arithmetic)?;
    let weights = rows.checked_mul(input).ok_or(CellHeadPayloadErrorV1::Arithmetic)?;
    if weights > MAX_CELL_HEAD_PARAMS_V1 {
        return Err(CellHeadPayloadErrorV1::InvalidShape);
    }
    let parameter_bytes = weights.checked_add(rows)
        .and_then(|count| count.checked_mul(size_of::<i64>()))
        .ok_or(CellHeadPayloadErrorV1::Arithmetic)?;
    Ok(Layout { rows, weights, parameter_bytes })
}

struct Cursor<'a> {
    bytes: &'a [u8],
    offset: usize,
}

impl<'a> Cursor<'a> {
    fn take(&mut self, length: usize) -> Result<&'a [u8], CellHeadPayloadErrorV1> {
        let end = self.offset.checked_add(length).ok_or(CellHeadPayloadErrorV1::Arithmetic)?;
        let value = self.bytes.get(self.offset..end).ok_or(CellHeadPayloadErrorV1::Truncated)?;
        self.offset = end;
        Ok(value)
    }

    fn array<const N: usize>(&mut self) -> Result<[u8; N], CellHeadPayloadErrorV1> {
        self.take(N)?.try_into().map_err(|_| CellHeadPayloadErrorV1::Truncated)
    }
}

#[cfg(test)]
#[path = "cell_head_payload_tests.rs"]
mod tests;
