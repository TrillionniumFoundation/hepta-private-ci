//! Private wire framing and effect-reply permissions for one reconciliation invocation.
use super::super::ProductionWriterError;
use crate::CognitiveStoreError;
use crate::LocalLeaseOutboxError;

pub(super) const REQUEST_BYTES: usize = 48;
pub(super) const REPLY_BYTES: usize = 72;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u64)]
pub(super) enum Action {
    Start = 0,
    VerifyAuthority = 1,
    BeginBatch = 2,
    Reserve = 3,
    RememberIdentity = 4,
    BuildRequest = 5,
    Observe = 6,
    SettleApplied = 7,
    SettleNotApplied = 8,
    SettleQuarantined = 9,
    SettleIndeterminate = 10,
    ReleaseIteration = 11,
    Done = 12,
    InvalidLimit = 13,
}

impl TryFrom<u64> for Action {
    type Error = ProductionWriterError;

    fn try_from(value: u64) -> Result<Self, Self::Error> {
        match value {
            0 => Ok(Self::Start),
            1 => Ok(Self::VerifyAuthority),
            2 => Ok(Self::BeginBatch),
            3 => Ok(Self::Reserve),
            4 => Ok(Self::RememberIdentity),
            5 => Ok(Self::BuildRequest),
            6 => Ok(Self::Observe),
            7 => Ok(Self::SettleApplied),
            8 => Ok(Self::SettleNotApplied),
            9 => Ok(Self::SettleQuarantined),
            10 => Ok(Self::SettleIndeterminate),
            11 => Ok(Self::ReleaseIteration),
            12 => Ok(Self::Done),
            13 => Ok(Self::InvalidLimit),
            _ => Err(boundary("unknown reconciliation batch action")),
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u64)]
pub(super) enum Fact {
    Succeeded = 0,
    Reserved = 1,
    NoReservation = 2,
    NewIdentity = 3,
    RepeatedIdentity = 4,
    Applied = 5,
    NotApplied = 6,
    Quarantined = 7,
    Indeterminate = 8,
    Unavailable = 9,
}

/// State belongs to this one private future. No wire field grants writer authority.
pub(super) struct Machine {
    limit: u64,
    phase: Action,
    reservations: u64,
    reconciled: u64,
}

impl Machine {
    pub(super) fn new(limit: usize) -> Result<Self, ProductionWriterError> {
        Ok(Self {
            limit: u64::try_from(limit)
                .map_err(|_| boundary("reconciliation limit does not fit the wire"))?,
            phase: Action::Start,
            reservations: 0,
            reconciled: 0,
        })
    }

