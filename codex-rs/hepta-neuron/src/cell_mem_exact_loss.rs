//! Exact change in a fixed direct-quarter squared-loss sum.
//! Safe decoding is structural; only the actual owner can select the use set.
use crate::CellExecutionError;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

#[path = "cell_mem_exact_loss_math.rs"]
mod arithmetic;

pub const CELL_MEM_EXACT_LOSS_ABI_V1: &str = "hepta.hia.mem-direct-quarter.exact-loss.v1";
pub const CELL_MEM_EXACT_LOSS_BYTES_V1: usize = 192;
pub const CELL_MEM_EXACT_LOSS_SUCCESS_V1: u32 = 192;
const FRAME_DOMAIN: &[u8] = b"hepta.mem.direct-quarter.exact-loss.frame.v1\0";

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellMemExactLossErrorV1 {
    Domain,
    Overflow,
    InvalidLibrary,
    InvalidContext,
    InvalidFrame,
    InvalidBinding,
    NativeStatus(u32),
    NativeBuffers,
    NativeOutput,
}
impl std::fmt::Display for CellMemExactLossErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for CellMemExactLossErrorV1 {}

/// Original six guarded buffers. Keep failed returns before validation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemExactLossNativeReturnV1 {
    pub status: u32,
    pub input_before: Vec<u8>,
    pub input_after: Vec<u8>,
    pub output_before: Vec<u8>,
    pub output_after: Vec<u8>,
    pub workspace_before: Vec<u8>,
    pub workspace_after: Vec<u8>,
}

/// Trusted host port: persist one BEGIN before one f0, never retry unknown.
/// Actual buffers must be disjoint, range checked, and have 16-byte redzones.
/// The workspace has zero logical length. A trait is not execution attestation.
pub trait CellMemExactLossPortV1 {
    fn library_digest(&self) -> Digest32;
    fn invoke(
        &mut self,
        input: &[u8; CELL_MEM_EXACT_LOSS_BYTES_V1],
    ) -> Result<CellMemExactLossNativeReturnV1, CellExecutionError>;
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemExactLossRequestV1 {
    library: Digest32,
    input: [u8; CELL_MEM_EXACT_LOSS_BYTES_V1],
}
impl CellMemExactLossRequestV1 {
    /// Structural constructor. It does not authenticate parent, targets or N.
    pub fn new(
        library: Digest32,
        context: Digest32,
        n: u64,
        before_bias_q24: i64,
        after_bias_q24: i64,
        target_sum_q24: i128,
    ) -> Result<Self, CellMemExactLossErrorV1> {
        arithmetic::delta(n, before_bias_q24, after_bias_q24, target_sum_q24)?;
        let sum = i64::try_from(target_sum_q24).map_err(|_| CellMemExactLossErrorV1::Overflow)?;
        let mut input = [0; CELL_MEM_EXACT_LOSS_BYTES_V1];
        input[..8].copy_from_slice(b"HPMCLI01");
        put(&mut input, 1, 1);
        put(&mut input, 2, n);
        put(&mut input, 3, before_bias_q24 as u64);
        put(&mut input, 4, after_bias_q24 as u64);
        put(&mut input, 5, sum as u64);
        input[48..80].copy_from_slice(context.as_array());
        let binding = frame_digest(&input);
        input[80..112].copy_from_slice(binding.as_array());
        Self::decode(library, &input)
    }

    /// Cold check of actual retained input; no dispatch or write.
    pub fn decode(library: Digest32, raw: &[u8]) -> Result<Self, CellMemExactLossErrorV1> {
        if library.is_zero() {
            return Err(CellMemExactLossErrorV1::InvalidLibrary);
        }
        if raw.len() != CELL_MEM_EXACT_LOSS_BYTES_V1 {
            return Err(CellMemExactLossErrorV1::InvalidFrame);
        }
        let mut input = [0; CELL_MEM_EXACT_LOSS_BYTES_V1];
        input.copy_from_slice(raw);
        if &input[..8] != b"HPMCLI01"
            || word(&input, 1) != 1
            || (14..24).any(|index| word(&input, index) != 0)
        {
            return Err(CellMemExactLossErrorV1::InvalidFrame);
        }
        arithmetic::delta(
            word(&input, 2),
            word(&input, 3) as i64,
            word(&input, 4) as i64,
            i128::from(word(&input, 5) as i64),
        )?;
        if input[48..80].iter().all(|byte| *byte == 0) {
            return Err(CellMemExactLossErrorV1::InvalidContext);
        }
        let digest = frame_digest(&input);
        if digest.is_zero() || &input[80..112] != digest.as_array() {
            return Err(CellMemExactLossErrorV1::InvalidBinding);
        }
        Ok(Self { library, input })
    }

