use crate::MAX_BUFFER_BYTES;
use crate::NativeAbiError;
use crate::NativeBuffer;

pub(super) type Entry = unsafe extern "C" fn(*const u8, u64, *mut u8, u64, *mut u8, u64) -> u64;

pub(super) fn invoke(
    entry: Entry,
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    for (buffer, actual) in [
        (NativeBuffer::Source, source.len()),
        (NativeBuffer::Output, output.len()),
        (NativeBuffer::Workspace, workspace.len()),
    ] {
        if actual > MAX_BUFFER_BYTES {
            return Err(NativeAbiError::BufferTooLarge { buffer, actual });
        }
    }
    // SAFETY: The only callers select fixed, admitted HIA symbols. Shared and
    // exclusive Rust slices supply valid, non-overlapping regions for the call.
    // Their lengths fit the locked execution profile and u64 on supported hosts.
    // The verified module borrows these regions only for this invocation and
    // checks its own offsets before reading or writing them.
    let value = unsafe {
        entry(
            source.as_ptr(),
            source.len() as u64,
            output.as_mut_ptr(),
            output.len() as u64,
            workspace.as_mut_ptr(),
            workspace.len() as u64,
        )
    };
    match value {
        0xffff_ffff => Err(NativeAbiError::InvalidRequest),
        0xffff_fffe => Err(NativeAbiError::InsufficientBuffer),
        value if value <= u64::from(u32::MAX) && value <= output.len() as u64 => Ok(value as u32),
        value => Err(NativeAbiError::InvalidResult(value)),
    }
}
