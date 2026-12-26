use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_neuron_plasticity(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Computes bounded Q24 plasticity arithmetic; this v1 frame requires empty workspace.
pub fn neuron_plasticity(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(codex_hia_neuron_plasticity, source, output, workspace)
}
