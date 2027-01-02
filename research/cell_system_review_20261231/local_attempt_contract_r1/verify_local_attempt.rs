#![forbid(unsafe_code)]
mod local_attempt;
mod local_attempt_codec;

#[cfg(test)]
#[path = "local_attempt_tests.rs"]
mod tests;
