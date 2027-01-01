//! Private sequential transport for the Agentd Intuition parity HIA kernel.
//!
//! These are this crate's wire inputs, not replacement Agentd/canonical types.
//! The caller projects already-owned, validated typed values without business
//! comparisons or side effects. HIA alone decides parity. The raw state never
//! enters the public API and exists only inside one call below.
//!
//! Structural checks, echo and state monotonicity do not prove the semantics of
//! an arbitrarily forged, self-consistent native reply. The fixed admitted
//! symbol, original Rust oracle and owner qualification remain mandatory.

use std::error::Error;
use std::fmt;

use crate::NativeAbiError;

const PREFIX: usize = 320;
const STATE_BYTES: usize = 256;
const ID_BYTES: usize = 128;
const ROW_BYTES: usize = 144;
const PACKET_ROWS: usize = 64;
const MAX_INPUT: usize = PREFIX + PACKET_ROWS * ROW_BYTES;
const MAX_REPLY: usize = PREFIX + MAX_INPUT;
const GUARD_BYTES: usize = 17;
const GUARD: u8 = 0xa5;
const Q32_ONE: u64 = 1_u64 << 32;

#[derive(Clone, Copy)]
pub enum ParityCanonicalInput<'a> {
    ReadySelected {
        candidate_id: &'a [u8],
        probability_raw: u64,
    },
    ReadyAbstained,
    ReadySlowPath,
    OuterAbstained,
    OuterSlowPath,
}

#[derive(Clone, Copy)]
pub enum ParityAuthenticatedInput<'a> {
    Selected { candidate_id: &'a [u8] },
    Abstained,
    SlowPath,
}

/// Borrowed transport view of one original owned propensity row.
#[derive(Clone, Copy)]
pub struct ParityRowInput<'a> {
    pub candidate_id: &'a [u8],
    pub probability_raw: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ParityOutcome {
    Match,
    Mismatch,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ParityBoundaryError {
    InputView,
    Native(NativeAbiError),
    Reply(&'static str),
}

impl fmt::Display for ParityBoundaryError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InputView => formatter.write_str("parity transport input cannot be represented"),
            Self::Native(error) => write!(formatter, "parity native ABI: {error}"),
            Self::Reply(detail) => write!(formatter, "parity native reply: {detail}"),
        }
    }
}

impl Error for ParityBoundaryError {}

