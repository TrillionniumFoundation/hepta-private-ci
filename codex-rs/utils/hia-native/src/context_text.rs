use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_context_text_framing(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
    fn codex_hia_utf8_stream(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Encodes one admitted Context text header through the bounded HIA ABI.
pub fn context_text_framing(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(codex_hia_context_text_framing, source, output, workspace)
}

/// Validates one complete Context item with the existing HIA UTF-8 module.
pub fn context_text_utf8(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(codex_hia_utf8_stream, source, output, workspace)
}
