//! Conditional same-physical-action refinement; no real error bounds are inferred.
//! Original guard and exact arithmetic modules are retained byte-for-byte.
pub mod checked_ratio;
pub mod input;
pub mod guard;
pub mod coupled;
#[cfg(test)]
mod controls;
