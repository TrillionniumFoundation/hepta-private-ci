//! Durable local journal data extracted from the historical Native UI owner.
//!
//! This library has no GUI, keyring, platform adapter, signer or FinalUse entry.
//! Record digests and terminal labels are caller-supplied observations, not
//! verified authorization or evidence of an external effect. A host must supply
//! those checks before using these records in its own protocol.
//!
//! The host provisions the top-level private directory. One OperationJournal
//! holds the actual OS file lock for its lifetime. Mutating persistence errors
//! require a fresh open and reconciliation; a previous snapshot is forensic
//! evidence and is never an automatic fallback.

mod error;
mod journal;
mod model;

mod journal_storage;
mod private_state;
mod retirement;

pub use error::ShellError;
pub use journal::JournalCapacity;
pub use journal::OperationJournal;
pub use journal::OperationPhase;
pub use journal::OperationRecord;
pub use model::OperationKey;
pub use model::PlatformAction;
pub use model::PlatformReceipt;
pub use model::SessionIncarnation;
pub use model::TerminalStatus;

#[cfg(test)]
mod test_support;
