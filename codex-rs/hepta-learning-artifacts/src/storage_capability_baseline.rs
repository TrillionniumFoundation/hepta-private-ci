use super::*;

#[cfg(all(test, unix))]
#[path = "storage_capability_tests.rs"]
mod tests;
