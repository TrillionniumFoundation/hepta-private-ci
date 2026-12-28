use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_production_cognitive_receipt_validation(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Apply one pure receipt-validation phase with complete-length byte witnesses.
pub fn production_cognitive_receipt_validation(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_production_cognitive_receipt_validation,
        source,
        output,
        workspace,
    )
}
