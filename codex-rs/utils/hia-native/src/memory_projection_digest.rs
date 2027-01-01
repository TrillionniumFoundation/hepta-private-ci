use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_memory_projection_digest(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Calls the locked HIA domain entry over nonoverlapping borrowed buffers.
pub fn memory_projection_digest(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(
        codex_hia_memory_projection_digest,
        source,
        output,
        workspace,
    )
}

/// Calls the same fixed HIA owner with its private, bounded memo extent.
/// The original stateless helper above retains its 1 MiB buffer admission.
pub fn memory_projection_digest_memo(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    const MEMO_WORKSPACE_BYTES: usize = 608 + 128 + 48 * 1024 * 1024 + 8 * 56 + 48 * 1024 * 1024;
    for (buffer, actual, limit) in [
        (
            crate::NativeBuffer::Source,
            source.len(),
            crate::MAX_BUFFER_BYTES,
        ),
        (
            crate::NativeBuffer::Output,
            output.len(),
            crate::MAX_BUFFER_BYTES,
        ),
        (
            crate::NativeBuffer::Workspace,
            workspace.len(),
            MEMO_WORKSPACE_BYTES,
        ),
    ] {
        if actual > limit {
            return Err(NativeAbiError::BufferTooLarge { buffer, actual });
        }
    }
    // SAFETY: The fixed HIA symbol borrows these disjoint live Rust slices
    // synchronously. Each extent fits both its locked profile and u64.
    // HIA admits the complete private cache layout before any cache write.
    let value = unsafe {
        codex_hia_memory_projection_digest(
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
        value @ (64 | 160) if value <= output.len() as u64 => Ok(value as u32),
        value => Err(NativeAbiError::InvalidResult(value)),
    }
}
