use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_ndu_candidate_admission(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Run the complete bounded candidate admission kernel through the borrowed-buffer ABI.
///
/// The typed caller retains identities, contribution validation, receipts and cross-candidate error order.
pub fn ndu_candidate_admission(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(codex_hia_ndu_candidate_admission, source, output, workspace)
}
