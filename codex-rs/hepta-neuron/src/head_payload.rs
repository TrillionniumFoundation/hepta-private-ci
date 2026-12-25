//! Exact bytes already hashed by the stable numerical Cell-head V1 identity.
//! A bounded decoder checks the independently retained digest before parsing.
//! These bytes grant no source permission, efficacy or current use authority.

use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::CellHeadError;
use crate::CellHeadV1;
use crate::MAX_CELL_HEAD_ACTION_WIDTH_V1;
use crate::MAX_CELL_HEAD_INPUT_WIDTH_V1;
use crate::cell_head::canonical_cell_head_bytes_v1;

const PROFILE: &[u8] = b"hepta.neuron.cell-head.v1";
const MAX_BYTES: usize = 1 << 20;

#[derive(Debug, Clone, Eq, PartialEq)]
pub enum CellHeadPayloadErrorV1 {
    Size,
    Encoding,
    Binding,
    Head(CellHeadError),
}

impl fmt::Display for CellHeadPayloadErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for CellHeadPayloadErrorV1 {}

/// Preserve the existing hash ABI: the payload digest is the head digest.
pub fn encode_cell_head_payload_v1(head: &CellHeadV1) -> Vec<u8> {
    canonical_cell_head_bytes_v1(
        head.cell_id(),
        head.generation(),
        head.encoder_digest(),
        head.input_width(),
        head.action_width(),
        head.weights_q24(),
        head.bias_q24(),
        head.abstain_threshold_q24(),
    )
}

pub fn decode_cell_head_payload_v1(
    bytes: &[u8],
    expected_head_digest: Digest32,
) -> Result<CellHeadV1, CellHeadPayloadErrorV1> {
    if bytes.is_empty() || bytes.len() > MAX_BYTES {
        return Err(CellHeadPayloadErrorV1::Size);
    }
    if Digest32::of_bytes(bytes) != expected_head_digest {
        return Err(CellHeadPayloadErrorV1::Binding);
    }
    let mut reader = Reader(
        bytes
            .strip_prefix(PROFILE)
            .ok_or(CellHeadPayloadErrorV1::Encoding)?,
    );
    let id_length = reader.length()?;
    if id_length > 128 {
        return Err(CellHeadPayloadErrorV1::Encoding);
    }
    let cell_id = StableId::new(
        std::str::from_utf8(reader.take(id_length)?)
            .map_err(|_| CellHeadPayloadErrorV1::Encoding)?,
    )
    .map_err(|_| CellHeadPayloadErrorV1::Encoding)?;
    let generation = Generation::new(u64::from_be_bytes(reader.fixed()?))
        .map_err(|_| CellHeadPayloadErrorV1::Encoding)?;
    let encoder_digest = Digest32::from_array(reader.fixed()?);
    let input_width = reader.length()?;
    let action_width = reader.length()?;
    if !(1..=MAX_CELL_HEAD_INPUT_WIDTH_V1).contains(&input_width)
        || !(1..=MAX_CELL_HEAD_ACTION_WIDTH_V1).contains(&action_width)
    {
        return Err(CellHeadPayloadErrorV1::Encoding);
    }
    let threshold = i64::from_be_bytes(reader.fixed()?);
    let weights = reader.values((action_width + 2) * input_width)?;
    let bias = reader.values(action_width + 2)?;
    if !reader.0.is_empty() {
        return Err(CellHeadPayloadErrorV1::Encoding);
    }
    CellHeadV1::new(
        cell_id,
        generation,
        encoder_digest,
        expected_head_digest,
        input_width,
        action_width,
        weights,
        bias,
        threshold,
    )
    .map_err(CellHeadPayloadErrorV1::Head)
}

struct Reader<'a>(&'a [u8]);
impl<'a> Reader<'a> {
    fn take(&mut self, length: usize) -> Result<&'a [u8], CellHeadPayloadErrorV1> {
        let (value, rest) = self
            .0
            .split_at_checked(length)
            .ok_or(CellHeadPayloadErrorV1::Encoding)?;
        self.0 = rest;
        Ok(value)
    }
    fn fixed<const N: usize>(&mut self) -> Result<[u8; N], CellHeadPayloadErrorV1> {
        self.take(N)?
            .try_into()
            .map_err(|_| CellHeadPayloadErrorV1::Encoding)
    }
    fn length(&mut self) -> Result<usize, CellHeadPayloadErrorV1> {
        usize::try_from(u64::from_be_bytes(self.fixed()?))
            .map_err(|_| CellHeadPayloadErrorV1::Encoding)
    }
    fn values(&mut self, expected: usize) -> Result<Vec<i64>, CellHeadPayloadErrorV1> {
        if self.length()? != expected || self.0.len() < expected * 8 {
            return Err(CellHeadPayloadErrorV1::Encoding);
        }
        (0..expected)
            .map(|_| self.fixed().map(i64::from_be_bytes))
            .collect()
    }
}

#[cfg(test)]
#[path = "head_payload_tests.rs"]
mod tests;
