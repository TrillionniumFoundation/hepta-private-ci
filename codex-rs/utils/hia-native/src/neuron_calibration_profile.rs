use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_neuron_calibration_profile(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Evaluate the original calibration-profile numeric validation contract.
pub fn neuron_calibration_profile(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_neuron_calibration_profile,
        source,
        output,
        workspace,
    )
}
