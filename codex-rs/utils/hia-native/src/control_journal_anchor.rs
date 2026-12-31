use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_control_journal_anchor(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Execute anchor encoding, decoding, advance validation or compare-and-advance.
pub fn control_journal_anchor(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(codex_hia_control_journal_anchor, source, output, workspace)
}
