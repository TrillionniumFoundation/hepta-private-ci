use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_timestamp_format(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Executes the locked UTC, RFC3339 and Timestamp Display formatting protocol.
pub fn timestamp_format(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(codex_hia_timestamp_format, source, output, workspace)
}
