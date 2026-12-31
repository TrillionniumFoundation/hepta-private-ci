use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_control_ndu_evaluation_digest(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Stream raw NDU evaluation fields through the admitted native canonical digest module.
pub fn control_ndu_evaluation_digest(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_control_ndu_evaluation_digest,
        source,
        output,
        workspace,
    )
}
