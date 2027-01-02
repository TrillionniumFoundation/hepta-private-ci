//! Complete owned extents for the canonical-projection construction owner.

use std::error::Error;
use std::fmt;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum MemoryProjectionCanonicalizeAbiError {
    InvalidExtent,
    InvalidRequest,
    InsufficientBuffer,
    InvalidResult(u64),
}

impl fmt::Display for MemoryProjectionCanonicalizeAbiError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidExtent => {
                formatter.write_str("canonical projection extent is not representable")
            }
            Self::InvalidRequest => formatter.write_str("canonical projection frame is invalid"),
            Self::InsufficientBuffer => formatter.write_str("canonical projection buffer is short"),
            Self::InvalidResult(value) => write!(
                formatter,
                "canonical projection returned invalid status {value}"
            ),
        }
    }
}

impl Error for MemoryProjectionCanonicalizeAbiError {}

unsafe extern "C" {
    fn codex_hia_memory_projection_canonicalize(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Borrow all three complete slices for one synchronous fixed HIA symbol.
/// The returned 64-byte header admits records in the complete workspace; it
/// does not narrow the workspace extent to the u32 return-value domain.
pub fn memory_projection_canonicalize(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, MemoryProjectionCanonicalizeAbiError> {
    let source_len = u64::try_from(source.len())
        .map_err(|_| MemoryProjectionCanonicalizeAbiError::InvalidExtent)?;
    let output_len = u64::try_from(output.len())
        .map_err(|_| MemoryProjectionCanonicalizeAbiError::InvalidExtent)?;
    let workspace_len = u64::try_from(workspace.len())
        .map_err(|_| MemoryProjectionCanonicalizeAbiError::InvalidExtent)?;
    // SAFETY: Rust retains the three disjoint live borrows for this fixed
    // synchronous symbol. The source is immutable, no pointer is retained,
    // and the HIA entry checks complete extents before its first write.
    let value = unsafe {
        codex_hia_memory_projection_canonicalize(
            source.as_ptr(),
            source_len,
            output.as_mut_ptr(),
            output_len,
            workspace.as_mut_ptr(),
            workspace_len,
        )
    };
    match value {
        0xffff_ffff => Err(MemoryProjectionCanonicalizeAbiError::InvalidRequest),
        0xffff_fffe => Err(MemoryProjectionCanonicalizeAbiError::InsufficientBuffer),
        64 if output_len >= 64 => Ok(64),
        value => Err(MemoryProjectionCanonicalizeAbiError::InvalidResult(value)),
    }
}
