use super::FrameHeader;
use super::Generation;
use super::HEADER_FIXED_BYTES;
use super::MAX_ID_BYTES;
use super::MAX_WIRE_PAYLOAD_BYTES;
use super::WIRE_V2_VERSION;
use super::WireV2Error;
use super::read_u16;
use super::read_u32;
use super::read_u64;

const REPLY_BYTES: usize = 64;

pub(super) fn frame_header(encoded: &[u8]) -> Result<FrameHeader, WireV2Error> {
    frame_header_with(encoded, codex_utils_hia_native::wire_frame)
}

fn frame_header_with<E>(
    encoded: &[u8],
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, E>,
) -> Result<FrameHeader, WireV2Error> {
    let length = u64::try_from(encoded.len()).map_err(|_| WireV2Error::NativeBoundary)?;
    let prefix = &encoded[..encoded.len().min(HEADER_FIXED_BYTES)];
    let mut source = [0_u8; 16 + HEADER_FIXED_BYTES];
    source[..8].copy_from_slice(&1_u64.to_le_bytes());
    source[8..16].copy_from_slice(&length.to_le_bytes());
    source[16..16 + prefix.len()].copy_from_slice(prefix);
    let mut output = [0xa5_u8; REPLY_BYTES];
    let written = invoke(&source[..16 + prefix.len()], &mut output, &mut [])
        .map_err(|_| WireV2Error::NativeBoundary)?;
    if written != REPLY_BYTES as u32 {
        return Err(WireV2Error::NativeBoundary);
    }
    let mut words = [0_u64; 8];
    for (word, bytes) in words.iter_mut().zip(output.chunks_exact(/*chunk_size*/ 8)) {
        *word = u64::from_le_bytes(bytes.try_into().map_err(|_| WireV2Error::NativeBoundary)?);
    }
    let [protocol, tag, a, b, c, d, reserved_a, reserved_b] = words;
    if protocol != 1 || reserved_a != 0 || reserved_b != 0 {
        return Err(WireV2Error::NativeBoundary);
    }
    if tag == 0 {
        let schema_end = usize::try_from(a).map_err(|_| WireV2Error::NativeBoundary)?;
        let producer_end = usize::try_from(b).map_err(|_| WireV2Error::NativeBoundary)?;
        let payload_end = usize::try_from(c).map_err(|_| WireV2Error::NativeBoundary)?;
        let schema_length = schema_end
            .checked_sub(HEADER_FIXED_BYTES)
            .ok_or(WireV2Error::NativeBoundary)?;
        let producer_length = producer_end
            .checked_sub(schema_end)
            .ok_or(WireV2Error::NativeBoundary)?;
        let payload_length = payload_end
            .checked_sub(producer_end)
            .ok_or(WireV2Error::NativeBoundary)?;
        if !(1..=MAX_ID_BYTES).contains(&schema_length)
            || !(1..=MAX_ID_BYTES).contains(&producer_length)
            || !(1..=MAX_WIRE_PAYLOAD_BYTES).contains(&payload_length)
            || payload_end != encoded.len()
        {
            return Err(WireV2Error::NativeBoundary);
        }
        let generation = Generation::new(d).map_err(|_| WireV2Error::NativeBoundary)?;
        // Returned slices and typed metadata must still describe this frame.
        // Error selection and precedence remain in the HIA admission routine.
        if schema_length
            != usize::from(read_u16(encoded, /*start*/ 6).map_err(|_| WireV2Error::NativeBoundary)?)
            || producer_length
                != usize::from(
                    read_u16(encoded, /*start*/ 8).map_err(|_| WireV2Error::NativeBoundary)?,
                )
            || u64::try_from(payload_length).map_err(|_| WireV2Error::NativeBoundary)?
                != u64::from(
                    read_u32(encoded, /*start*/ 50).map_err(|_| WireV2Error::NativeBoundary)?,
                )
            || generation.get()
                != read_u64(encoded, /*start*/ 10).map_err(|_| WireV2Error::NativeBoundary)?
        {
            return Err(WireV2Error::NativeBoundary);
        }
        return Ok(FrameHeader {
            schema_end,
            producer_end,
            payload_end,
            generation,
        });
    }
    if b != 0 || c != 0 || d != 0 || (tag != 3 && a != 0) {
        return Err(WireV2Error::NativeBoundary);
    }
    if encoded.len() < HEADER_FIXED_BYTES {
        return if tag == 1 {
            Err(WireV2Error::Truncated)
        } else {
            Err(WireV2Error::NativeBoundary)
        };
    }
    match tag {
        2 => Err(WireV2Error::Magic),
        3 => {
            let version = u16::try_from(a).map_err(|_| WireV2Error::NativeBoundary)?;
            if version == WIRE_V2_VERSION
                || version
                    != read_u16(encoded, /*start*/ 4).map_err(|_| WireV2Error::NativeBoundary)?
            {
                return Err(WireV2Error::NativeBoundary);
            }
            Err(WireV2Error::Version(version))
        }
        4 => Err(WireV2Error::IdentityLength),
        5 => Err(WireV2Error::Generation),
        6 => Err(WireV2Error::PayloadLength),
        7 => Err(WireV2Error::LengthMismatch),
        _ => Err(WireV2Error::NativeBoundary),
    }
}

#[cfg(test)]
#[path = "hia_native_frame_tests.rs"]
mod tests;
