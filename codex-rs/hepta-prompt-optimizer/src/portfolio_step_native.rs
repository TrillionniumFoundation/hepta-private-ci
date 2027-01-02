//! One numeric portfolio transition; the caller retains identities and graph ownership.

use codex_hepta_types::FixedQ32;
use codex_utils_hia_native::NativeAbiError;

use crate::CandidateDisposition;
use crate::Error;
use crate::PromptCandidate;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) struct State {
    pub remaining: u64,
    pub count: usize,
    pub total_gain: FixedQ32,
    pub marginal_excluded_gain: FixedQ32,
}

pub(super) struct Request<'a> {
    pub state: State,
    pub candidate: &'a PromptCandidate,
    pub maximum_selected: usize,
    pub budget: u64,
    pub conflict: bool,
    pub substitute: bool,
}

#[derive(Debug, Eq, PartialEq)]
pub(super) struct Decision {
    pub disposition: CandidateDisposition,
    pub state: State,
}

type NativeInvoker = fn(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>;

pub(super) fn decide(request: Request<'_>) -> Result<Decision, Error> {
    decide_with(request, codex_utils_hia_native::prompt_portfolio_step)
}

fn decide_with(request: Request<'_>, invoke: NativeInvoker) -> Result<Decision, Error> {
    let state = request.state;
    let words = [
        1,
        state.remaining,
        u64::try_from(state.count).map_err(|_| Error::NativeBoundary)?,
        u64::try_from(request.maximum_selected).map_err(|_| Error::NativeBoundary)?,
        u64::from_le_bytes(state.total_gain.raw().to_le_bytes()),
        u64::from_le_bytes(state.marginal_excluded_gain.raw().to_le_bytes()),
        u64::from_le_bytes(request.candidate.expected_gain.raw().to_le_bytes()),
        request.candidate.cost,
        u64::from(request.candidate.admitted),
        u64::from(request.candidate.legal),
        u64::from(request.conflict),
        u64::from(request.substitute),
        request.budget,
    ];
    let mut source = [0_u8; 104];
    for (slot, word) in source.chunks_exact_mut(/*chunk_size*/ 8).zip(words) {
        slot.copy_from_slice(&word.to_le_bytes());
    }
    let mut output = [0_u8; 152];
    let written = invoke(&source, &mut output, &mut []).map_err(|_| Error::NativeBoundary)?;
    if written != 152 || output[48..] != source {
        return Err(Error::NativeBoundary);
    }
    let mut reply = [0_u64; 6];
    for (word, bytes) in reply
        .iter_mut()
        .zip(output[..48].chunks_exact(/*chunk_size*/ 8))
    {
        *word = u64::from_le_bytes(bytes.try_into().map_err(|_| Error::NativeBoundary)?);
    }
    let next = State {
        remaining: reply[2],
        count: usize::try_from(reply[3]).map_err(|_| Error::NativeBoundary)?,
        total_gain: FixedQ32::from_raw(i64::from_le_bytes(reply[4].to_le_bytes())),
        marginal_excluded_gain: FixedQ32::from_raw(i64::from_le_bytes(reply[5].to_le_bytes())),
    };
    let disposition = match (reply[0], reply[1]) {
        (0, 0) => CandidateDisposition::Selected,
        (0, 1) => CandidateDisposition::NotAdmitted,
        (0, 2) => CandidateDisposition::Illegal,
        (0, 3) => CandidateDisposition::NonPositiveGain,
        (0, 4) => CandidateDisposition::OverBudget,
        (0, 5) => CandidateDisposition::SelectionLimit,
        (0, 6) => CandidateDisposition::GraphConflict,
        (0, 7) => CandidateDisposition::GraphSubstitute,
        (1, 8) if next == state => return Err(Error::Arithmetic),
        _ => return Err(Error::NativeBoundary),
    };
    if next.remaining > request.budget
        || next.count > request.maximum_selected
        || next.total_gain < FixedQ32::ZERO
        || next.marginal_excluded_gain < FixedQ32::ZERO
    {
        return Err(Error::NativeBoundary);
    }
    // These are reply postconditions, not a second selection or a fallback.
    // No caller state changes until the entire reply and its echo are admitted.
    let valid_transition = match disposition {
        CandidateDisposition::Selected => {
            state.count.checked_add(/*rhs*/ 1) == Some(next.count)
                && next.remaining < state.remaining
                && next.total_gain > state.total_gain
                && next.marginal_excluded_gain == state.marginal_excluded_gain
        }
        CandidateDisposition::OverBudget | CandidateDisposition::SelectionLimit => {
            next.remaining == state.remaining
                && next.count == state.count
                && next.total_gain == state.total_gain
                && next.marginal_excluded_gain >= state.marginal_excluded_gain
        }
        CandidateDisposition::NotAdmitted
        | CandidateDisposition::Illegal
        | CandidateDisposition::NonPositiveGain
        | CandidateDisposition::GraphConflict
        | CandidateDisposition::GraphSubstitute => next == state,
    };
    if !valid_transition {
        return Err(Error::NativeBoundary);
    }
    Ok(Decision {
        disposition,
        state: next,
    })
}

#[cfg(test)]
#[path = "portfolio_step_native_tests.rs"]
mod tests;
