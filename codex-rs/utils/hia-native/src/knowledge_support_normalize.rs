//! Dedicated extents for complete HIA support normalization.
use std::error::Error;
use std::fmt;

const MAX_SOURCE_BYTES: usize = 12_800_064;
const MAX_OUTPUT_BYTES: usize = 400_064;
const MAX_WORKSPACE_BYTES: usize = 800_000;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum KnowledgeSupportNormalizeAbiError {
    InvalidExtent,
    InvalidRequest,
    InsufficientBuffer,
    InvalidResult(u64),
}

impl fmt::Display for KnowledgeSupportNormalizeAbiError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidExtent => formatter.write_str("support-normalization extent is invalid"),
            Self::InvalidRequest => formatter.write_str("support-normalization frame is invalid"),
            Self::InsufficientBuffer => {
                formatter.write_str("support-normalization output is short")
            }
            Self::InvalidResult(value) => {
                write!(
                    formatter,
                    "support-normalization returned invalid status {value}"
                )
            }
        }
    }
}

impl Error for KnowledgeSupportNormalizeAbiError {}

unsafe extern "C" {
    fn codex_hia_knowledge_support_normalize(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Normalize complete typed rows without retaining pointers or invoking callbacks.
pub fn knowledge_support_normalize(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, KnowledgeSupportNormalizeAbiError> {
    if source.len() > MAX_SOURCE_BYTES
        || output.len() > MAX_OUTPUT_BYTES
        || workspace.len() > MAX_WORKSPACE_BYTES
    {
        return Err(KnowledgeSupportNormalizeAbiError::InvalidExtent);
    }
    let source_len = u64::try_from(source.len())
        .map_err(|_| KnowledgeSupportNormalizeAbiError::InvalidExtent)?;
    let output_len = u64::try_from(output.len())
        .map_err(|_| KnowledgeSupportNormalizeAbiError::InvalidExtent)?;
    let workspace_len = u64::try_from(workspace.len())
        .map_err(|_| KnowledgeSupportNormalizeAbiError::InvalidExtent)?;
    // SAFETY: The three disjoint live borrows are retained for this fixed
    // synchronous symbol. Its preflight checks all typed extents before writes;
    // malformed input and short output preserve workspace and output in full.
    let value = unsafe {
        codex_hia_knowledge_support_normalize(
            source.as_ptr(),
            source_len,
            output.as_mut_ptr(),
            output_len,
            workspace.as_mut_ptr(),
            workspace_len,
        )
    };
    match value {
        0xffff_ffff => Err(KnowledgeSupportNormalizeAbiError::InvalidRequest),
        0xffff_fffe => Err(KnowledgeSupportNormalizeAbiError::InsufficientBuffer),
        value
            if value >= 64
                && value <= MAX_OUTPUT_BYTES as u64
                && value <= output_len
                && (value - 64) % 8 == 0 =>
        {
            u32::try_from(value)
                .map_err(|_| KnowledgeSupportNormalizeAbiError::InvalidResult(value))
        }
        value => Err(KnowledgeSupportNormalizeAbiError::InvalidResult(value)),
    }
}
