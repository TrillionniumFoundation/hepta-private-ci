//! Exact bounded framing; never repairs a tail or drops an unrecognized frame.
use codex_hepta_types::Digest32;

use crate::original_inputs_codec;
use crate::original_result_types::ProductOriginalConsumptionV1;
use crate::original_result_types::ProductOriginalResultBindingV1;
use crate::original_result_types::ProductOriginalResultErrorV1 as Error;
use crate::original_result_types::profile_digest;

pub(crate) const HEADER: usize = 136;
pub(crate) const MAX_FILE_BYTES: usize = original_inputs_codec::MAX_INPUT_BYTES + 4096;
pub(crate) const CLAIM: u8 = 1;
pub(crate) const RESULT: u8 = 2;

#[derive(Default)]
pub(crate) struct StoredOriginal {
    pub claim: Option<ProductOriginalConsumptionV1>,
    pub claim_digest: Option<Digest32>,
    pub inputs: Option<Vec<u8>>,
    pub result_digest: Option<Digest32>,
}

pub(crate) fn header(binding: &ProductOriginalResultBindingV1) -> Vec<u8> {
    let mut bytes = b"HPORIG01".to_vec();
    for digest in [binding.namespace, binding.request, profile_digest()] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(Digest32::of_bytes(&bytes).as_array());
    bytes
}

pub(crate) fn claim_bytes(claim: ProductOriginalConsumptionV1) -> Result<Vec<u8>, Error> {
    if claim.sequence == 0
        || claim.issue_generation == 0
        || claim.record_digest.is_zero()
        || claim.use_digest.is_zero()
        || claim.issue_state_digest.is_zero()
    {
        return Err(Error::Corrupt);
    }
    let mut bytes = claim.sequence.to_be_bytes().to_vec();
    bytes.extend_from_slice(claim.record_digest.as_array());
    bytes.extend_from_slice(claim.use_digest.as_array());
    bytes.extend_from_slice(&claim.issue_generation.to_be_bytes());
    bytes.extend_from_slice(claim.issue_state_digest.as_array());
    Ok(bytes)
}

fn decode_claim(bytes: &[u8]) -> Result<ProductOriginalConsumptionV1, Error> {
    if bytes.len() != 112 {
        return Err(Error::Corrupt);
    }
    fn digest(bytes: &[u8]) -> Result<Digest32, Error> {
        Ok(Digest32::from_array(
            bytes.try_into().map_err(|_| Error::Corrupt)?,
        ))
    }
    let claim = ProductOriginalConsumptionV1 {
        sequence: u64::from_be_bytes(bytes[..8].try_into().map_err(|_| Error::Corrupt)?),
        record_digest: digest(&bytes[8..40])?,
        use_digest: digest(&bytes[40..72])?,
        issue_generation: u64::from_be_bytes(bytes[72..80].try_into().map_err(|_| Error::Corrupt)?),
        issue_state_digest: digest(&bytes[80..112])?,
    };
    claim_bytes(claim)?;
    Ok(claim)
}

pub(crate) fn frame(
    binding: &ProductOriginalResultBindingV1,
    previous: Digest32,
    tag: u8,
    payload: &[u8],
) -> Result<(Vec<u8>, Digest32), Error> {
    let limit = match tag {
        CLAIM => 112,
        RESULT => original_inputs_codec::MAX_INPUT_BYTES,
        _ => return Err(Error::Corrupt),
    };
    if payload.is_empty() || payload.len() > limit {
        return Err(Error::Capacity);
    }
    let mut bytes = vec![tag];
    bytes.extend_from_slice(&(payload.len() as u32).to_be_bytes());
    bytes.extend_from_slice(payload);
    let mut preimage = b"hepta.product-original-result.frame.v1".to_vec();
    preimage.extend_from_slice(Digest32::of_bytes(&header(binding)).as_array());
    preimage.extend_from_slice(previous.as_array());
    preimage.extend_from_slice(&bytes);
    let digest = Digest32::of_bytes(&preimage);
    bytes.extend_from_slice(digest.as_array());
    Ok((bytes, digest))
}

pub(crate) fn replay(
    binding: &ProductOriginalResultBindingV1,
    bytes: &[u8],
) -> Result<StoredOriginal, Error> {
    if bytes.len() > MAX_FILE_BYTES {
        return Err(Error::Capacity);
    }
    if bytes.get(..HEADER) != Some(header(binding).as_slice()) {
        return Err(Error::Corrupt);
    }
    let mut state = StoredOriginal::default();
    let mut cursor = HEADER;
    while cursor < bytes.len() {
        let prefix = bytes.get(cursor..cursor + 5).ok_or(Error::Corrupt)?;
        let tag = prefix[0];
        let count =
            u32::from_be_bytes(prefix[1..5].try_into().map_err(|_| Error::Corrupt)?) as usize;
        let limit = match tag {
            CLAIM if state.claim.is_none() => 112,
            RESULT if state.claim.is_some() && state.inputs.is_none() => {
                original_inputs_codec::MAX_INPUT_BYTES
            }
            _ => return Err(Error::Corrupt),
        };
        if count == 0 || count > limit {
            return Err(Error::Capacity);
        }
        cursor += 5;
        let payload = bytes.get(cursor..cursor + count).ok_or(Error::Corrupt)?;
        cursor += count;
        let checksum = bytes.get(cursor..cursor + 32).ok_or(Error::Corrupt)?;
        cursor += 32;
        let previous = state.claim_digest.unwrap_or(Digest32::ZERO);
        let (_, expected) = frame(binding, previous, tag, payload)?;
        if checksum != expected.as_array() {
            return Err(Error::Corrupt);
        }
        if tag == CLAIM {
            state.claim = Some(decode_claim(payload)?);
            state.claim_digest = Some(expected);
        } else {
            // A checksum is not a schema check. Complete malformed inputs never
            // become a recoverable result, and cannot grant a fresh provider call.
            original_inputs_codec::decode(payload)?;
            state.inputs = Some(payload.to_vec());
            state.result_digest = Some(expected);
        }
    }
    Ok(state)
}
