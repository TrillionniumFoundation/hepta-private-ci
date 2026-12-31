use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_compact_retention(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Run the ordered compaction record, byte and token retention allocator.
pub fn compact_retention(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(codex_hia_compact_retention, source, output, workspace)
}
