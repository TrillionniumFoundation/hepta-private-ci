//! Strict decoding of the existing V1 head digest preimage, without adoption.

use std::error::Error;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::CellHeadError;
use crate::CellHeadV1;
use crate::MAX_CELL_HEAD_ACTION_WIDTH_V1;
use crate::MAX_CELL_HEAD_INPUT_WIDTH_V1;
use crate::MAX_CELL_HEAD_PARAMS_V1;

const DOMAIN: &[u8] = b"hepta.neuron.cell-head.v1";
const MAX_ID_BYTES: usize = 128; // StableId V1's byte bound.
const MAX_ROWS: usize = MAX_CELL_HEAD_ACTION_WIDTH_V1 + 2;
const MAX_BYTES: usize = DOMAIN.len()
    + 8
    + MAX_ID_BYTES
    + 8
    + 32
    + 16
    + 8
    + 16
    + 8 * MAX_ROWS * (MAX_CELL_HEAD_INPUT_WIDTH_V1 + 1);

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellHeadDecodeErrorV1 {
    SizeLimit,
    DigestMismatch,
    UnsupportedVersion,
    Truncated,
    InvalidIdentity,
    InvalidGeneration,
    InvalidShape,
    InvalidLength,
    NonCanonical,
    Head(CellHeadError),
}

impl fmt::Display for CellHeadDecodeErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for CellHeadDecodeErrorV1 {}

/// Decode a caller-pinned head, requiring exact V1 bytes and the existing bounds.
///
/// All declared lengths, shape products and the complete input extent are
/// checked before allocating an ID or parameter vector. The returned object
/// owns its values. The expected digest is a content pin supplied by the caller,
/// not evidence of publication, currentness, selection or adoption authority.
pub fn decode_cell_head_canonical_v1(
    bytes: &[u8],
    expected_head_digest: Digest32,
) -> Result<CellHeadV1, CellHeadDecodeErrorV1> {
    use CellHeadDecodeErrorV1 as E;
    if bytes.len() > MAX_BYTES {
        return Err(E::SizeLimit);
    }
    if expected_head_digest.is_zero() || Digest32::of_bytes(bytes) != expected_head_digest {
        return Err(E::DigestMismatch);
    }
    let mut read = Reader(bytes);
    if read.take(DOMAIN.len())? != DOMAIN {
        return Err(E::UnsupportedVersion);
    }
    let id_length = read.usize()?;
    if !(1..=MAX_ID_BYTES).contains(&id_length) {
        return Err(E::InvalidIdentity);
    }
    let id_bytes = read.take(id_length)?;
    let generation = Generation::new(read.u64()?).map_err(|_| E::InvalidGeneration)?;
    let encoder = Digest32::from_array(
        read.take(/*count*/ 32)?
            .try_into()
            .map_err(|_| E::Truncated)?,
    );
    let input_width = read.usize()?;
    let action_width = read.usize()?;
    let threshold = read.i64()?;
    if !(1..=MAX_CELL_HEAD_INPUT_WIDTH_V1).contains(&input_width)
        || !(1..=MAX_CELL_HEAD_ACTION_WIDTH_V1).contains(&action_width)
    {
        return Err(E::InvalidShape);
    }
    let rows = action_width.checked_add(2).ok_or(E::InvalidShape)?;
    let count = rows.checked_mul(input_width).ok_or(E::InvalidShape)?;
    if count > MAX_CELL_HEAD_PARAMS_V1 || read.usize()? != count {
        return Err(E::InvalidLength);
    }
    let weight_bytes = read.take(count.checked_mul(8).ok_or(E::InvalidLength)?)?;
    if read.usize()? != rows {
        return Err(E::InvalidLength);
    }
    let bias_bytes = read.take(rows.checked_mul(8).ok_or(E::InvalidLength)?)?;
    if !read.0.is_empty() {
        return Err(E::NonCanonical);
    }
    let cell_id = StableId::new(std::str::from_utf8(id_bytes).map_err(|_| E::InvalidIdentity)?)
        .map_err(|_| E::InvalidIdentity)?;
    let head = CellHeadV1::new(
        cell_id,
        generation,
        encoder,
        expected_head_digest,
        input_width,
        action_width,
        decode_values(weight_bytes)?,
        decode_values(bias_bytes)?,
        threshold,
    )
    .map_err(E::Head)?;
    if head.canonical_bytes() != bytes {
        return Err(E::NonCanonical);
    }
    Ok(head)
}

fn decode_values(bytes: &[u8]) -> Result<Vec<i64>, CellHeadDecodeErrorV1> {
    let mut read = Reader(bytes);
    (0..bytes.len() / 8).map(|_| read.i64()).collect()
}

// Same borrowed-slice approach as the Cell journal codec, with head-specific
// errors and a separate allocation-free structural preflight.
struct Reader<'a>(&'a [u8]);

impl<'a> Reader<'a> {
    fn take(&mut self, count: usize) -> Result<&'a [u8], CellHeadDecodeErrorV1> {
        if count > self.0.len() {
            return Err(CellHeadDecodeErrorV1::Truncated);
        }
        let (head, tail) = self.0.split_at(count);
        self.0 = tail;
        Ok(head)
    }

    fn word(&mut self) -> Result<[u8; 8], CellHeadDecodeErrorV1> {
        self.take(/*count*/ 8)?
            .try_into()
            .map_err(|_| CellHeadDecodeErrorV1::Truncated)
    }

    fn u64(&mut self) -> Result<u64, CellHeadDecodeErrorV1> {
        Ok(u64::from_be_bytes(self.word()?))
    }

    fn i64(&mut self) -> Result<i64, CellHeadDecodeErrorV1> {
        Ok(i64::from_be_bytes(self.word()?))
    }

    fn usize(&mut self) -> Result<usize, CellHeadDecodeErrorV1> {
        usize::try_from(self.u64()?).map_err(|_| CellHeadDecodeErrorV1::InvalidLength)
    }
}

#[cfg(test)]
#[path = "cell_head_codec_tests.rs"]
mod tests;
