use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_world_model_probabilities(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Projects the complete admitted world-model count law with stable ties.
pub fn world_model_probabilities(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(
        codex_hia_world_model_probabilities,
        source,
        output,
        workspace,
    )
}
