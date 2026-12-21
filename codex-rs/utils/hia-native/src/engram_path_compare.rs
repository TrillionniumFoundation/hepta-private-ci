use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_memory_engram_path_compare(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Compares complete Engram path identities after full signed-magnitude priority.
pub fn memory_engram_path_compare(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(
        codex_hia_memory_engram_path_compare,
        source,
        output,
        workspace,
    )
}
