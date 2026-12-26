//! Pure shared inference journal budget admission over caller-owned buffers.
use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_inference_journal_budget(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Evaluate the shared journal budget and preserve arithmetic error precedence.
pub fn inference_journal_budget(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_inference_journal_budget,
        source,
        output,
        workspace,
    )
}
