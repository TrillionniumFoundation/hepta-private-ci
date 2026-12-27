//! Pure calibrated output distribution over caller-owned bounded buffers.
use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_intuition_distribution(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Compute the original calibrated candidate, abstain and slow-path probabilities.
pub fn intuition_distribution(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(codex_hia_intuition_distribution, source, output, workspace)
}
