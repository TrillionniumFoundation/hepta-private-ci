use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_memory_engram_active_confidence(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Computes bounded Engram confidence from the full integer weighted sum.
pub fn memory_engram_active_confidence(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(
        codex_hia_memory_engram_active_confidence,
        source,
        output,
        workspace,
    )
}