    pub fn input(&self) -> &[u8; CELL_MEM_EXACT_LOSS_BYTES_V1] {
        &self.input
    }
    pub fn library_digest(&self) -> Digest32 {
        self.library
    }
    pub fn context(&self) -> Digest32 {
        let mut bytes = [0; 32];
        bytes.copy_from_slice(&self.input[48..80]);
        Digest32::from_array(bytes)
    }

    /// The caller must reserve and persist its attempt before this single call.
    pub fn dispatch(
        &self,
        port: &mut impl CellMemExactLossPortV1,
    ) -> Result<CellMemExactLossNativeReturnV1, CellExecutionError> {
        if port.library_digest() != self.library {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        port.invoke(&self.input)
    }

    /// Validate held original buffers, then consume the actual output word.
    pub fn validate_return(
        &self,
        raw: &CellMemExactLossNativeReturnV1,
    ) -> Result<CellMemExactLossReceiptV1, CellMemExactLossErrorV1> {
        let output = checked_buffers(&self.input, raw)?;
        if raw.status != CELL_MEM_EXACT_LOSS_SUCCESS_V1 {
            if raw.output_after != raw.output_before {
                return Err(CellMemExactLossErrorV1::NativeBuffers);
            }
            return Err(CellMemExactLossErrorV1::NativeStatus(raw.status));
        }
        let delta = arithmetic::delta(
            word(&self.input, 2),
            word(&self.input, 3) as i64,
            word(&self.input, 4) as i64,
            i128::from(word(&self.input, 5) as i64),
        )?;
        let mut expected = self.input;
        expected[..8].copy_from_slice(b"HPMCLO01");
        put(&mut expected, 14, delta as u64);
        put(&mut expected, 15, arithmetic::relation(delta));
        if output != expected.as_slice() {
            return Err(CellMemExactLossErrorV1::NativeOutput);
        }
        Ok(CellMemExactLossReceiptV1 {
            request: self.clone(),
            returned: raw.clone(),
            numerator_q48: word(output, 14) as i64,
        })
    }
}

/// Conditional numerical result only; no Selection/CURRENT/NDU authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemExactLossReceiptV1 {
    request: CellMemExactLossRequestV1,
    returned: CellMemExactLossNativeReturnV1,
    numerator_q48: i64,
}
impl CellMemExactLossReceiptV1 {
    pub fn request(&self) -> &CellMemExactLossRequestV1 {
        &self.request
    }
    pub fn native_return(&self) -> &CellMemExactLossNativeReturnV1 {
        &self.returned
    }
    pub fn numerator_q48(&self) -> i64 {
        self.numerator_q48
    }
    pub fn decreased_on_exact_set(&self) -> bool {
        self.numerator_q48 < 0
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

fn checked_buffers<'a>(
    input: &[u8; CELL_MEM_EXACT_LOSS_BYTES_V1],
    raw: &'a CellMemExactLossNativeReturnV1,
) -> Result<&'a [u8], CellMemExactLossErrorV1> {
    let full = CELL_MEM_EXACT_LOSS_BYTES_V1 + 32;
    if raw.input_before.len() != full
        || raw.input_after.len() != full
        || raw.output_before.len() != full
        || raw.output_after.len() != full
        || raw.workspace_before.len() != 32
        || raw.workspace_after.len() != 32
    {
        return Err(CellMemExactLossErrorV1::NativeBuffers);
    }
    let end = 16 + CELL_MEM_EXACT_LOSS_BYTES_V1;
    if &raw.input_before[16..end] != input.as_slice()
        || raw.input_before[..16]
            .iter()
            .chain(&raw.input_before[end..])
            .any(|b| *b != 0xd3)
        || raw.input_after != raw.input_before
        || raw.output_before.iter().any(|b| *b != 0xa5)
        || raw.output_after[..16] != raw.output_before[..16]
        || raw.output_after[end..] != raw.output_before[end..]
        || raw.workspace_before.iter().any(|b| *b != 0xc7)
        || raw.workspace_after != raw.workspace_before
    {
        return Err(CellMemExactLossErrorV1::NativeBuffers);
    }
    Ok(&raw.output_after[16..end])
}

fn frame_digest(input: &[u8; CELL_MEM_EXACT_LOSS_BYTES_V1]) -> Digest32 {
    let mut bytes = Vec::with_capacity(FRAME_DOMAIN.len() + input.len());
    bytes.extend_from_slice(FRAME_DOMAIN);
    bytes.extend_from_slice(&input[..80]);
    bytes.extend_from_slice(&[0; 32]);
    bytes.extend_from_slice(&input[112..]);
    Digest32::of_bytes(&bytes)
}
fn word(raw: &[u8], index: usize) -> u64 {
    let mut value = [0; 8];
    value.copy_from_slice(&raw[index * 8..index * 8 + 8]);
    u64::from_le_bytes(value)
}
fn put(raw: &mut [u8], index: usize, value: u64) {
    raw[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
}
