// Preserve the existing fixture nesting: capture support imports its grandparent's
// actual runtime support. These helpers do not execute a provider or add authority.
#[path = "shared_terminal_runtime_test_support.rs"]
mod support;
#[path = "native_terminal_current_cases.rs"]
mod cases;
