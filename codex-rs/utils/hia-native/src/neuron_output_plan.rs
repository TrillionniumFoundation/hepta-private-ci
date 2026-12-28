use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_neuron_output_plan(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Prepare the existing runtime resource accounting and active-index plan.
pub fn neuron_output_plan(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(codex_hia_neuron_output_plan, source, output, workspace)
}
