//! Dedicated bounded extents for the Worker capture-state component.
use std::error::Error;
use std::fmt;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NativeTurnCaptureStateAbiError {
    InvalidExtent,
    InvalidRequest,
    InsufficientBuffer,
    InvalidResult(u64),
}

impl fmt::Display for NativeTurnCaptureStateAbiError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidExtent => {
                f.write_str("capture-state buffer extent exceeds its dedicated limit")
            }
            Self::InvalidRequest => f.write_str("capture-state frame or native state is invalid"),
            Self::InsufficientBuffer => f.write_str("capture-state output buffer is short"),
            Self::InvalidResult(value) => {
                write!(f, "capture-state returned invalid status {value}")
            }
        }
    }
}
impl Error for NativeTurnCaptureStateAbiError {}

unsafe extern "C" {
    fn codex_hia_native_turn_capture_state(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Mutate one caller-owned capture state; retain no host pointer or callback.
pub fn native_turn_capture_state(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeTurnCaptureStateAbiError> {
    if source.len() > 4 * 1024 * 1024 + 256
        || output.len() > isize::MAX.unsigned_abs()
        || workspace.len() != 65_600
    {
        return Err(NativeTurnCaptureStateAbiError::InvalidExtent);
    }
    let source_len =
        u64::try_from(source.len()).map_err(|_| NativeTurnCaptureStateAbiError::InvalidExtent)?;
    let output_len =
        u64::try_from(output.len()).map_err(|_| NativeTurnCaptureStateAbiError::InvalidExtent)?;
    let workspace_len = u64::try_from(workspace.len())
        .map_err(|_| NativeTurnCaptureStateAbiError::InvalidExtent)?;
    // SAFETY: Live Rust borrows provide disjoint allocations for this one fixed
    // synchronous symbol. The dedicated bounded extents and kernel preflight
    // check all offsets; every rejection preserves the complete state/output.
    let value = unsafe {
        codex_hia_native_turn_capture_state(
            source.as_ptr(),
            source_len,
            output.as_mut_ptr(),
            output_len,
            workspace.as_mut_ptr(),
            workspace_len,
        )
    };
    match value {
        64 if output.len() >= 64 => Ok(64),
        0xffff_ffff => Err(NativeTurnCaptureStateAbiError::InvalidRequest),
        0xffff_fffe => Err(NativeTurnCaptureStateAbiError::InsufficientBuffer),
        value => Err(NativeTurnCaptureStateAbiError::InvalidResult(value)),
    }
}
