use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_prompt_lifecycle_revision(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Evaluate one prompt revision or governed lifecycle decision using the admitted native module.
pub fn prompt_lifecycle_revision(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_prompt_lifecycle_revision,
        source,
        output,
        workspace,
    )
}
