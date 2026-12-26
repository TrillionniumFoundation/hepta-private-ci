use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_learning_ledger_envelope(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Calls the locked persistent-byte codec over nonoverlapping borrowed buffers.
pub fn learning_ledger_envelope(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(
        codex_hia_learning_ledger_envelope,
        source,
        output,
        workspace,
    )
}
