//! Canonical Intuition preimage encoding over borrowed, non-overlapping buffers.
use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_intuition_encoding(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Encode one bounded frame. Receipt streams retain their full u32 item domain.
pub fn intuition_encoding(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(codex_hia_intuition_encoding, source, output, workspace)
}
