use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_neuron_f32le_q24(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Convert a framed F32LE vector atomically with exact signed Q24 rounding.
pub fn neuron_f32le_q24(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(codex_hia_neuron_f32le_q24, source, output, workspace)
}

#[cfg(test)]
#[path = "neuron_f32le_q24_tests.rs"]
mod tests;
