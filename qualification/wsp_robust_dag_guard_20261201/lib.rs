//! Conditional exact-rational robustness guard on a declared shared finite DAG.
//! External model-set coverage and policy-stability declarations are assumptions,
//! not empirical facts established by this library.
pub mod checked_ratio;
#[cfg(test)]
#[path = "controls_tests.rs"]
mod controls;
pub mod guard;
pub mod input;
