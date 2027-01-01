use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_timestamp_epoch(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Executes the locked epoch and clock numeric conversions.
pub fn timestamp_epoch(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(codex_hia_timestamp_epoch, source, output, workspace)
}
