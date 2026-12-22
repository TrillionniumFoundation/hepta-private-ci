//! Pure calibrated selection over caller-owned bounded buffers.
use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_intuition_selection(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Select from an already validated calibrated candidate sequence.
pub fn intuition_selection(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(codex_hia_intuition_selection, source, output, workspace)
}
