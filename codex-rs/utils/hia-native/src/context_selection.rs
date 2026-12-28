use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_context_selection(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Selects validated Context V2 rows within the mandatory and optional budgets.
pub fn context_selection(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(codex_hia_context_selection, source, output, workspace)
}
