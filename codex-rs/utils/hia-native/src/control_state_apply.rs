use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_control_state_apply(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Apply one fenced desired-state transition using the admitted native module.
pub fn control_state_apply(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(codex_hia_control_state_apply, source, output, workspace)
}
