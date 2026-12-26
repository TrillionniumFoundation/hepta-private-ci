use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_cognitive_learned_order(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Orders admitted signed prediction values, with original indices breaking ties.
pub fn cognitive_learned_order(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(codex_hia_cognitive_learned_order, source, output, workspace)
}
