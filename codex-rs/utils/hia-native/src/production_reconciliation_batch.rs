use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_production_reconciliation_batch(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Select the next effect and counters for one private reconciliation batch.
pub fn production_reconciliation_batch(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_production_reconciliation_batch,
        source,
        output,
        workspace,
    )
}
