//! Conditional exact-rational robustness guard on a declared shared finite DAG.
//! External model-set coverage and policy-stability declarations are assumptions,
//! not empirical facts established by this library.
pub mod checked_ratio;
pub mod input;
pub mod guard;
#[cfg(test)]
mod controls;
