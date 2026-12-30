//! Safe slice boundary for the model metadata lookup extent profile.
//!
//! Existing modules retain their original fixed-capacity or dedicated profiles.
//! This bridge selects only the admitted model metadata lookup symbol.

use std::error::Error;
use std::fmt;

use crate::NativeBuffer;

const REPLY_BYTES: usize = 64;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ModelMetadataLookupAbiError {
    InvalidBufferExtent { buffer: NativeBuffer, actual: usize },
    LengthNotRepresentable { buffer: NativeBuffer, actual: usize },
    InvalidRequest,
    InsufficientBuffer,
    InvalidResult(u64),
}

impl fmt::Display for ModelMetadataLookupAbiError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidBufferExtent { buffer, actual } => write!(
                formatter,
                "{buffer:?} model metadata buffer has {actual} bytes; safe slice limit is {}",
                isize::MAX
            ),
            Self::LengthNotRepresentable { buffer, actual } => write!(
                formatter,
                "{buffer:?} model metadata buffer length {actual} cannot be encoded as u64"
            ),
            Self::InvalidRequest => {
                formatter.write_str("model metadata native module rejected the request frame")
            }
            Self::InsufficientBuffer => {
                formatter.write_str("model metadata native module requires a larger output buffer")
            }
            Self::InvalidResult(value) => write!(
                formatter,
                "model metadata native module returned an invalid length or status: {value}"
            ),
        }
    }
}

impl Error for ModelMetadataLookupAbiError {}

unsafe extern "C" {
    #[link_name = "codex_hia_model_metadata_lookup"]
    fn model_metadata_lookup_entry(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

fn checked_extent(buffer: NativeBuffer, actual: usize) -> Result<u64, ModelMetadataLookupAbiError> {
    if actual > isize::MAX.unsigned_abs() {
        return Err(ModelMetadataLookupAbiError::InvalidBufferExtent { buffer, actual });
    }
    u64::try_from(actual)
        .map_err(|_| ModelMetadataLookupAbiError::LengthNotRepresentable { buffer, actual })
}

fn admit_result(value: u64, output_bytes: usize) -> Result<u32, ModelMetadataLookupAbiError> {
    match value {
        0xffff_ffff => Err(ModelMetadataLookupAbiError::InvalidRequest),
        0xffff_fffe => Err(ModelMetadataLookupAbiError::InsufficientBuffer),
        64 if output_bytes >= REPLY_BYTES => Ok(64),
        value => Err(ModelMetadataLookupAbiError::InvalidResult(value)),
    }
}

/// Select model metadata using the supplied complete query and candidate frame.
///
/// All lengths describe live Rust allocations. The kernel rejects a nonempty
/// workspace, validates the entire frame and its UTF-8 before checking output
/// capacity, writes exactly 64 bytes on success, and retains no pointer.
pub fn model_metadata_lookup(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, ModelMetadataLookupAbiError> {
    let source_len = checked_extent(NativeBuffer::Source, source.len())?;
    let output_len = checked_extent(NativeBuffer::Output, output.len())?;
    let workspace_len = checked_extent(NativeBuffer::Workspace, workspace.len())?;

    // SAFETY: This is one fixed, source-admitted symbol, not an external
    // function pointer. Rust borrows provide live, non-overlapping allocations
    // for the synchronous call. The three actual extents fit isize::MAX and
    // the u64 ABI. The artifact must use the complete B3 path and the dedicated
    // model-metadata-owned-slice-extents-v1 profile, which checks every frame
    // offset before reading and every output extent before writing.
    let value = unsafe {
        model_metadata_lookup_entry(
            source.as_ptr(),
            source_len,
            output.as_mut_ptr(),
            output_len,
            workspace.as_mut_ptr(),
            workspace_len,
        )
    };
    admit_result(value, output.len())
}

#[cfg(test)]
#[path = "model_metadata_lookup_tests.rs"]
mod tests;
