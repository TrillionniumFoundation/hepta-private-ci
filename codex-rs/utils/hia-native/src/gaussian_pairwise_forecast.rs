use crate::NativeAbiError;

/// SHA of the exact archive admitted and staged by the owned static linker.
pub const GAUSSIAN_PAIRWISE_FORECAST_ARCHIVE_SHA256: &str =
    env!("CODEX_HIA_GAUSSIAN_PAIRWISE_FORECAST_ARCHIVE_SHA256");

unsafe extern "C" {
    fn codex_hia_gaussian_pairwise_forecast(
        request: *const u8,
        request_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Call the fixed read-only forecast profile with exact 19,328/8/0 byte loans.
/// The single f0 returns eight bytes or the original explicit rejection code.
/// This does not load an arbitrary ELF or authenticate a model or checkpoint.
pub fn gaussian_pairwise_forecast(
    request: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(
        codex_hia_gaussian_pairwise_forecast,
        request,
        output,
        workspace,
    )
}
