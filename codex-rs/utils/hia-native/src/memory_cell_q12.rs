use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_memory_cell_q12(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Computes the bounded, pure int16 Q12 Memory Cell forward readout.
pub fn memory_cell_q12(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(codex_hia_memory_cell_q12, source, output, workspace)
}
