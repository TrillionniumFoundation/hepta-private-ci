//! Move the original native journal into one executor without holding a lock
//! across its awaits. Returning the lease restores that same writer before the
//! next waiter can enter; neither checkout nor cancellation reopens a path.

use std::error::Error as StdError;
use std::fmt;
use std::sync::Mutex;
use std::time::Instant;

use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use tokio::sync::Semaphore;
use tokio::sync::SemaphorePermit;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum ControlOwnerError {
    DeadlineExceeded,
    Poisoned,
    Unavailable,
}

impl fmt::Display for ControlOwnerError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(match self {
            Self::DeadlineExceeded => "original native owner wait exceeded its cutoff",
            Self::Poisoned => "original native control owner is poisoned",
            Self::Unavailable => "original native control owner is unavailable",
        })
    }
}

impl StdError for ControlOwnerError {}

pub(super) struct ControlOwner {
    journal: Mutex<Option<DurableInferenceControl>>,
    available: Semaphore,
}

impl ControlOwner {
    pub(super) fn new(journal: DurableInferenceControl) -> Self {
        Self {
            journal: Mutex::new(Some(journal)),
            available: Semaphore::new(/*permits*/ 1),
        }
    }

    pub(super) async fn checkout_until(
        &self,
        deadline: Instant,
    ) -> Result<ControlLease<'_>, ControlOwnerError> {
        require_before(deadline)?;
        let permit = tokio::time::timeout_at(
            tokio::time::Instant::from_std(deadline),
            self.available.acquire(),
        )
        .await
        .map_err(|_| ControlOwnerError::DeadlineExceeded)?
        .map_err(|_| ControlOwnerError::Unavailable)?;
        require_before(deadline)?;
        let journal = {
            // No await or user callback can run while this mutex is held.
            let mut slot = self
                .journal
                .lock()
                .map_err(|_| ControlOwnerError::Poisoned)?;
            require_before(deadline)?;
            slot.take().ok_or(ControlOwnerError::Unavailable)?
        };
        Ok(ControlLease {
            owner: self,
            journal: Some(journal),
            _permit: permit,
        })
    }
}

fn require_before(deadline: Instant) -> Result<(), ControlOwnerError> {
    if Instant::now() >= deadline {
        return Err(ControlOwnerError::DeadlineExceeded);
    }
    Ok(())
}

pub(super) struct ControlLease<'a> {
    owner: &'a ControlOwner,
    journal: Option<DurableInferenceControl>,
    // Field destruction follows Drop: the original journal is returned first.
    _permit: SemaphorePermit<'a>,
}

impl ControlLease<'_> {
    pub(super) fn journal_mut(
        &mut self,
    ) -> Result<&mut DurableInferenceControl, ControlOwnerError> {
        self.journal.as_mut().ok_or(ControlOwnerError::Unavailable)
    }
}

impl Drop for ControlLease<'_> {
    fn drop(&mut self) {
        let Some(journal) = self.journal.take() else {
            return;
        };
        let mut slot = match self.owner.journal.lock() {
            Ok(slot) => slot,
            // Restore custody but leave poison set. Subsequent checkout fails.
            Err(poisoned) => poisoned.into_inner(),
        };
        // Only this one-permit lease can have taken the private slot. Restore
        // the same object; do not close it, reopen its path or clear poison.
        *slot = Some(journal);
    }
}

#[cfg(test)]
#[path = "native_intelligence_control_owner_tests.rs"]
mod tests;
