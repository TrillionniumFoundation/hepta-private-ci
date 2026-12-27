//! Pure prompt request admission over caller-owned bounded buffers.
use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_prompt_request_admission(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Evaluate the original prompt request bounds and digest checks in order.
pub fn prompt_request_admission(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_prompt_request_admission,
        source,
        output,
        workspace,
    )
}
