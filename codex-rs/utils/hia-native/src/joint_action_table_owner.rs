use crate::NativeAbiError;
use crate::borrowed;

unsafe extern "C" {
    fn codex_hia_joint_action_table_owner(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

pub fn joint_action_table_owner(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(
        codex_hia_joint_action_table_owner,
        source,
        output,
        workspace,
    )
}
