use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_event_buffer_batch(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Select an Agentd event batch while preserving the original cursor semantics.
pub fn event_buffer_batch(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(codex_hia_event_buffer_batch, source, output, workspace)
}
