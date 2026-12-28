//! Pure request admission over caller-owned canonical buffers.
use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_intuition_request_admission(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Validate the original request fields, candidate digests, and stable order.
pub fn intuition_request_admission(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_intuition_request_admission,
        source,
        output,
        workspace,
    )
}
