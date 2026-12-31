use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_model_cache_freshness(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Executes the locked model-cache freshness protocol over nonoverlapping buffers.
pub fn model_cache_freshness(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(codex_hia_model_cache_freshness, source, output, workspace)
}
