use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_neuron_phase_belief(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// SHA256 of the admitted static archive captured by `link_native` in OUT_DIR.
/// This identifies the HIA artifact, not the complete consumer executable.
pub const NEURON_PHASE_BELIEF_ARCHIVE_SHA256: &str = env!("CODEX_HIA_PHASE_BELIEF_ARCHIVE_SHA256");

/// Evaluate the locked Phase profile through its safe borrowed-buffer ABI.
/// The input is exactly 200 bytes, output exactly 72, and workspace empty.
/// Success returns 72; numerical rejection is `InvalidResult(0xffff_fffc)`.
/// Every rejected invocation leaves the output unchanged. Safe Rust slices
/// provide the non-overlapping memory contract; this is not a raw-C alias test.
pub fn neuron_phase_belief(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(codex_hia_neuron_phase_belief, source, output, workspace)
}

#[cfg(test)]
#[path = "neuron_phase_belief_tests.rs"]
mod tests;
