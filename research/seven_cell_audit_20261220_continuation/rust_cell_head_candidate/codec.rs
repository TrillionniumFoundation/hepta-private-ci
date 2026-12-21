use codex_hepta_neuron::CellHeadError;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

const MAGIC: &[u8; 8] = b"HEPTACH1";
const MAX_PAYLOAD: usize = 16_384;
pub(crate) const MAX_INPUT: usize = 64;
pub(crate) const MAX_ACTION: usize = 16;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum HeadAdapterError {
    PayloadLimit,
    PayloadPin,
    PayloadVersion,
    Truncated,
    TrailingBytes,
    Identity,
    Profile,
    Mask,
    ParameterRange,
    GenerationOverflow,
    Head(CellHeadError),
}

impl std::fmt::Display for HeadAdapterError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for HeadAdapterError {}

pub(crate) fn check_profile(input: usize, action: usize) -> Result<(), HeadAdapterError> {
    if !(1..=MAX_INPUT).contains(&input) || !(1..=MAX_ACTION).contains(&action) {
        return Err(HeadAdapterError::Profile);
    }
    Ok(())
}

/// Canonical version-1 payload. Its digest is distinct from head.head_digest().
pub fn encode_head_v1(head: &CellHeadV1) -> Result<Vec<u8>, HeadAdapterError> {
    check_profile(head.input_width(), head.action_width())?;
    let mut bytes = MAGIC.to_vec();
    bytes.extend_from_slice(&1_u16.to_be_bytes());
    let id = head.cell_id().as_str().as_bytes();
    bytes.extend_from_slice(&(id.len() as u16).to_be_bytes());
    bytes.extend_from_slice(id);
    bytes.extend_from_slice(&head.generation().get().to_be_bytes());
    bytes.extend_from_slice(head.encoder_digest().as_array());
    bytes.extend_from_slice(head.head_digest().as_array());
    bytes.extend_from_slice(&(head.input_width() as u16).to_be_bytes());
    bytes.extend_from_slice(&(head.action_width() as u16).to_be_bytes());
    bytes.extend_from_slice(&(head.weights_q24().len() as u32).to_be_bytes());
    for value in head.weights_q24() {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    bytes.extend_from_slice(&(head.bias_q24().len() as u16).to_be_bytes());
    for value in head.bias_q24() {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    bytes.extend_from_slice(&head.abstain_threshold_q24().to_be_bytes());
    Ok(bytes)
}

/// Verify external bytes before parsing; reconstruct through the real constructor.
pub fn decode_head_v1(
    payload: &[u8],
    expected_payload_pin: Digest32,
) -> Result<CellHeadV1, HeadAdapterError> {
    if payload.len() > MAX_PAYLOAD {
        return Err(HeadAdapterError::PayloadLimit);
    }
    if expected_payload_pin.is_zero() || Digest32::of_bytes(payload) != expected_payload_pin {
        return Err(HeadAdapterError::PayloadPin);
    }
    let mut r = Reader(payload);
    if r.take(8)? != MAGIC || u16::from_be_bytes(r.array()?) != 1 {
        return Err(HeadAdapterError::PayloadVersion);
    }
    let id_len = u16::from_be_bytes(r.array()?) as usize;
    if !(1..=128).contains(&id_len) {
        return Err(HeadAdapterError::Identity);
    }
    let raw_id = std::str::from_utf8(r.take(id_len)?).map_err(|_| HeadAdapterError::Identity)?;
    let id = StableId::new(raw_id).map_err(|_| HeadAdapterError::Identity)?;
    let generation =
        Generation::new(u64::from_be_bytes(r.array()?)).map_err(|_| HeadAdapterError::Identity)?;
    let encoder = Digest32::from_array(r.array()?);
    let head_digest = Digest32::from_array(r.array()?);
    let input = u16::from_be_bytes(r.array()?) as usize;
    let action = u16::from_be_bytes(r.array()?) as usize;
    check_profile(input, action)?;
    let weights_count = u32::from_be_bytes(r.array()?) as usize;
    if weights_count != (action + 2) * input {
        return Err(HeadAdapterError::Profile);
    }
    let weights = (0..weights_count)
        .map(|_| r.array().map(i64::from_be_bytes))
        .collect::<Result<Vec<_>, _>>()?;
    let bias_count = u16::from_be_bytes(r.array()?) as usize;
    if bias_count != action + 2 {
        return Err(HeadAdapterError::Profile);
    }
    let bias = (0..bias_count)
        .map(|_| r.array().map(i64::from_be_bytes))
        .collect::<Result<Vec<_>, _>>()?;
    let threshold = i64::from_be_bytes(r.array()?);
    if !r.0.is_empty() {
        return Err(HeadAdapterError::TrailingBytes);
    }
    CellHeadV1::new(
        id,
        generation,
        encoder,
        head_digest,
        input,
        action,
        weights,
        bias,
        threshold,
    )
    .map_err(HeadAdapterError::Head)
}

struct Reader<'a>(&'a [u8]);
impl<'a> Reader<'a> {
    fn take(&mut self, count: usize) -> Result<&'a [u8], HeadAdapterError> {
        if count > self.0.len() {
            return Err(HeadAdapterError::Truncated);
        }
        let (value, rest) = self.0.split_at(count);
        self.0 = rest;
        Ok(value)
    }
    fn array<const N: usize>(&mut self) -> Result<[u8; N], HeadAdapterError> {
        self.take(N)?
            .try_into()
            .map_err(|_| HeadAdapterError::Truncated)
    }
}
