//! Compatibility facade over the shared pure encoder contract.

pub use codex_hepta_encoder_core::f32_q24_input::F32Q24InputError;
pub use codex_hepta_encoder_core::f32_q24_input::f32_word_to_q24_v1;

#[cfg(test)]
#[path = "f32_q24_input_tests.rs"]
mod tests;
