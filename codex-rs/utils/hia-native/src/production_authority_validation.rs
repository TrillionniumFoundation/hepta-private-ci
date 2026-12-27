use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_production_authority_validation(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Compare full AgentIds or full-width expiry values in one bounded phase.
pub fn production_authority_validation(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_production_authority_validation,
        source,
        output,
        workspace,
    )
}
