//! Pure claim decisions evaluated at the original transaction observation points.
//! SQL decoding, recovery, quarantine, commits and signed SQL binds stay with the owner.

use crate::DurableOperationError;
use crate::DurableOperationState;
#[cfg(not(feature = "hia-native"))]
use crate::MAX_DURABLE_OUTBOX_ATTEMPTS;

#[cfg(any(feature = "hia-native", test))]
#[path = "claim_transition_native.rs"]
mod native;

pub(crate) fn eligible(
    operation_state: DurableOperationState,
    outbox_state: &str,
    next_eligible: i64,
    now: i64,
) -> Result<bool, DurableOperationError> {
    #[cfg(feature = "hia-native")]
    {
        let state = match operation_state {
            DurableOperationState::Prepared => 0,
            DurableOperationState::Dispatching => 1,
            DurableOperationState::Dispatched => 2,
            DurableOperationState::Indeterminate => 3,
            DurableOperationState::Applied => 4,
            DurableOperationState::NotApplied => 5,
            DurableOperationState::Quarantined => 6,
        };
        // A six-byte prefix and the original length preserve exact equality
        // with "queued", including arbitrarily long unknown stored states.
        let mut prefix = [0_u8; 8];
        let count = outbox_state.len().min(6);
        prefix[..count].copy_from_slice(&outbox_state.as_bytes()[..count]);
        let fields = [
            state,
            u64::from_le_bytes(next_eligible.to_le_bytes()),
            u64::from_le_bytes(now.to_le_bytes()),
            u64::try_from(outbox_state.len()).map_err(|_| DurableOperationError::NativeBoundary)?,
            u64::from_le_bytes(prefix),
        ];
        Ok(native::decide(native::Step::Eligibility, fields)?.value == 1)
    }
    #[cfg(not(feature = "hia-native"))]
    {
        Ok(operation_state == DurableOperationState::Prepared
            && outbox_state == "queued"
            && next_eligible <= now)
    }
}

pub(crate) fn generation(
    owner: u64,
    ledger: u64,
    outbox: u64,
) -> Result<(), DurableOperationError> {
    #[cfg(feature = "hia-native")]
    let stale =
        native::decide(native::Step::Generation, [owner, ledger, outbox, 0, 0])?.status == 1;
    #[cfg(not(feature = "hia-native"))]
    let stale = owner < ledger.max(outbox);
    if stale {
        return Err(DurableOperationError::StaleGeneration);
    }
    Ok(())
}

pub(crate) fn next_attempt(attempts: u32) -> Result<Option<u32>, DurableOperationError> {
    #[cfg(feature = "hia-native")]
    {
        let reply = native::decide(native::Step::Attempts, [u64::from(attempts), 0, 0, 0, 0])?;
        if reply.status == 2 {
            return Ok(None);
        }
        Ok(Some(
            u32::try_from(reply.value).map_err(|_| DurableOperationError::NativeBoundary)?,
        ))
    }
    #[cfg(not(feature = "hia-native"))]
    {
        if attempts >= MAX_DURABLE_OUTBOX_ATTEMPTS {
            return Ok(None);
        }
        Ok(Some(attempts + 1))
    }
}

pub(crate) fn next_counter(value: u64) -> Result<u64, DurableOperationError> {
    #[cfg(feature = "hia-native")]
    {
        let reply = native::decide(native::Step::Counter, [value, 0, 0, 0, 0])?;
        if reply.status == 3 {
            return Err(DurableOperationError::Capacity);
        }
        Ok(reply.value)
    }
    #[cfg(not(feature = "hia-native"))]
    {
        value.checked_add(1).ok_or(DurableOperationError::Capacity)
    }
}

pub(crate) fn deadline(now: i64, lease_ms: u64) -> Result<i64, DurableOperationError> {
    #[cfg(feature = "hia-native")]
    {
        let reply = native::decide(
            native::Step::Deadline,
            [u64::from_le_bytes(now.to_le_bytes()), lease_ms, 0, 0, 0],
        )?;
        if reply.status == 3 {
            return Err(DurableOperationError::Capacity);
        }
        Ok(i64::from_le_bytes(reply.value.to_le_bytes()))
    }
    #[cfg(not(feature = "hia-native"))]
    {
        now.checked_add(i64::try_from(lease_ms).map_err(|_| DurableOperationError::Capacity)?)
            .ok_or(DurableOperationError::Capacity)
    }
}
