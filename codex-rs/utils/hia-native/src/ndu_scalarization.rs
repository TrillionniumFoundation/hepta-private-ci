use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_ndu_scalarization(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Scores admitted NDU candidates with checked signed Q32 ties-to-even arithmetic.
pub fn ndu_scalarization(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(codex_hia_ndu_scalarization, source, output, workspace)
}
