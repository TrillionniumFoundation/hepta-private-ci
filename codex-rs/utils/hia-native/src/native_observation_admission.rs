//! Pure native observation admission over caller-owned bounded buffers.
use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_native_observation_admission(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Evaluate one bounded window of original NativeJournal observation admission.
pub fn native_observation_admission(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_native_observation_admission,
        source,
        output,
        workspace,
    )
}
