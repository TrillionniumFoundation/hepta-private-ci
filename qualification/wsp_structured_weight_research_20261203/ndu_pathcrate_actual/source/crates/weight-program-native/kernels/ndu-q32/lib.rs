#![forbid(unsafe_code)]
//! Authority-free typed NDU certificates, with no actual-model adapter.
//!
//! Reference objects, units and measurement sources require an independent owner.
//! A report is `Unbound` or `OwnerSuppliedIdentitiesOnly`; neither authenticates a model.
//! Q32 and exact-dyadic profiles are separate from the stored-F64 weight-program graph.

pub mod certificate;

#[cfg(test)]
mod qualification_cases;

#[cfg(test)]
mod tests;
