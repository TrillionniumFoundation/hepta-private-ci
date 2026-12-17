use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_cognitive_context_delivery(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Decides whether one owner-admitted, serialized context item fits delivery.
pub fn cognitive_context_delivery(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(
        codex_hia_cognitive_context_delivery,
        source,
        output,
        workspace,
    )
}
