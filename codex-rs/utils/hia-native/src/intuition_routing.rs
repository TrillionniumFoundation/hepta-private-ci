//! Pure calibrated eligibility and risk routing over caller-owned buffers.
use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_intuition_routing(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Classify the original ordered candidates without selecting or assigning mass.
pub fn intuition_routing(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(codex_hia_intuition_routing, source, output, workspace)
}
