//! Isolated candidate construction using the unmodified product CellHeadV1.
#![forbid(unsafe_code)]

mod attempt;
mod candidate;
mod codec;
mod credit_update;

pub use attempt::ConstructionAttemptV1;
pub use attempt::measure_action_candidate_v1;
pub use candidate::ActionWeightV1;
pub use candidate::HeadCandidateV1;
pub use candidate::HeadConstructionV1;
pub use candidate::action_mask_digest_v1;
pub use candidate::construct_action_candidate_v1;
pub use codec::HeadAdapterError;
pub use codec::decode_head_v1;
pub use codec::encode_head_v1;
pub use credit_update::ScalarCreditAttemptV1;
pub use credit_update::ScalarCreditInputIdentityV1;
pub use credit_update::ScalarCreditInputsV1;
pub use credit_update::ScalarCreditRowV1;
pub use credit_update::ScalarCreditUpdatePortV1;

#[cfg(test)]
#[path = "credit_update_tests.rs"]
mod credit_update_tests;

#[cfg(test)]
#[path = "outer_update_tests.rs"]
mod outer_update_tests;

#[cfg(test)]
#[path = "candidate_tests.rs"]
mod tests;
