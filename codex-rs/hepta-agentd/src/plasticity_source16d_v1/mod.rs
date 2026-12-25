//! Explicit original Source parameter proposal protocol.
//!
//! The sealed qualification, admission-v2 signature, writer and receipt identities
//! remain separate from Current. Current defaults, replay and self-iteration
//! guards are unchanged. A generation configures exactly one proposal profile.
//! No conversion or fallback is supplied between them.

pub mod host;
pub mod owner_evidence;
pub mod process_bootstrap;
pub(crate) mod producer;
pub mod runtime;
