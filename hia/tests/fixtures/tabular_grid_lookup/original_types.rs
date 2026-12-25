#![forbid(unsafe_code)]
#[path = "../../../../codex-rs/hepta-types/src/bounded.rs"]
mod bounded;
pub use bounded::{BoundedText, BoundedValueError};
#[path = "../../../../codex-rs/hepta-types/src/identity.rs"]
mod identity;
pub use identity::{AuthorityPosture, Generation, StableId};
#[path = "../../../../codex-rs/hepta-types/src/fixed.rs"]
mod fixed;
pub use fixed::FixedQ32;
mod digest_projection {
use std::fmt;
#[derive(Clone, Copy, Eq, Hash, Ord, PartialEq, PartialOrd)]
pub struct Digest32([u8; 32]);
impl Digest32 {
pub const ZERO: Self = Self([0; 32]);
pub const fn from_array(bytes: [u8; 32]) -> Self {
        Self(bytes)
    }
pub const fn as_array(&self) -> &[u8; 32] {
        &self.0
    }
pub const fn into_array(self) -> [u8; 32] {
        self.0
    }
pub fn is_zero(self) -> bool {
        self == Self::ZERO
    }
}
impl fmt::Debug for Digest32 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_tuple("Digest32")
            .field(&self.to_string())
            .finish()
    }
}
impl fmt::Display for Digest32 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        for byte in self.0 {
            write!(formatter, "{byte:02x}")?;
        }
        Ok(())
    }
}
}
pub use digest_projection::Digest32;
