//! Borrowed-buffer ABI for the admitted pure ledger validation module.

use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_ledger_validation(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

pub fn ledger_validation(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(codex_hia_ledger_validation, source, output, workspace)
}
