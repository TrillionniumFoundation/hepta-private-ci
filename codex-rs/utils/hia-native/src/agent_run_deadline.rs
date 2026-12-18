use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_agent_run_deadline(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Evaluate the owner-local Agentd deadline transition.
pub fn agent_run_deadline(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(codex_hia_agent_run_deadline, source, output, workspace)
}
