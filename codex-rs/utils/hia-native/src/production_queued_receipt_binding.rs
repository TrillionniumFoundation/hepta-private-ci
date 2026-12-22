use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_production_queued_receipt_binding(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Compare one complete scalar or bounded piece of a queued receipt field.
pub fn production_queued_receipt_binding(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_production_queued_receipt_binding,
        source,
        output,
        workspace,
    )
}
