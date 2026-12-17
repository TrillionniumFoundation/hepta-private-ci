use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_numeric_rescale(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Rescales signed numeric vectors with exact profile rounding and error bounds.
pub fn numeric_rescale(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(codex_hia_numeric_rescale, source, output, workspace)
}
