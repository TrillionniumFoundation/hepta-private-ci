//! Hosted runs share the control owner's journal and exclusive writer lock.
//! A reservation is one local in-flight slot, not a token or payment grant.
//! Unknown execution retains that slot; unknown token usage remains `None`.
//!
//! The implementation is split by concern so checkpoint/reconciliation code can
//! be reviewed independently while compiling as this single module.

include!("native_control_v2_types.rs");

#[path = "native_owner_abort.rs"]
mod owner_abort;
pub use owner_abort::NativeOwnerAbort;
pub use owner_abort::NativeOwnerBinding;
use owner_abort::prepare_owner_abort;
use owner_abort::validate_owner_state;
#[path = "native_terminal_publication.rs"]
mod terminal_publication;
pub use terminal_publication::NativeRetiredTerminalPublication;
pub use terminal_publication::NativeSupersededTerminalIntent;
pub use terminal_publication::NativeTerminalOwnerBinding;
pub use terminal_publication::NativeTerminalOwnerState;
pub use terminal_publication::NativeTerminalPublication;
pub use terminal_publication::NativeTerminalPublicationBasis;
pub use terminal_publication::NativeTerminalPublicationPhase;
pub use terminal_publication::NativeTerminalStateWinner;
use terminal_publication::TERMINAL_PUBLICATION_ACK_HEADROOM_BYTES;
#[cfg(test)]
use terminal_publication::TERMINAL_STATE_WINNER_HEADROOM_BYTES;
use terminal_publication::apply_terminal_owner;
use terminal_publication::apply_terminal_publication_ack;
use terminal_publication::apply_terminal_publication_failure;
use terminal_publication::apply_terminal_state_winner;
use terminal_publication::refresh_terminal_publication;
use terminal_publication::terminal_publication_headroom;
use terminal_publication::validate_terminal_state;
include!("native_liability.rs");
include!("native_control_v2_control_a.rs");
include!("native_control_v2_control_b.rs");
include!("native_control_v2_control_c.rs");
include!("native_control_v2_host.rs");
include!("native_control_v2_recovery.rs");
include!("native_control_v2_journal.rs");
include!("native_control_v2_helpers.rs");

#[cfg(test)]
#[path = "native_control_v2_tests.rs"]
mod v2_tests;

#[cfg(test)]
#[path = "native_control_v2_economic_tests.rs"]
mod economic_tests;

#[cfg(test)]
#[path = "native_control_tests.rs"]
mod tests;
