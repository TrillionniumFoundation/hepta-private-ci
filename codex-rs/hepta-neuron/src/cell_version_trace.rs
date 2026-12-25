//! Safe candidate adapter for the unchanged eight-slot HIA trace ABI.
//! Structural state validity is not evidence of a zero-birth history or a gradient.
//! A durable owner must retain the actual predecessor chain and declared dynamics.

use crate::CellExecutionError;
use codex_hepta_types::Digest32;

pub const CELL_VERSION_TRACE_BYTES_V1: usize = 832;
pub const CELL_VERSION_TRACE_STATE_BYTES_V1: usize = 576;
pub const CELL_VERSION_TRACE_SUCCESS_V1: u32 = 832;
const Q: i64 = 1 << 24;
const STATE_DOMAIN: &[u8] = b"hepta.learn.version_trace.q24.state.v1\0";
const FRAME_DOMAIN: &[u8] = b"hepta.learn.version_trace.q24.frame.v1\0";

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellVersionTraceErrorV1 {
    InvalidLibrary,
    InvalidFrame,
    InvalidBinding,
    InvalidState,
    InvalidTransition,
    CounterLimit,
    CapacityFull,
    NativeStatus(u32),
    NativeBuffers,
    NativeOutput,
}
impl std::fmt::Display for CellVersionTraceErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for CellVersionTraceErrorV1 {}

/// Six original full buffers include 16-byte guards. Input D3, output A5,
/// workspace C7 match the original qualified host transport convention.
/// A known f0 return stays available even if a later guard check fails.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellVersionTraceNativeReturnV1 {
    pub status: u32,
    pub input_before: Vec<u8>,
    pub input_after: Vec<u8>,
    pub output_before: Vec<u8>,
    pub output_after: Vec<u8>,
    pub workspace_before: Vec<u8>,
    pub workspace_after: Vec<u8>,
}

/// Invoke the pinned application f0 exactly once, with three disjoint valid
/// buffers and empty workspace. Check input/redzones and retain all original
/// attempts/returns before exposing success or transport failure.
/// This trusted-host contract is not attestation of an arbitrary implementation.
pub trait CellVersionTracePortV1 {
    fn library_digest(&self) -> Digest32;
    fn invoke(
        &mut self,
        input: &[u8; CELL_VERSION_TRACE_BYTES_V1],
    ) -> Result<CellVersionTraceNativeReturnV1, CellExecutionError>;
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellVersionTraceOperationV1 {
    Birth,
    Advance { b_q24: i64 },
    Read { g_q24: i64 },
}

#[path = "cell_version_trace_state.rs"]
mod state;
pub use state::CellVersionTraceStateV1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellVersionTraceRequestV1 {
    library_digest: Digest32,
    input: [u8; CELL_VERSION_TRACE_BYTES_V1],
}
impl CellVersionTraceRequestV1 {
    pub fn new(
        library_digest: Digest32,
        context: Digest32,
        command_source: Digest32,
        source: &CellVersionTraceStateV1,
        operation: CellVersionTraceOperationV1,
    ) -> Result<Self, CellVersionTraceErrorV1> {
        let mut input = [0; CELL_VERSION_TRACE_BYTES_V1];
        input[..8].copy_from_slice(b"HPLVTI01");
        for (i, value) in [1, 1, 8, 1, 1, 24, 1].into_iter().enumerate() {
            put(&mut input, i + 1, value);
        }
        input[96..128].copy_from_slice(context.as_array());
        input[128..160].copy_from_slice(source.state_digest().as_array());
        input[160..192].copy_from_slice(command_source.as_array());
        let (opcode, b, g) = match operation {
            CellVersionTraceOperationV1::Birth => (1, 0, 0),
            CellVersionTraceOperationV1::Advance { b_q24 } => (2, b_q24, 0),
            CellVersionTraceOperationV1::Read { g_q24 } => (3, 0, g_q24),
        };
        put(&mut input, 24, opcode);
        put(&mut input, 25, source.revision());
        put(
            &mut input,
            26,
            source.current_version() + u64::from(opcode == 1),
        );
        put(&mut input, 28, b as u64);
        put(&mut input, 29, g as u64);
        input[256..].copy_from_slice(source.as_bytes());
        let binding = frame_digest(&input);
        input[64..96].copy_from_slice(binding.as_array());
        Self::decode(library_digest, &input)
    }

