#![forbid(unsafe_code)]

#[path = "original_sources/bounded.rs"]
mod bounded;
pub use bounded::BoundedText;
pub use bounded::BoundedValueError;
#[path = "original_sources/identity.rs"]
mod identity;
pub use identity::AuthorityPosture;
pub use identity::Generation;
pub use identity::StableId;
#[path = "original_sources/fixed.rs"]
mod fixed;
pub use fixed::FixedQ32;

mod digest_projection {
    include!("original_fragments/digest_values.rs");
}
pub use digest_projection::Digest32;
