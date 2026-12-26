use super::Digest32;
use super::Generation;
use super::MAX_ID_BYTES;
use super::MAX_WIRE_PAYLOAD_BYTES;
use super::StableId;
use super::WireV2Error;

const REPLY_BYTES: usize = 72;
const WORKSPACE_BYTES: usize = 608;
const METADATA_BYTES: usize = 320;

pub(super) fn frame_digest(
    schema: &StableId,
    producer: &StableId,
    generation: Generation,
    payload: &[u8],
) -> Result<Digest32, WireV2Error> {
    frame_digest_with(
        schema,
        producer,
        generation,
        payload,
        codex_utils_hia_native::wire_digest,
    )
}

fn frame_digest_with<E>(
    schema: &StableId,
    producer: &StableId,
    generation: Generation,
    payload: &[u8],
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, E>,
) -> Result<Digest32, WireV2Error> {
    let schema = schema.as_str().as_bytes();
    let producer = producer.as_str().as_bytes();
    if !(1..=MAX_ID_BYTES).contains(&schema.len())
        || !(1..=MAX_ID_BYTES).contains(&producer.len())
        || !(1..=MAX_WIRE_PAYLOAD_BYTES).contains(&payload.len())
    {
        return Err(WireV2Error::NativeBoundary);
    }
    let schema_length = u64::try_from(schema.len()).map_err(|_| WireV2Error::NativeBoundary)?;
    let producer_length = u64::try_from(producer.len()).map_err(|_| WireV2Error::NativeBoundary)?;
    let payload_length = u64::try_from(payload.len()).map_err(|_| WireV2Error::NativeBoundary)?;
    let metadata = [1, schema_length, producer_length, generation.get()];
    let mut workspace = [0_u8; WORKSPACE_BYTES];
    for (bytes, word) in workspace[..32]
        .chunks_exact_mut(/*chunk_size*/ 8)
        .zip(metadata)
    {
        bytes.copy_from_slice(&word.to_le_bytes());
    }
    let schema_end = 32 + schema.len();
    let producer_end = schema_end + producer.len();
    workspace[32..schema_end].copy_from_slice(schema);
    workspace[schema_end..producer_end].copy_from_slice(producer);
    let mut output = [0xa5_u8; REPLY_BYTES];
    let written =
        invoke(payload, &mut output, &mut workspace).map_err(|_| WireV2Error::NativeBoundary)?;
    if written != REPLY_BYTES as u32 {
        return Err(WireV2Error::NativeBoundary);
    }
    // The reply and preserved workspace must still describe this exact request.
    // SHA-256 itself is owned by the admitted native module.
    let expected = [
        1,
        payload_length,
        schema_length,
        producer_length,
        generation.get(),
    ];
    if output[..40]
        .chunks_exact(/*chunk_size*/ 8)
        .zip(expected)
        .any(|(bytes, word)| bytes != word.to_le_bytes())
        || workspace[..32]
            .chunks_exact(/*chunk_size*/ 8)
            .zip(metadata)
            .any(|(bytes, word)| bytes != word.to_le_bytes())
        || workspace[32..schema_end] != *schema
        || workspace[schema_end..producer_end] != *producer
        || workspace[producer_end..METADATA_BYTES]
            .iter()
            .any(|byte| *byte != 0)
    {
        return Err(WireV2Error::NativeBoundary);
    }
    let digest = output[40..]
        .try_into()
        .map_err(|_| WireV2Error::NativeBoundary)?;
    Ok(Digest32::from_array(digest))
}

#[cfg(test)]
#[path = "hia_native_digest_tests.rs"]
mod tests;