unsafe extern "C" {
    // Proposed new fixed symbol, using the existing build.py public-symbol rule.
    // It is not linked or admitted by this isolated draft.
    fn codex_hia_agentd_intuition_parity(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

fn invoke_packet(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    crate::borrowed::invoke(codex_hia_agentd_intuition_parity, source, output, workspace)
}

/// Compare one complete owned input slice through a fresh private HIA chain.
///
/// The row projector must only borrow the real row's ID bytes and raw Q32
/// value. It must not filter, reorder, normalize, compare or substitute rows.
/// A packet may serialize an ignored suffix before HIA short-circuits; no later
/// packet is requested after a terminal reply. There is no global row-count cap.
///
/// No input or result contains state, a resume handle or a caller-selected ABI.
pub fn agentd_intuition_parity<T>(
    canonical: ParityCanonicalInput<'_>,
    authenticated: ParityAuthenticatedInput<'_>,
    rows: &[T],
    row_view: for<'row> fn(&'row T) -> ParityRowInput<'row>,
) -> Result<ParityOutcome, ParityBoundaryError> {
    evaluate_with(canonical, authenticated, rows, row_view, invoke_packet)
}

struct Context {
    total: u64,
    target_length: u64,
    probability: u64,
    target_slot: [u8; ID_BYTES],
}

struct State {
    // Retain the exact checked native bytes, never reconstruct a continuation.
    bytes: [u8; STATE_BYTES],
    phase: u64,
    processed: u64,
    first: u64,
    reason: u64,
}

struct Reply {
    consumed: u64,
    state: State,
}

struct Buffers {
    source: [u8; MAX_INPUT],
    preimage: [u8; MAX_INPUT],
    output: [u8; MAX_REPLY + GUARD_BYTES],
}

impl Buffers {
    fn new() -> Self {
        Self {
            source: [0; MAX_INPUT],
            preimage: [0; MAX_INPUT],
            output: [GUARD; MAX_REPLY + GUARD_BYTES],
        }
    }

    fn exchange(
        &mut self,
        operation: u64,
        source_size: usize,
        context: &Context,
        invoke: &mut impl FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
    ) -> Result<Reply, ParityBoundaryError> {
        if !(PREFIX..=MAX_INPUT).contains(&source_size) {
            return Err(ParityBoundaryError::InputView);
        }
        let expected = PREFIX + source_size;
        let capacity = expected + GUARD_BYTES;
        self.preimage[..source_size].copy_from_slice(&self.source[..source_size]);
        self.output[..capacity].fill(GUARD);
        let result = invoke(
            &self.source[..source_size],
            &mut self.output[..capacity],
            &mut [],
        );
        if self.source[..source_size] != self.preimage[..source_size] {
            return Err(ParityBoundaryError::Reply("source changed"));
        }
        let written = match result {
            Ok(value) => usize::try_from(value)
                .map_err(|_| ParityBoundaryError::Reply("invalid written extent"))?,
            Err(error) => {
                if self.output[..capacity].iter().any(|byte| *byte != GUARD) {
                    return Err(ParityBoundaryError::Reply("output changed on ABI error"));
                }
                return Err(ParityBoundaryError::Native(error));
            }
        };
        if written != expected
            || self.output[expected..capacity]
                .iter()
                .any(|byte| *byte != GUARD)
            || self.output[PREFIX..expected] != self.preimage[..source_size]
        {
            return Err(ParityBoundaryError::Reply("extent, echo or tail differs"));
        }
        decode_reply(&self.output[..PREFIX], operation, context)
    }
}

fn word(bytes: &[u8], offset: usize) -> Result<u64, ParityBoundaryError> {
    let end = offset
        .checked_add(8)
        .ok_or(ParityBoundaryError::Reply("word offset overflow"))?;
    let raw = bytes
        .get(offset..end)
        .ok_or(ParityBoundaryError::Reply("word is missing"))?;
    Ok(u64::from_le_bytes(raw.try_into().map_err(|_| {
        ParityBoundaryError::Reply("word extent differs")
    })?))
}

fn put(bytes: &mut [u8], offset: usize, value: u64) -> Result<(), ParityBoundaryError> {
    let end = offset
        .checked_add(8)
        .ok_or(ParityBoundaryError::InputView)?;
    bytes
        .get_mut(offset..end)
        .ok_or(ParityBoundaryError::InputView)?
        .copy_from_slice(&value.to_le_bytes());
    Ok(())
}

fn put_id(bytes: &mut [u8], offset: usize, value: &[u8]) -> Result<u64, ParityBoundaryError> {
    if value.is_empty() || value.len() > ID_BYTES {
        return Err(ParityBoundaryError::InputView);
    }
    let end = offset
        .checked_add(value.len())
        .ok_or(ParityBoundaryError::InputView)?;
    bytes
        .get_mut(offset..end)
        .ok_or(ParityBoundaryError::InputView)?
        .copy_from_slice(value);
    u64::try_from(value.len()).map_err(|_| ParityBoundaryError::InputView)
}

fn begin(
    buffers: &mut Buffers,
    canonical: ParityCanonicalInput<'_>,
    authenticated: ParityAuthenticatedInput<'_>,
    total: u64,
) -> Result<Context, ParityBoundaryError> {
    buffers.source[..PREFIX].fill(0);
    put(&mut buffers.source, 0, 1)?;
    put(&mut buffers.source, 40, total)?;
    let (canonical_tag, target_length, probability) = match canonical {
        ParityCanonicalInput::ReadySelected {
            candidate_id,
            probability_raw,
        } => (
            0,
            put_id(&mut buffers.source, 64, candidate_id)?,
            probability_raw,
        ),
        ParityCanonicalInput::ReadyAbstained => (1, 0, 0),
        ParityCanonicalInput::ReadySlowPath => (2, 0, 0),
        ParityCanonicalInput::OuterAbstained => (3, 0, 0),
        ParityCanonicalInput::OuterSlowPath => (4, 0, 0),
    };
    let (authenticated_tag, authenticated_length) = match authenticated {
        ParityAuthenticatedInput::Selected { candidate_id } => {
            (0, put_id(&mut buffers.source, 192, candidate_id)?)
        }
        ParityAuthenticatedInput::Abstained => (1, 0),
        ParityAuthenticatedInput::SlowPath => (2, 0),
    };
    put(&mut buffers.source, 16, canonical_tag)?;
    put(&mut buffers.source, 24, authenticated_tag)?;
    put(&mut buffers.source, 32, probability)?;
    put(&mut buffers.source, 48, target_length)?;
    put(&mut buffers.source, 56, authenticated_length)?;
    let mut target_slot = [0; ID_BYTES];
    target_slot.copy_from_slice(&buffers.source[64..192]);
    Ok(Context {
        total,
        target_length,
        probability,
        target_slot,
    })
}

fn continuation(
    buffers: &mut Buffers,
    operation: u64,
    count: usize,
    state: &State,
) -> Result<(), ParityBoundaryError> {
    buffers.source[..PREFIX].fill(0);
    put(&mut buffers.source, 0, 1)?;
    put(&mut buffers.source, 8, operation)?;
    put(
        &mut buffers.source,
        16,
        u64::try_from(count).map_err(|_| ParityBoundaryError::InputView)?,
    )?;
    put(&mut buffers.source, 24, state.processed)?;
    buffers.source[64..PREFIX].copy_from_slice(&state.bytes);
    Ok(())
}

fn decode_reply(
    bytes: &[u8],
    operation: u64,
    context: &Context,
) -> Result<Reply, ParityBoundaryError> {
    if bytes.len() != PREFIX
        || word(bytes, 0)? != 1
        || word(bytes, 8)? != operation
        || word(bytes, 56)? != 0
        || word(bytes, 64)? != 1
        || bytes[128..192].iter().any(|byte| *byte != 0)
    {
        return Err(ParityBoundaryError::Reply(
            "header or reserved fields differ",
        ));
    }
    let phase = word(bytes, 72)?;
    let processed = word(bytes, 88)?;
    let first = word(bytes, 96)?;
    let reason = word(bytes, 120)?;
    if word(bytes, 16)? != phase
        || word(bytes, 32)? != processed
        || word(bytes, 40)? != first
        || word(bytes, 48)? != reason
        || word(bytes, 80)? != context.total
        || word(bytes, 104)? != context.target_length
        || word(bytes, 112)? != context.probability
        || bytes[192..PREFIX] != context.target_slot
        || processed > context.total
        || first > processed
    {
        return Err(ParityBoundaryError::Reply(
            "state reflection or immutable input differs",
        ));
    }
    let mut state_bytes = [0; STATE_BYTES];
    state_bytes.copy_from_slice(&bytes[64..PREFIX]);
    Ok(Reply {
        consumed: word(bytes, 24)?,
        state: State {
            bytes: state_bytes,
            phase,
            processed,
            first,
            reason,
        },
    })
}

fn pending(state: &State, context: &Context) -> Result<(), ParityBoundaryError> {
    if state.phase != 0
        || state.reason != 0
        || !(1..=ID_BYTES as u64).contains(&context.target_length)
        || !(1..=Q32_ONE).contains(&context.probability)
    {
        return Err(ParityBoundaryError::Reply("invalid pending state"));
    }
    Ok(())
}

fn begin_outcome(
    reply: &Reply,
    context: &Context,
) -> Result<Option<ParityOutcome>, ParityBoundaryError> {
    if reply.consumed != 0 || reply.state.processed != 0 || reply.state.first != 0 {
        return Err(ParityBoundaryError::Reply("BEGIN advanced the row stream"));
    }
    match (reply.state.phase, reply.state.reason) {
        (0, 0) => {
            pending(&reply.state, context)?;
            Ok(None)
        }
        (1, 1) => Ok(Some(ParityOutcome::Match)),
        (2, 2..=4) => Ok(Some(ParityOutcome::Mismatch)),
        _ => Err(ParityBoundaryError::Reply("invalid BEGIN transition")),
    }
}

fn feed_outcome(
    previous: &State,
    reply: &Reply,
    count: usize,
    context: &Context,
) -> Result<Option<ParityOutcome>, ParityBoundaryError> {
    pending(previous, context)?;
    let count = u64::try_from(count).map_err(|_| ParityBoundaryError::InputView)?;
    let expected_processed = previous
        .processed
        .checked_add(reply.consumed)
        .ok_or(ParityBoundaryError::Reply("processed overflow"))?;
    if reply.consumed == 0
        || reply.consumed > count
        || reply.state.processed != expected_processed
        || (previous.first != 0 && reply.state.first != previous.first)
        || (previous.first == 0
            && reply.state.first != 0
            && reply.state.first <= previous.processed)
    {
        return Err(ParityBoundaryError::Reply(
            "invalid FEED progression or first reset",
        ));
    }
    match (reply.state.phase, reply.state.reason) {
        (0, 0) if reply.consumed == count => {
            pending(&reply.state, context)?;
            Ok(None)
        }
        (2, 5) if previous.first == 0 && reply.state.first == reply.state.processed => {
            Ok(Some(ParityOutcome::Mismatch))
        }
        (2, 6) if reply.state.first != 0 && reply.state.first < reply.state.processed => {
            Ok(Some(ParityOutcome::Mismatch))
        }
        _ => Err(ParityBoundaryError::Reply("invalid FEED transition")),
    }
}

fn finish_outcome(
    previous: &State,
    reply: &Reply,
    context: &Context,
) -> Result<ParityOutcome, ParityBoundaryError> {
    pending(previous, context)?;
    if previous.processed != context.total
        || reply.consumed != 0
        || reply.state.processed != previous.processed
        || reply.state.first != previous.first
    {
        return Err(ParityBoundaryError::Reply("invalid FINISH progression"));
    }
    match (reply.state.phase, reply.state.reason) {
        (1, 7) if reply.state.first != 0 => Ok(ParityOutcome::Match),
        (2, 8) if reply.state.first == 0 => Ok(ParityOutcome::Mismatch),
        _ => Err(ParityBoundaryError::Reply("invalid FINISH transition")),
    }
}

fn evaluate_with<T>(
    canonical: ParityCanonicalInput<'_>,
    authenticated: ParityAuthenticatedInput<'_>,
    rows: &[T],
    row_view: for<'row> fn(&'row T) -> ParityRowInput<'row>,
    mut invoke: impl FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<ParityOutcome, ParityBoundaryError> {
    let total = u64::try_from(rows.len()).map_err(|_| ParityBoundaryError::InputView)?;
    let mut buffers = Buffers::new();
    let context = begin(&mut buffers, canonical, authenticated, total)?;
    let reply = buffers.exchange(0, PREFIX, &context, &mut invoke)?;
    if let Some(outcome) = begin_outcome(&reply, &context)? {
        return Ok(outcome);
    }
    let mut state = reply.state;
    let mut position = 0_usize;
    while position < rows.len() {
        let count = (rows.len() - position).min(PACKET_ROWS);
        continuation(&mut buffers, 1, count, &state)?;
        let source_size = PREFIX + count * ROW_BYTES;
        buffers.source[PREFIX..source_size].fill(0);
        for (index, row) in rows[position..position + count].iter().enumerate() {
            let row = row_view(row);
            let offset = PREFIX + index * ROW_BYTES;
            let length = put_id(&mut buffers.source, offset + 16, row.candidate_id)?;
            put(&mut buffers.source, offset, length)?;
            put(&mut buffers.source, offset + 8, row.probability_raw)?;
        }
        let reply = buffers.exchange(1, source_size, &context, &mut invoke)?;
        let outcome = feed_outcome(&state, &reply, count, &context)?;
        // The response is accepted as a whole before private state advances.
        position = usize::try_from(reply.state.processed)
            .map_err(|_| ParityBoundaryError::Reply("processed cannot index the owned slice"))?;
        state = reply.state;
        if let Some(outcome) = outcome {
            return Ok(outcome);
        }
    }
    continuation(&mut buffers, 2, 0, &state)?;
    let reply = buffers.exchange(2, PREFIX, &context, &mut invoke)?;
    finish_outcome(&state, &reply, &context)
}

#[cfg(test)]
#[path = "agentd_intuition_parity_tests.rs"]
mod tests;
