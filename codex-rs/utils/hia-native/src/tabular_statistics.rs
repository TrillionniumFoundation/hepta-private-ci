use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_tabular_statistics(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Updates bounded signed tabular statistics or returns their ties-even mean.
pub fn tabular_statistics(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(codex_hia_tabular_statistics, source, output, workspace)
}
