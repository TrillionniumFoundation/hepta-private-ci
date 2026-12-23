//! Complete lookup over an immutable admitted key index.
//!
//! `output` is explicitly input/output: a bounded request prefix followed by a
//! disjoint reply. The kernel must preserve the request and the source index.

use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_tabular_grid_lookup(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

pub fn tabular_grid_lookup(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(codex_hia_tabular_grid_lookup, source, output, workspace)
}