    /// Cold full-input admission. It does not prove a zero-birth native history.
    pub fn decode(library_digest: Digest32, raw: &[u8]) -> Result<Self, CellVersionTraceErrorV1> {
        if library_digest.is_zero() {
            return Err(CellVersionTraceErrorV1::InvalidLibrary);
        }
        if raw.len() != CELL_VERSION_TRACE_BYTES_V1 {
            return Err(CellVersionTraceErrorV1::InvalidFrame);
        }
        let mut input = [0; CELL_VERSION_TRACE_BYTES_V1];
        input.copy_from_slice(raw);
        if &input[..8] != b"HPLVTI01"
            || [1, 1, 8, 1, 1, 24, 1]
                .into_iter()
                .enumerate()
                .any(|(i, value)| word(&input, i + 1) != value)
            || [64, 96, 128, 160]
                .into_iter()
                .any(|offset| input[offset..offset + 32].iter().all(|x| *x == 0))
            || [27, 30, 31].into_iter().any(|i| word(&input, i) != 0)
        {
            return Err(CellVersionTraceErrorV1::InvalidFrame);
        }
        let source = CellVersionTraceStateV1::decode(&input[256..])?;
        if &input[128..160] != source.state_digest().as_array()
            || &input[64..96] != frame_digest(&input).as_array()
        {
            return Err(CellVersionTraceErrorV1::InvalidBinding);
        }
        validate_transition(&input, &source)?;
        Ok(Self {
            library_digest,
            input,
        })
    }

    pub fn input(&self) -> &[u8; CELL_VERSION_TRACE_BYTES_V1] {
        &self.input
    }
    pub fn library_digest(&self) -> Digest32 {
        self.library_digest
    }
    pub fn context(&self) -> Digest32 {
        digest_at(&self.input, 96)
    }
    pub fn command_source(&self) -> Digest32 {
        digest_at(&self.input, 160)
    }
    pub fn source_state(&self) -> CellVersionTraceStateV1 {
        let mut bytes = [0; CELL_VERSION_TRACE_STATE_BYTES_V1];
        bytes.copy_from_slice(&self.input[256..]);
        CellVersionTraceStateV1 { bytes }
    }

    /// Intent/attempt must already be durable. No retry and no return rewriting.
    pub fn dispatch(
        &self,
        port: &mut impl CellVersionTracePortV1,
    ) -> Result<CellVersionTraceNativeReturnV1, CellExecutionError> {
        if port.library_digest() != self.library_digest {
            return Err(CellExecutionError::ScopeMismatch);
        }
        port.invoke(&self.input)
    }

    /// Retain the complete original reply before this pure validation.
    pub fn validate_return(
        &self,
        returned: &CellVersionTraceNativeReturnV1,
    ) -> Result<CellVersionTraceReceiptV1, CellVersionTraceErrorV1> {
        let actual_output = checked_buffers(&self.input, returned)?;
        if returned.status != CELL_VERSION_TRACE_SUCCESS_V1 {
            if returned.output_after != returned.output_before {
                return Err(CellVersionTraceErrorV1::NativeBuffers);
            }
            return Err(CellVersionTraceErrorV1::NativeStatus(returned.status));
        }
        if actual_output != self.expected_output().as_slice() {
            return Err(CellVersionTraceErrorV1::NativeOutput);
        }
        let state_after = CellVersionTraceStateV1::decode(&actual_output[192..768])?;
        let credits_q24 = std::array::from_fn(|j| word(actual_output, 96 + j) as i64);
        Ok(CellVersionTraceReceiptV1 {
            request: self.clone(),
            returned: returned.clone(),
            state_after,
            credits_q24,
        })
    }

    fn expected_output(&self) -> [u8; CELL_VERSION_TRACE_BYTES_V1] {
        let mut state = self.source_state().words();
        let (t, revision, v) = (state[3], state[4], state[5]);
        let op = word(&self.input, 24);
        if op == 1 {
            for j in (1..8).rev() {
                for k in 0..8 {
                    state[8 + 8 * j + k] = state[8 + 8 * (j - 1) + k];
                }
            }
            state[8..16].copy_from_slice(&[v + 1, t, u64::MAX, 0, 0, 0, 1, 0]);
            if v != 0 {
                state[18] = t;
                state[19] = 0;
                state[22] = 2;
            }
            state[4..8].copy_from_slice(&[revision + 1, v + 1, v, v]);
        } else if op == 2 {
            let b = word(&self.input, 28) as i64;
            state[3] += 1;
            state[4] += 1;
            for j in 0..v as usize {
                let base = 8 + 8 * j;
                let e = state[base + 5] as i64;
                let n = 3 * i128::from(e) + if j == 0 { 4 * i128::from(b) } else { 0 };
                state[base + 5] = rne(n, 4) as u64;
                if j == 0 {
                    state[base + 4] += 1;
                } else {
                    state[base + 3] += 1;
                }
            }
        }
        let mut output = [0; CELL_VERSION_TRACE_BYTES_V1];
        output[..192].copy_from_slice(&self.input[..192]);
        output[..8].copy_from_slice(b"HPLVTO01");
        for (i, value) in state.into_iter().enumerate() {
            put(&mut output, 24 + i, value);
        }
        if op == 3 {
            let g = word(&self.input, 29) as i64;
            for j in 0..8 {
                let e = word(&self.input, 45 + 8 * j) as i64;
                put(
                    &mut output,
                    96 + j,
                    rne(i128::from(e) * i128::from(g), i128::from(Q)) as u64,
                );
            }
        }
        output
    }
}

/// Checked actual bytes/numbers, not provenance, derivative or parameter authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellVersionTraceReceiptV1 {
    request: CellVersionTraceRequestV1,
    returned: CellVersionTraceNativeReturnV1,
    state_after: CellVersionTraceStateV1,
    credits_q24: [i64; 8],
}
impl CellVersionTraceReceiptV1 {
    pub fn request(&self) -> &CellVersionTraceRequestV1 {
        &self.request
    }
    pub fn native_return(&self) -> &CellVersionTraceNativeReturnV1 {
        &self.returned
    }
    pub fn state_after(&self) -> &CellVersionTraceStateV1 {
        &self.state_after
    }
    pub fn credits_q24(&self) -> &[i64; 8] {
        &self.credits_q24
    }
}

