use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_ndu_pareto(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Selects the non-deteriorating tolerant Pareto frontier over full signed Q32 values.
pub fn ndu_pareto(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(codex_hia_ndu_pareto, source, output, workspace)
}
