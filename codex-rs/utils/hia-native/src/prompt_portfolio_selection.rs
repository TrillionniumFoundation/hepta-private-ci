//! Pure Prompt portfolio selection over three bounded borrowed buffers.
use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_prompt_portfolio_selection(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Invoke one frame through the shared bounded-buffer ABI.
pub fn prompt_portfolio_selection(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_prompt_portfolio_selection,
        source,
        output,
        workspace,
    )
}