fn validate_transition(
    input: &[u8; CELL_VERSION_TRACE_BYTES_V1],
    source: &CellVersionTraceStateV1,
) -> Result<(), CellVersionTraceErrorV1> {
    let (op, expected, target) = (word(input, 24), word(input, 25), word(input, 26));
    let (b, g) = (word(input, 28) as i64, word(input, 29) as i64);
    if !(1..=3).contains(&op)
        || target > 9
        || !(-Q / 4..=Q / 4).contains(&b)
        || !(-Q..=Q).contains(&g)
    {
        return Err(CellVersionTraceErrorV1::InvalidFrame);
    }
    let (t, revision, v) = (source.tick(), source.revision(), source.current_version());
    let count = word(source.as_bytes(), 12);
    if expected != revision
        || target != v + u64::from(op == 1)
        || (op == 1 && (b != 0 || g != 0))
        || (op == 2 && g != 0)
        || (op == 3 && b != 0)
        || (v == 0 && op != 1)
        || (op == 1 && v != 0 && count == 0)
    {
        return Err(CellVersionTraceErrorV1::InvalidTransition);
    }
    // Original kernel precedence: counter refusal before capacity refusal.
    if (op != 3 && revision >= 136) || (op == 2 && (count >= 16 || t >= 128)) {
        return Err(CellVersionTraceErrorV1::CounterLimit);
    }
    if op == 1 && v == 8 {
        return Err(CellVersionTraceErrorV1::CapacityFull);
    }
    Ok(())
}

fn checked_buffers<'a>(
    input: &[u8; CELL_VERSION_TRACE_BYTES_V1],
    returned: &'a CellVersionTraceNativeReturnV1,
) -> Result<&'a [u8], CellVersionTraceErrorV1> {
    let full = CELL_VERSION_TRACE_BYTES_V1 + 32;
    if returned.input_before.len() != full
        || returned.input_after.len() != full
        || returned.output_before.len() != full
        || returned.output_after.len() != full
        || returned.workspace_before.len() != 32
        || returned.workspace_after.len() != 32
    {
        return Err(CellVersionTraceErrorV1::NativeBuffers);
    }
    let end = 16 + CELL_VERSION_TRACE_BYTES_V1;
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
        return Err(CellVersionTraceErrorV1::NativeBuffers);
    }
    Ok(&returned.output_after[16..end])
}

// Admission proves |n| < 2^49 and d in {4,Q}; no i128-min negation or
// zero denominator; final signed value fits i64.
fn rne(n: i128, d: i128) -> i64 {
    let magnitude = n.abs();
    let quotient = magnitude / d;
    let remainder = magnitude % d;
    let up = 2 * remainder > d || (2 * remainder == d && quotient % 2 != 0);
    let rounded = quotient + i128::from(up);
    (if n < 0 { -rounded } else { rounded }) as i64
}
fn digest(domain: &[u8], payload: &[u8]) -> Digest32 {
    let mut bytes = Vec::with_capacity(domain.len() + payload.len());
    bytes.extend_from_slice(domain);
    bytes.extend_from_slice(payload);
    Digest32::of_bytes(&bytes)
}
fn frame_digest(input: &[u8; CELL_VERSION_TRACE_BYTES_V1]) -> Digest32 {
    let mut raw = *input;
    raw[64..96].fill(0);
    digest(FRAME_DOMAIN, &raw)
}
fn digest_at(raw: &[u8], offset: usize) -> Digest32 {
    let mut bytes = [0; 32];
    bytes.copy_from_slice(&raw[offset..offset + 32]);
    Digest32::from_array(bytes)
}
fn word(raw: &[u8], index: usize) -> u64 {
    let mut bytes = [0; 8];
    bytes.copy_from_slice(&raw[index * 8..index * 8 + 8]);
    u64::from_le_bytes(bytes)
}
fn put(raw: &mut [u8], index: usize, value: u64) {
    raw[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
}
