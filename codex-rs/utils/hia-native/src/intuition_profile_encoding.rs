//! Canonical profile preimages over borrowed, non-overlapping buffers.
use crate::NativeAbiError;
unsafe extern "C" {
    fn codex_hia_intuition_profile_encoding(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}
/// Encode profile fields without owning hashing, authentication or authority.
pub fn intuition_profile_encoding(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_intuition_profile_encoding,
        source,
        output,
        workspace,
    )
}
