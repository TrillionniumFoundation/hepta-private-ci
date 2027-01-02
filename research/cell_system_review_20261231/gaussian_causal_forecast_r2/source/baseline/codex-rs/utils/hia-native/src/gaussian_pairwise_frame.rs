use crate::NativeAbiError;

unsafe extern "C" {
    fn codex_hia_gaussian_pairwise_frame(
        request: *const u8,
        request_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Invoke the explicitly packed Gaussian frame profile, admitted by `link_owned_native`.
///
/// This is not the research `gp_seed`/`gp_step` ABI. The new HIA `f0` unpacks
/// private read roots and maps ordinary success to exactly 17,584 written bytes;
/// input rejection maps to 0xffff_ffff and numeric rejection to 0xffff_fffd
/// (retained as `NativeAbiError::InvalidResult`). Workspace must be empty.
/// No ELF loading, arbitrary function pointer or owner permission is accepted.
pub fn gaussian_pairwise_frame(
    request: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_gaussian_pairwise_frame,
        request,
        output,
        workspace,
    )
}
