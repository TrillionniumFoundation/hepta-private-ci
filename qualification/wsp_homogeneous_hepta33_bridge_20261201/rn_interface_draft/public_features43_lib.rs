//! Standalone source-only public43 draft. No main, tests, CLI or qualification.
//! Original rn_interface_draft/lib.rs and all qualified core files remain unchanged.
#[path = "../source/wide_dyadic.rs"]
pub mod wide_dyadic;
#[path = "../full_bellman_draft/law_adapter_tree.rs"]
pub mod law_adapter;
pub mod literal64;
pub mod source_interface;
pub mod public_features43;
