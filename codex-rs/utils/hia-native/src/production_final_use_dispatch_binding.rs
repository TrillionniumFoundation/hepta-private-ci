use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_production_final_use_dispatch_binding(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Compare one bounded piece of a complete final-use dispatch binding field.
pub fn production_final_use_dispatch_binding(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_production_final_use_dispatch_binding,
        source,
        output,
        workspace,
    )
}
