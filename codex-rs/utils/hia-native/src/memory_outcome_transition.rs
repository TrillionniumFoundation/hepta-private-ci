use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_memory_outcome_transition(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Evaluate one Memory event outcome transition using the admitted native module.
pub fn memory_outcome_transition(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_memory_outcome_transition,
        source,
        output,
        workspace,
    )
}
