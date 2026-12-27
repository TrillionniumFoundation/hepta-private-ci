//! Safe candidate adapter for mem.direct-bias-quarter.q24.v1.
//! The native port is a trusted host boundary, not an execution attestation.
//! This module does not open libraries, acquire authority, dispatch MEM or adopt parameters.

use crate::CellExecutionError;
use codex_hepta_types::Digest32;

pub const CELL_DIRECT_QUARTER_ABI_V1: &str = "hepta.hia.mem-direct-bias-quarter.q24.v1";
pub const CELL_DIRECT_QUARTER_BYTES_V1: usize = 128;
pub const CELL_DIRECT_QUARTER_SUCCESS_V1: u32 = 128;
const Q: i64 = 1 << 24;
const FRAME_DOMAIN: &[u8] = b"hepta.mem.direct-quarter.frame.v1\0";

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellDirectQuarterErrorV1 {
    InvalidLibrary,
    InvalidContext,
    InvalidFrame,
    InvalidParameter,
    InvalidBinding,
    NativeStatus(u32),
    NativeBuffers,
    NativeOutput,
}

impl std::fmt::Display for CellDirectQuarterErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for CellDirectQuarterErrorV1 {}

/// Original guarded native return. Each buffer includes a 16-byte prefix and suffix.
/// Input guards are 0xd3, output before is 0xa5, workspace is 32 bytes of 0xc7.
/// A known f0 return remains available even if subsequent guard checks fail.
/// Original bounded native return. The owner retains this before validation.
/// Port implementations preserve original failed returns/attempts as well.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellDirectQuarterNativeReturnV1 {
    pub status: u32,
    pub input_before: Vec<u8>,
    pub input_after: Vec<u8>,
    pub output_before: Vec<u8>,
    pub output_after: Vec<u8>,
    pub workspace_before: Vec<u8>,
    pub workspace_after: Vec<u8>,
}

/// Implementations invoke the selected f0 once and record attempts before dispatch.
/// They must validate actual disjoint input/output ranges and address bounds,
/// preserve the input and all output redzones, and use an empty workspace.
/// They must retain original buffers/status even when their transport fails.
/// Safe Rust cannot authenticate an arbitrary implementation of this trait.
pub trait CellDirectQuarterPortV1 {
    fn library_digest(&self) -> Digest32;
    fn invoke(
        &mut self,
        input: &[u8; CELL_DIRECT_QUARTER_BYTES_V1],
    ) -> Result<CellDirectQuarterNativeReturnV1, CellExecutionError>;
}

/// Validated wire selection. Context provenance is the original owner's duty.
/// Structural admission alone does not prove that theta came from a parameter owner.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellDirectQuarterRequestV1 {
    library_digest: Digest32,
    input: [u8; CELL_DIRECT_QUARTER_BYTES_V1],
}

impl CellDirectQuarterRequestV1 {
    pub fn new(
        library_digest: Digest32,
        context: Digest32,
        theta_q24: i64,
    ) -> Result<Self, CellDirectQuarterErrorV1> {
        if context.is_zero() {
            return Err(CellDirectQuarterErrorV1::InvalidContext);
        }
        let mut input = [0; CELL_DIRECT_QUARTER_BYTES_V1];
        input[..8].copy_from_slice(b"HPMDWI01");
        put(&mut input, 1, 1);
        put(&mut input, 2, theta_q24 as u64);
        input[32..64].copy_from_slice(context.as_array());
        let binding = frame_digest(&input);
        input[64..96].copy_from_slice(binding.as_array());
        Self::decode(library_digest, &input)
    }

    /// Cold material validation; it grants no dispatch or parameter authority.
    pub fn decode(library_digest: Digest32, raw: &[u8]) -> Result<Self, CellDirectQuarterErrorV1> {
        if library_digest.is_zero() {
            return Err(CellDirectQuarterErrorV1::InvalidLibrary);
        }
        if raw.len() != CELL_DIRECT_QUARTER_BYTES_V1 {
            return Err(CellDirectQuarterErrorV1::InvalidFrame);
        }
        let mut input = [0; CELL_DIRECT_QUARTER_BYTES_V1];
        input.copy_from_slice(raw);
        if &input[..8] != b"HPMDWI01"
            || word(&input, 1) != 1
            || [3, 12, 13, 14, 15]
                .into_iter()
                .any(|i| word(&input, i) != 0)
        {
            return Err(CellDirectQuarterErrorV1::InvalidFrame);
        }
        let theta = word(&input, 2) as i64;
        if !(-Q..=Q).contains(&theta) || theta % 4 != 0 {
            return Err(CellDirectQuarterErrorV1::InvalidParameter);
        }
        if input[32..64].iter().all(|x| *x == 0) {
            return Err(CellDirectQuarterErrorV1::InvalidContext);
        }
        let actual = frame_digest(&input);
        if actual.is_zero() || &input[64..96] != actual.as_array() {
            return Err(CellDirectQuarterErrorV1::InvalidBinding);
        }
        Ok(Self {
            library_digest,
            input,
        })
    }

