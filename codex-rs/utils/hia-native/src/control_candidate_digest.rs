//! Safe slice boundary for the candidate digest's dedicated dynamic extent profile.
//!
//! This module does not change the fixed-capacity borrowed-buffer profile used
//! by other modules. Its only native target is the admitted candidate symbol.

use std::error::Error;
use std::fmt;

use crate::NativeBuffer;

const REPLY_BYTES: usize = 64;

/// A failure of the dedicated candidate digest ABI.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CandidateDigestAbiError {
    InvalidBufferExtent { buffer: NativeBuffer, actual: usize },
    LengthNotRepresentable { buffer: NativeBuffer, actual: usize },
    InvalidRequest,
    InsufficientBuffer,
    InvalidResult(u64),
}

impl fmt::Display for CandidateDigestAbiError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidBufferExtent { buffer, actual } => write!(
                formatter,
                "{buffer:?} candidate buffer has {actual} bytes; safe slice limit is {}",
                isize::MAX
            ),
            Self::LengthNotRepresentable { buffer, actual } => write!(
                formatter,
                "{buffer:?} candidate buffer length {actual} cannot be encoded as u64"
            ),
            Self::InvalidRequest => {
                formatter.write_str("candidate native module rejected the request frame")
            }
            Self::InsufficientBuffer => {
                formatter.write_str("candidate native module requires a larger buffer")
            }
            Self::InvalidResult(value) => write!(
                formatter,
                "candidate native module returned an invalid length or status: {value}"
            ),
        }
    }
}

impl Error for CandidateDigestAbiError {}

unsafe extern "C" {
    #[link_name = "codex_hia_control_candidate_digest"]
    fn candidate_digest_entry(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

fn checked_extent(buffer: NativeBuffer, actual: usize) -> Result<u64, CandidateDigestAbiError> {
    if actual > isize::MAX.unsigned_abs() {
        return Err(CandidateDigestAbiError::InvalidBufferExtent { buffer, actual });
    }
    u64::try_from(actual)
        .map_err(|_| CandidateDigestAbiError::LengthNotRepresentable { buffer, actual })
}

fn admit_result(value: u64, output_bytes: usize) -> Result<u32, CandidateDigestAbiError> {
    match value {
        0xffff_ffff => Err(CandidateDigestAbiError::InvalidRequest),
        0xffff_fffe => Err(CandidateDigestAbiError::InsufficientBuffer),
        64 if output_bytes >= REPLY_BYTES => Ok(64),
        value => Err(CandidateDigestAbiError::InvalidResult(value)),
    }
}

/// Execute the single admitted candidate digest module on the actual slices.
///
/// Lengths describe the supplied live allocations. Numeric extent checks do not
/// authenticate arbitrary foreign pointers. The HIA module validates its frame
/// and dynamic workspace requirement before mutation; semantic reply admission
/// remains with the typed caller.
pub fn control_candidate_digest(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, CandidateDigestAbiError> {
    let source_len = checked_extent(NativeBuffer::Source, source.len())?;
    let output_len = checked_extent(NativeBuffer::Output, output.len())?;
    let workspace_len = checked_extent(NativeBuffer::Workspace, workspace.len())?;

    // SAFETY: This selects one fixed source-admitted symbol, never a caller-
    // supplied function pointer. Safe Rust borrows supply live, non-overlapping
    // regions for this synchronous invocation. Each actual extent is no larger
    // than isize::MAX and was checked for the u64 ABI representation. The linked
    // artifact must be admitted for candidate-owned-slice-extents-v1, check every
    // source/workspace offset before use, and retain no pointer after return.
    let value = unsafe {
        candidate_digest_entry(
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
#[path = "control_candidate_digest_tests.rs"]
mod tests;
