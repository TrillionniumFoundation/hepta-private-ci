//! Isolated candidate. No global registration or execution authority.
pub mod runtime_envelope;
pub use runtime_envelope::research_contract;
pub mod request_decode;
pub mod artifacts;
pub mod bounded_worker;