    pub fn input(&self) -> &[u8; CELL_DIRECT_QUARTER_BYTES_V1] {
        &self.input
    }

    pub fn library_digest(&self) -> Digest32 {
        self.library_digest
    }

    pub fn theta_q24(&self) -> i64 {
        word(&self.input, 2) as i64
    }

    pub fn context(&self) -> Digest32 {
        let mut bytes = [0; 32];
        bytes.copy_from_slice(&self.input[32..64]);
        Digest32::from_array(bytes)
    }

    /// The owner fsyncs its intent/attempt BEFORE this method. This function does
    /// not retry and returns the unmodified reply for custody BEFORE validation.
    pub fn dispatch(
        &self,
        port: &mut impl CellDirectQuarterPortV1,
    ) -> Result<CellDirectQuarterNativeReturnV1, CellExecutionError> {
        if port.library_digest() != self.library_digest {
            return Err(CellExecutionError::ScopeMismatch);
        }
        port.invoke(&self.input)
    }

    /// Pure check of held original bytes; no native call, file write or repair.
    pub fn validate_return(
        &self,
        returned: &CellDirectQuarterNativeReturnV1,
    ) -> Result<CellDirectQuarterReceiptV1, CellDirectQuarterErrorV1> {
        let actual_output = checked_buffers(&self.input, returned)?;
        if returned.status != CELL_DIRECT_QUARTER_SUCCESS_V1 {
            if returned.output_after != returned.output_before {
                return Err(CellDirectQuarterErrorV1::NativeBuffers);
            }
            return Err(CellDirectQuarterErrorV1::NativeStatus(returned.status));
        }
        let mut expected = self.input;
        expected[..8].copy_from_slice(b"HPMDWO01");
        put(&mut expected, 3, (self.theta_q24() / 4) as u64);
        if actual_output != expected.as_slice() {
            return Err(CellDirectQuarterErrorV1::NativeOutput);
        }
        // Consume the checked actual output, never manufacture a native return.
        let actual_value = word(actual_output, 3) as i64;
        Ok(CellDirectQuarterReceiptV1 {
            request: self.clone(),
            returned: returned.clone(),
            value_q24: actual_value,
        })
    }
}

/// Numerical receipt only. Original parameter provenance and durable owner
/// pairing are checked by the independent MEM-credit profile.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellDirectQuarterReceiptV1 {
    request: CellDirectQuarterRequestV1,
    returned: CellDirectQuarterNativeReturnV1,
    value_q24: i64,
}

impl CellDirectQuarterReceiptV1 {
    pub fn request(&self) -> &CellDirectQuarterRequestV1 {
        &self.request
    }
    pub fn native_return(&self) -> &CellDirectQuarterNativeReturnV1 {
        &self.returned
    }
    pub fn value_q24(&self) -> i64 {
        self.value_q24
    }
}

fn checked_buffers<'a>(
    input: &[u8; CELL_DIRECT_QUARTER_BYTES_V1],
    returned: &'a CellDirectQuarterNativeReturnV1,
) -> Result<&'a [u8], CellDirectQuarterErrorV1> {
    let full = CELL_DIRECT_QUARTER_BYTES_V1 + 32;
    if returned.input_before.len() != full
        || returned.input_after.len() != full
        || returned.output_before.len() != full
        || returned.output_after.len() != full
        || returned.workspace_before.len() != 32
        || returned.workspace_after.len() != 32
    {
        return Err(CellDirectQuarterErrorV1::NativeBuffers);
    }
    let end = 16 + CELL_DIRECT_QUARTER_BYTES_V1;
    if &returned.input_before[16..end] != input.as_slice()
        || returned.input_before[..16]
            .iter()
            .chain(&returned.input_before[end..])
            .any(|x| *x != 0xd3)
        || returned.input_after != returned.input_before
        || returned.output_before.iter().any(|x| *x != 0xa5)
        || returned.output_after[..16] != returned.output_before[..16]
        || returned.output_after[end..] != returned.output_before[end..]
        || returned.workspace_before.iter().any(|x| *x != 0xc7)
        || returned.workspace_after != returned.workspace_before
    {
        return Err(CellDirectQuarterErrorV1::NativeBuffers);
    }
    Ok(&returned.output_after[16..end])
}

fn frame_digest(input: &[u8; CELL_DIRECT_QUARTER_BYTES_V1]) -> Digest32 {
    let mut bytes = Vec::with_capacity(FRAME_DOMAIN.len() + input.len());
    bytes.extend_from_slice(FRAME_DOMAIN);
    bytes.extend_from_slice(&input[..64]);
    bytes.extend_from_slice(&[0; 32]);
    bytes.extend_from_slice(&input[96..]);
    Digest32::of_bytes(&bytes)
}

// All private callers use a preceding exact fixed-size admission.
fn word(raw: &[u8], index: usize) -> u64 {
    let mut bytes = [0; 8];
    bytes.copy_from_slice(&raw[index * 8..index * 8 + 8]);
    u64::from_le_bytes(bytes)
}
fn put(raw: &mut [u8], index: usize, value: u64) {
    raw[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
}
