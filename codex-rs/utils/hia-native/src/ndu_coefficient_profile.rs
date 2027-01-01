//! Coefficient-profile admission and preimages over borrowed, non-overlapping buffers.
use crate::NativeAbiError;
unsafe extern "C" {
    fn codex_hia_ndu_coefficient_profile(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}
/// Admit original coefficient fields and encode their standard-hash preimage.
pub fn ndu_coefficient_profile(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_ndu_coefficient_profile,
        source,
        output,
        workspace,
    )
}
