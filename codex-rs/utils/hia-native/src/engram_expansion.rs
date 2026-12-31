use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_memory_engram_expansion(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Expands the complete bounded Engram graph with original relation directions.
pub fn memory_engram_expansion(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(codex_hia_memory_engram_expansion, source, output, workspace)
}
