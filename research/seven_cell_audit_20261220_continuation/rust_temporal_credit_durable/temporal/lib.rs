//! Bounded historical scalar-credit material; live authority remains host-owned.
#![forbid(unsafe_code)]

mod material;
mod material_wire;
mod request_wire;
pub use material::FrozenScalarCreditMaterialV1;
pub use material::TemporalCreditTrainingErrorV1;

#[cfg(test)]
use codex_hepta_source_admission_research::*;
#[cfg(test)]
#[path = "fixture_projection.rs"]
mod source_admission;
#[cfg(test)]
#[path = "../admission/source_fixture.rs"]
mod source_fixture;
#[cfg(test)]
#[path = "material_tests.rs"]
mod tests;

mod completion;
mod completion_wire;
mod error_wire;
pub use completion::ScalarCreditCompletionV1;
#[cfg(test)]
mod completion_tests;

mod training;
mod training_profile;
mod training_run;
mod training_types;
mod training_wire;
pub use training::TemporalCreditJournalV1;
pub use training::TemporalCreditPermitV1;
pub use training_types::*;
#[cfg(test)]
mod training_authority_fixture;
#[cfg(test)]
mod training_fixture;
#[cfg(test)]
mod training_tests;

#[cfg(test)]
mod training_cold_tests;
