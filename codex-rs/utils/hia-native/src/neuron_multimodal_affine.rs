use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_neuron_multimodal_affine(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Evaluate one bounded Q24 affine row with one final truncation toward zero.
pub fn neuron_multimodal_affine(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_neuron_multimodal_affine,
        source,
        output,
        workspace,
    )
}
