use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_ndu_preference(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Run the admitted bounded preference loop through the borrowed-buffer ABI.
///
/// The typed caller retains state identity, revisions, digests and receipts.
pub fn ndu_preference(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(codex_hia_ndu_preference, source, output, workspace)
}
