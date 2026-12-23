use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_prompt_portfolio_step(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Evaluate one numeric prompt portfolio step using the admitted native module.
pub fn prompt_portfolio_step(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_prompt_portfolio_step,
        source,
        output,
        workspace,
    )
}
