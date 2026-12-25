use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_neuron_temporal_credit(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Computes bounded temporal Q24 accumulation and projection; this v1 frame requires empty workspace.
pub fn neuron_temporal_credit(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(codex_hia_neuron_temporal_credit, source, output, workspace)
}
