use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_operations_owner_handoff(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Evaluate the two pure durable owner-handoff decisions at their original reads.
pub fn operations_owner_handoff(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_operations_owner_handoff,
        source,
        output,
        workspace,
    )
}