    pub(super) fn advance<F>(
        &mut self,
        fact: Fact,
        invoke: &mut F,
    ) -> Result<Action, ProductionWriterError>
    where
        F: FnMut(
            &[u8],
            &mut [u8],
            &mut [u8],
        ) -> Result<u32, codex_utils_hia_native::NativeAbiError>,
    {
        let words = [
            1_u64,
            self.phase as u64,
            self.limit,
            self.reservations,
            self.reconciled,
            fact as u64,
        ];
        let mut request = [0_u8; REQUEST_BYTES];
        for (slot, value) in request.chunks_exact_mut(/*chunk_size*/ 8).zip(words) {
            slot.copy_from_slice(&value.to_le_bytes());
        }
        let mut reply = [0_u8; REPLY_BYTES];
        let returned =
            invoke(&request, &mut reply, &mut []).map_err(|error| boundary(&error.to_string()))?;
        if returned != REPLY_BYTES as u32 || reply[..REQUEST_BYTES] != request {
            return Err(boundary(
                "reconciliation batch reply framing or echo mismatch",
            ));
        }
        let action = Action::try_from(word(&reply, /*offset*/ 48)?)?;
        let allowed = matches!(
            (self.phase, fact, action),
            (Action::Start, Fact::Succeeded, Action::VerifyAuthority)
                | (
                    Action::VerifyAuthority,
                    Fact::Succeeded,
                    Action::BeginBatch | Action::InvalidLimit
                )
                | (Action::BeginBatch, Fact::Succeeded, Action::Reserve)
                | (Action::Reserve, Fact::Reserved, Action::RememberIdentity)
                | (Action::Reserve, Fact::NoReservation, Action::Done)
                | (
                    Action::RememberIdentity,
                    Fact::NewIdentity,
                    Action::BuildRequest
                )
                | (
                    Action::RememberIdentity,
                    Fact::RepeatedIdentity,
                    Action::Done
                )
                | (Action::BuildRequest, Fact::Succeeded, Action::Observe)
                | (Action::Observe, Fact::Applied, Action::SettleApplied)
                | (Action::Observe, Fact::NotApplied, Action::SettleNotApplied)
                | (
                    Action::Observe,
                    Fact::Quarantined,
                    Action::SettleQuarantined
                )
                | (
                    Action::Observe,
                    Fact::Indeterminate,
                    Action::SettleIndeterminate
                )
                | (Action::Observe, Fact::Unavailable, Action::ReleaseIteration)
                | (
                    Action::SettleApplied
                        | Action::SettleNotApplied
                        | Action::SettleQuarantined
                        | Action::SettleIndeterminate,
                    Fact::Succeeded,
                    Action::ReleaseIteration
                )
                | (
                    Action::ReleaseIteration,
                    Fact::Succeeded,
                    Action::Reserve | Action::Done
                )
        );
        // These are reply permissions, not a Rust-selected replacement action.
        // In particular, reject early Done and an extra Reserve before any effect.
        let bounded_reply = match (self.phase, action) {
            (Action::VerifyAuthority, Action::BeginBatch) => (1..=256).contains(&self.limit),
            (Action::VerifyAuthority, Action::InvalidLimit) => !(1..=256).contains(&self.limit),
            (Action::ReleaseIteration, Action::Reserve) => self.reservations < self.limit,
            (Action::ReleaseIteration, Action::Done) => self.reservations == self.limit,
            _ => true,
        };
        if !allowed || !bounded_reply {
            return Err(boundary(
                "reconciliation batch reply crosses an illegal effect edge",
            ));
        }
        let reservations = self
            .reservations
            .checked_add(u64::from(action == Action::Reserve))
            .ok_or_else(|| boundary("reconciliation reservation counter overflow"))?;
        let reconciled = self
            .reconciled
            .checked_add(u64::from(matches!(
                self.phase,
                Action::SettleApplied
                    | Action::SettleNotApplied
                    | Action::SettleQuarantined
                    | Action::SettleIndeterminate
            )))
            .ok_or_else(|| boundary("reconciliation completion counter overflow"))?;
        if (word(&reply, /*offset*/ 56)?, word(&reply, /*offset*/ 64)?)
            != (reservations, reconciled)
        {
            return Err(boundary(
                "reconciliation batch reply changed effect counters",
            ));
        }
        self.phase = action;
        self.reservations = reservations;
        self.reconciled = reconciled;
        Ok(action)
    }

    pub(super) fn result(&self) -> Result<usize, ProductionWriterError> {
        if self.phase != Action::Done {
            return Err(boundary(
                "reconciliation result requested before HIA completion",
            ));
        }
        usize::try_from(self.reconciled)
            .map_err(|_| boundary("reconciliation result does not fit usize"))
    }
}

fn word(bytes: &[u8], offset: usize) -> Result<u64, ProductionWriterError> {
    let value: [u8; 8] = bytes
        .get(offset..offset + 8)
        .ok_or_else(|| boundary("reconciliation reply word is missing"))?
        .try_into()
        .map_err(|_| boundary("reconciliation reply word is truncated"))?;
    Ok(u64::from_le_bytes(value))
}

pub(super) fn boundary(message: &str) -> ProductionWriterError {
    ProductionWriterError::Local(LocalLeaseOutboxError::Store(
        CognitiveStoreError::NativeBoundary(message.to_string()),
    ))
}
