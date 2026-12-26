//! Per-entry validation of the retained final-use journal and trusted frontier.
//!
//! Unix retains journal identity/length fencing. Explicit held Windows owners
//! revalidate their original marker and namespace; ordinary-path Windows owners
//! retain their existing I/O checks without claiming the held-owner guarantee.
//! Retained reads also compare the complete physical snapshot and claims.
//!
//! The original state guard remains held across native ownership and external
//! frontier checks. Refusal fences the shared owner, not just one token or a
//! caller's cached view. These checks precede the existing clock and effect
//! callbacks; they do not revoke an effect that has already entered.

use super::FinalUseError;
use super::FinalUseRevocations;
use super::Inner;
use super::State;
use super::VerifiedUseToken;
use super::map_trust_error;
use std::sync::MutexGuard;

impl Inner {
    pub(super) fn ensure_live_state<'state>(
        &self,
        state: MutexGuard<'state, State>,
    ) -> Result<MutexGuard<'state, State>, FinalUseError> {
        if state.failed {
            return Err(FinalUseError::Unavailable);
        }
        #[cfg(any(unix, windows))]
        {
            let mut state = state;
            if self.store.revalidate_owner().is_err() {
                state.failed = true;
                return Err(FinalUseError::Unavailable);
            }
            Ok(state)
        }
        #[cfg(not(any(unix, windows)))]
        {
            Ok(state)
        }
    }

    /// Called after the first independent-frontier read, while the original
    /// owner state mutex remains held. Neither read may advance a frontier.
    pub(super) fn ensure_persisted_state<'state>(
        &self,
        mut state: MutexGuard<'state, State>,
    ) -> Result<MutexGuard<'state, State>, FinalUseError> {
        if let Err(error) = self.store.verify_persisted_state(&state) {
            state.failed = true;
            return Err(error);
        }
        self.ensure_current_effect_state(state)
    }

    pub(super) fn ensure_current_effect_state<'state>(
        &self,
        state: MutexGuard<'state, State>,
    ) -> Result<MutexGuard<'state, State>, FinalUseError> {
        let mut state = self.ensure_live_state(state)?;
        if let Some(frontier_store) = &self.frontier_store {
            let trusted = match frontier_store.load(&self.signer_id) {
                Ok(trusted) => trusted,
                Err(error) => {
                    state.failed = true;
                    return Err(map_trust_error(error));
                }
            };
            if trusted != self.frontier_for_state(&state) {
                state.failed = true;
                return Err(FinalUseError::AntiRollbackViolation);
            }
        }
        Ok(state)
    }
}

impl VerifiedUseToken {
    // Each entry must keep the exact revocation head authenticated at claim.
    pub(super) fn validate_entry(
        &self,
        head: &FinalUseRevocations,
        now_unix_ms: u64,
    ) -> Result<u64, FinalUseError> {
        self.owner
            .validate_grant_live(&self.grant, self.control.as_ref(), head, now_unix_ms)?;
        if head != &self.claimed_head {
            return Err(FinalUseError::StaleRevocationHead);
        }
        // Clock/frontier callbacks can block after the earlier live-state
        // check. Refusal poisons the store shared by every owner clone. The
        // journal I/O can also outlast a grant, so return a fresh time sample
        // for both final validation and the consumer's entry witness.
        #[cfg(any(unix, windows))]
        let now_unix_ms = {
            self.owner.store.revalidate_owner()?;
            let now_unix_ms = self.owner.clock.now_unix_ms().map_err(map_trust_error)?;
            // The trusted clock is an external callback too. Revalidate after
            // its final sample so it cannot leave the retained journal stale
            // between the earlier identity check and effect entry.
            self.owner.store.revalidate_owner()?;
            self.owner.validate_grant_live(
                &self.grant,
                self.control.as_ref(),
                head,
                now_unix_ms,
            )?;
            now_unix_ms
        };
        Ok(now_unix_ms)
    }
}
