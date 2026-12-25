//! Explicit Source16d prompt protocols.
//!
//! These nominal outputs preserve the historical registry-priced V2 and
//! registry-issued V3 proof layouts. The crate-root Current APIs retain their
//! exact-tokenizer, profile and prepared-binding checks. No implicit conversion
//! from these outputs into a Current product preparation is provided.

pub mod delivery;
pub mod pipeline;

// The original product fixtures depend on the Source durable owner's supported
// Unix/Windows contract. The Source V2 unsupported-owner test remains reachable
// on the complementary platforms.
#[cfg(any(unix, windows))]
pub mod product_v3;

#[cfg(all(test, any(unix, windows)))]
mod profile_boundary_tests;
