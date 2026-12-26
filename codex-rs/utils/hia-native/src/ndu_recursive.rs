use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_ndu_recursive(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Computes validated finite-horizon recursive utility with Q32 ties-to-even arithmetic.
pub fn ndu_recursive(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(codex_hia_ndu_recursive, source, output, workspace)
}
