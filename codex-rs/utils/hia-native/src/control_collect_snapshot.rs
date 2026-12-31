use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_control_collect_snapshot(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Collect a complete bounded Control snapshot through its admitted native module.
pub fn control_collect_snapshot(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_control_collect_snapshot,
        source,
        output,
        workspace,
    )
}
