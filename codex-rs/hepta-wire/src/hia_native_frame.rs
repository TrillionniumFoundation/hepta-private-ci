use codex_hepta_types::Generation;

use crate::MAX_WIRE_PAYLOAD_BYTES;
use crate::StreamDecodeError;
use crate::WIRE_HEADER_BYTES as HEADER_FIXED_BYTES;
use crate::WireError;
use crate::WireV2Error;
use crate::frame::FrameHeader;

const REPLY_BYTES: usize = 64;
const MAX_ID_BYTES: usize = 128;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u64)]
enum FrameProfile {
    EnvelopeV2 = 1,
    EnvelopeV1 = 2,
    Stream = 3,
}

impl FrameProfile {
    const fn accepts_version(self, version: u16) -> bool {
        match self {
            Self::EnvelopeV2 => version == 2,
            Self::EnvelopeV1 => version == 1,
            Self::Stream => version == 1 || version == 2,
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
enum HeaderError {
    Truncated,
    Magic,
    Version(u16),
    IdentityLength,
    Generation,
    PayloadLength,
    LengthMismatch,
    NativeBoundary,
}

pub(crate) fn frame_header(encoded: &[u8]) -> Result<FrameHeader, WireV2Error> {
    header_with(
        encoded,
        FrameProfile::EnvelopeV2,
        codex_utils_hia_native::wire_frame,
    )
    .map_err(v2_error)
}

pub(crate) fn v1_frame_header(encoded: &[u8]) -> Result<FrameHeader, WireError> {
    header_with(
        encoded,
        FrameProfile::EnvelopeV1,
        codex_utils_hia_native::wire_frame,
    )
    .map_err(v1_error)
}

pub(crate) fn stream_frame_length(encoded: &[u8]) -> Result<usize, StreamDecodeError> {
    header_with(
        encoded,
        FrameProfile::Stream,
        codex_utils_hia_native::wire_frame,
    )
    .map(|header| header.payload_end)
    .map_err(stream_error)
}

#[cfg(test)]
fn frame_header_with<E>(
    encoded: &[u8],
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, E>,
) -> Result<FrameHeader, WireV2Error> {
    header_with(encoded, FrameProfile::EnvelopeV2, invoke).map_err(v2_error)
}

fn header_with<E>(
    encoded: &[u8],
    profile: FrameProfile,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, E>,
) -> Result<FrameHeader, HeaderError> {
    let length = u64::try_from(encoded.len()).map_err(|_| HeaderError::NativeBoundary)?;
    let prefix = &encoded[..encoded.len().min(HEADER_FIXED_BYTES)];
    let mut source = [0_u8; 16 + HEADER_FIXED_BYTES];
    source[..8].copy_from_slice(&(profile as u64).to_le_bytes());
    source[8..16].copy_from_slice(&length.to_le_bytes());
    source[16..16 + prefix.len()].copy_from_slice(prefix);
    let mut output = [0xa5_u8; REPLY_BYTES];
    let written = invoke(&source[..16 + prefix.len()], &mut output, &mut [])
        .map_err(|_| HeaderError::NativeBoundary)?;
    if written != REPLY_BYTES as u32 {
        return Err(HeaderError::NativeBoundary);
    }
    let mut words = [0_u64; 8];
    for (word, bytes) in words.iter_mut().zip(output.chunks_exact(/*chunk_size*/ 8)) {
        *word = u64::from_le_bytes(bytes.try_into().map_err(|_| HeaderError::NativeBoundary)?);
    }
    let [protocol, tag, a, b, c, d, reserved_a, reserved_b] = words;
    if protocol != 1 || reserved_a != 0 || reserved_b != 0 {
        return Err(HeaderError::NativeBoundary);
    }
    if tag == 0 {
        let schema_end = usize::try_from(a).map_err(|_| HeaderError::NativeBoundary)?;
        let producer_end = usize::try_from(b).map_err(|_| HeaderError::NativeBoundary)?;
        let payload_end = usize::try_from(c).map_err(|_| HeaderError::NativeBoundary)?;
        let schema_length = schema_end
            .checked_sub(HEADER_FIXED_BYTES)
            .ok_or(HeaderError::NativeBoundary)?;
        let producer_length = producer_end
            .checked_sub(schema_end)
            .ok_or(HeaderError::NativeBoundary)?;
        let payload_length = payload_end
            .checked_sub(producer_end)
            .ok_or(HeaderError::NativeBoundary)?;
        if !(1..=MAX_ID_BYTES).contains(&schema_length)
            || !(1..=MAX_ID_BYTES).contains(&producer_length)
            || !(1..=MAX_WIRE_PAYLOAD_BYTES).contains(&payload_length)
            || (profile != FrameProfile::Stream && payload_end != encoded.len())
        {
            return Err(HeaderError::NativeBoundary);
        }
        if encoded.get(..4) != Some(b"HPTA".as_slice())
            || !profile.accepts_version(read_u16(encoded, /*start*/ 4)?)
        {
            return Err(HeaderError::NativeBoundary);
        }
        let generation = Generation::new(d).map_err(|_| HeaderError::NativeBoundary)?;
        // Returned slices and typed metadata must still describe this frame.
        // Error selection and precedence remain in the HIA admission routine.
        if schema_length
            != usize::from(read_u16(encoded, /*start*/ 6).map_err(|_| HeaderError::NativeBoundary)?)
            || producer_length
                != usize::from(
                    read_u16(encoded, /*start*/ 8).map_err(|_| HeaderError::NativeBoundary)?,
                )
            || u64::try_from(payload_length).map_err(|_| HeaderError::NativeBoundary)?
                != u64::from(
                    read_u32(encoded, /*start*/ 50).map_err(|_| HeaderError::NativeBoundary)?,
                )
            || generation.get()
                != read_u64(encoded, /*start*/ 10).map_err(|_| HeaderError::NativeBoundary)?
        {
            return Err(HeaderError::NativeBoundary);
        }
        return Ok(FrameHeader {
            schema_end,
            producer_end,
            payload_end,
            generation,
        });
    }
    if b != 0 || c != 0 || d != 0 || (tag != 3 && a != 0) {
        return Err(HeaderError::NativeBoundary);
    }
    if encoded.len() < HEADER_FIXED_BYTES {
        return if tag == 1 {
            Err(HeaderError::Truncated)
        } else {
            Err(HeaderError::NativeBoundary)
        };
    }
    match tag {
        2 => Err(HeaderError::Magic),
        3 => {
            let version = u16::try_from(a).map_err(|_| HeaderError::NativeBoundary)?;
            if profile.accepts_version(version)
                || version
                    != read_u16(encoded, /*start*/ 4).map_err(|_| HeaderError::NativeBoundary)?
            {
                return Err(HeaderError::NativeBoundary);
            }
            Err(HeaderError::Version(version))
        }
        4 => Err(HeaderError::IdentityLength),
        5 => Err(HeaderError::Generation),
        6 => Err(HeaderError::PayloadLength),
        7 if profile != FrameProfile::Stream => Err(HeaderError::LengthMismatch),
        _ => Err(HeaderError::NativeBoundary),
    }
}

fn read_word<const N: usize>(bytes: &[u8], start: usize) -> Result<[u8; N], HeaderError> {
    let end = start.checked_add(N).ok_or(HeaderError::NativeBoundary)?;
    bytes
        .get(start..end)
        .ok_or(HeaderError::NativeBoundary)?
        .try_into()
        .map_err(|_| HeaderError::NativeBoundary)
}

fn read_u16(bytes: &[u8], start: usize) -> Result<u16, HeaderError> {
    Ok(u16::from_be_bytes(read_word(bytes, start)?))
}

fn read_u32(bytes: &[u8], start: usize) -> Result<u32, HeaderError> {
    Ok(u32::from_be_bytes(read_word(bytes, start)?))
}

fn read_u64(bytes: &[u8], start: usize) -> Result<u64, HeaderError> {
    Ok(u64::from_be_bytes(read_word(bytes, start)?))
}

fn v2_error(error: HeaderError) -> WireV2Error {
    match error {
        HeaderError::Truncated => WireV2Error::Truncated,
        HeaderError::Magic => WireV2Error::Magic,
        HeaderError::Version(value) => WireV2Error::Version(value),
        HeaderError::IdentityLength => WireV2Error::IdentityLength,
        HeaderError::Generation => WireV2Error::Generation,
        HeaderError::PayloadLength => WireV2Error::PayloadLength,
        HeaderError::LengthMismatch => WireV2Error::LengthMismatch,
        HeaderError::NativeBoundary => WireV2Error::NativeBoundary,
    }
}

fn v1_error(error: HeaderError) -> WireError {
    match error {
        HeaderError::Truncated => WireError::Truncated,
        HeaderError::Magic => WireError::Magic,
        HeaderError::Version(value) => WireError::Version(value),
        HeaderError::IdentityLength => WireError::IdentityLength,
        HeaderError::Generation => WireError::Generation,
        HeaderError::PayloadLength => WireError::PayloadLength,
        HeaderError::LengthMismatch => WireError::LengthMismatch,
        HeaderError::NativeBoundary => WireError::NativeBoundary,
    }
}

fn stream_error(error: HeaderError) -> StreamDecodeError {
    match error {
        HeaderError::Truncated => StreamDecodeError::TruncatedHeader,
        HeaderError::Magic => StreamDecodeError::Magic,
        HeaderError::Version(value) => StreamDecodeError::Version(value),
        HeaderError::IdentityLength => StreamDecodeError::IdentityLength,
        HeaderError::Generation => StreamDecodeError::Generation,
        HeaderError::PayloadLength => StreamDecodeError::PayloadLength,
        HeaderError::LengthMismatch | HeaderError::NativeBoundary => {
            StreamDecodeError::NativeBoundary
        }
    }
}

#[cfg(test)]
#[path = "hia_native_frame_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "hia_native_header_profile_tests.rs"]
mod profile_tests;
