//! Pure terminal-result decisions at the durable store's original read points.
//!
//! Receipt validation, generation checks, SQL, signed SQL integer conversion,
//! readback and commit stay with the existing transaction owner.

use crate::DurableOperationState;

#[cfg(feature = "hia-native")]
#[path = "terminal_transition_native.rs"]
mod native;
#[cfg(any(not(feature = "hia-native"), test))]
#[path = "terminal_transition_oracle.rs"]
mod oracle;

#[cfg(feature = "hia-native")]
pub(crate) use native::operation;
#[cfg(feature = "hia-native")]
pub(crate) use native::outbox_fence;
#[cfg(not(feature = "hia-native"))]
pub(crate) use oracle::operation;
#[cfg(not(feature = "hia-native"))]
pub(crate) use oracle::outbox_fence;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum OperationDecision {
    Replay,
    Apply {
        state: DurableOperationState,
        revision: u64,
    },
}

#[cfg(test)]
#[path = "terminal_transition_tests.rs"]
mod tests;
