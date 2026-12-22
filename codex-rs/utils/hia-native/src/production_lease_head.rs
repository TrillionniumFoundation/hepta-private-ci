use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_production_lease_head(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Evaluate a production factory lease-head frame using the admitted HIA module.
pub fn production_lease_head(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(codex_hia_production_lease_head, source, output, workspace)
}
