use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_memory_engram_resource_budget(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Checks Engram resource bounds in their original error-priority order.
pub fn memory_engram_resource_budget(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(
        codex_hia_memory_engram_resource_budget,
        source,
        output,
        workspace,
    )
}
