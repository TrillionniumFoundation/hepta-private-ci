//! Scoped clock for synchronous control-owner tests that already pass an Instant.
//!
//! Advance both clock domains together. The durable journal still uses its real
//! publisher, target identity, original deadline, and acknowledgement path.

use std::cell::Cell;
use std::marker::PhantomData;
use std::rc::Rc;
use std::time::Duration;
use std::time::Instant;

use pretty_assertions::assert_eq;

use super::DurableControlIntentError;

#[derive(Clone, Copy)]
struct Reading {
    monotonic: Instant,
    unix_ms: u64,
}

thread_local! {
    static READING: Cell<Option<Reading>> = const { Cell::new(/*value*/ None) };
}

/// A thread-bound override; dropping it restores the normal wall clock.
pub(crate) struct ScopedClock {
    _thread_bound: PhantomData<Rc<()>>,
}

impl ScopedClock {
    pub(crate) fn freeze(now: Instant) -> Result<Self, DurableControlIntentError> {
        if READING.get().is_some() {
            return Err(DurableControlIntentError::Invalid(
                "a control test clock is already active".to_string(),
            ));
        }
        let unix_ms = super::unix_ms_now()?;
        READING.set(Some(Reading {
            monotonic: now,
            unix_ms,
        }));
        Ok(Self {
            _thread_bound: PhantomData,
        })
    }

    pub(crate) fn advance(
        &mut self,
        duration: Duration,
    ) -> Result<Instant, DurableControlIntentError> {
        if !duration.subsec_nanos().is_multiple_of(/*rhs*/ 1_000_000) {
            return Err(DurableControlIntentError::Invalid(
                "control test clock advances must use whole milliseconds".to_string(),
            ));
        }
        let current = READING.get().ok_or_else(|| {
            DurableControlIntentError::Invalid("control test clock is absent".to_string())
        })?;
        let monotonic = current.monotonic.checked_add(duration).ok_or_else(|| {
            DurableControlIntentError::Invalid("test monotonic clock overflow".to_string())
        })?;
        let unix_ms = current
            .unix_ms
            .checked_add(super::duration_ms(duration)?)
            .ok_or_else(|| {
                DurableControlIntentError::Invalid("test wall clock overflow".to_string())
            })?;
        READING.set(Some(Reading { monotonic, unix_ms }));
        Ok(monotonic)
    }
}

impl Drop for ScopedClock {
    fn drop(&mut self) {
        READING.set(/*val*/ None);
    }
}

pub(super) fn unix_ms_now() -> Option<u64> {
    READING.get().map(|reading| reading.unix_ms)
}

pub(super) fn check_monotonic(now: Instant) -> Result<(), DurableControlIntentError> {
    if READING
        .get()
        .is_some_and(|reading| reading.monotonic != now)
    {
        return Err(DurableControlIntentError::Invalid(
            "control test wall clock and monotonic clock differ".to_string(),
        ));
    }
    Ok(())
}

#[test]
fn scoped_clock_preserves_the_deadline_and_rejects_mixed_time()
-> Result<(), DurableControlIntentError> {
    let now = Instant::now();
    let mut clock = ScopedClock::freeze(now)?;
    let requested = super::unix_ms_now()?;
    let deadline = requested + 10;
    assert_eq!(
        super::restore_deadline(now, requested, deadline)?,
        now + Duration::from_millis(/*millis*/ 10)
    );
    assert!(ScopedClock::freeze(now).is_err());

    let before_deadline = clock.advance(Duration::from_millis(/*millis*/ 9))?;
    assert_eq!(super::unix_ms_now()?, requested + 9);
    assert_eq!(
        super::restore_deadline(before_deadline, requested, deadline)?,
        now + Duration::from_millis(/*millis*/ 10)
    );

    let expired = clock.advance(Duration::from_millis(/*millis*/ 1))?;
    assert_eq!(super::unix_ms_now()?, deadline);
    assert_eq!(
        super::restore_deadline(expired, requested, deadline)?,
        expired
    );
    assert!(super::restore_deadline(now, requested, deadline).is_err());

    drop(clock);
    assert!(unix_ms_now().is_none());
    Ok(())
}
