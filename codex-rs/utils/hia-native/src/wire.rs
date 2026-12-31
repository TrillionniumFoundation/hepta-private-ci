use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_wire_negotiation(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_capacity: u64,
        workspace: *mut u8,
        workspace_capacity: u64,
    ) -> u64;
}

/// Executes the admitted wire negotiation frame without retaining any buffer.
///
/// Domain errors are returned inside the reply frame. ABI rejection, buffer
/// limits and invalid native return values remain explicit errors here.
pub fn wire_negotiation(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(codex_hia_wire_negotiation, source, output, workspace)
}
