use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_artifact_registry_decision(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Evaluate one artifact registration, state or lineage decision using the admitted native module.
pub fn artifact_registry_decision(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_artifact_registry_decision,
        source,
        output,
        workspace,
    )
}
