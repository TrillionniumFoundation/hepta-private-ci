//! Isolated candidate construction using the unmodified product CellHeadV1.
#![forbid(unsafe_code)]

mod attempt;
mod candidate;
mod codec;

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

#[cfg(test)]
#[path = "candidate_tests.rs"]
mod tests;
