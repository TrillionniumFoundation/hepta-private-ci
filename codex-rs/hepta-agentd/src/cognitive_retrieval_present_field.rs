//! Preserve absent-versus-null semantics at versioned bootstrap boundaries.
//!
//! `Option<T>` alone treats explicit JSON null as absence. With `default` and
//! this field deserializer, omission remains None but every present value must
//! be a valid T. This is important when v1 must reject *all* v2 fields.

use serde::Deserialize;
use serde::Deserializer;

pub(super) fn present_value<'de, D, T>(deserializer: D) -> Result<Option<T>, D::Error>
where
    D: Deserializer<'de>,
    T: Deserialize<'de>,
{
    T::deserialize(deserializer).map(Some)
}

#[cfg(test)]
#[path = "cognitive_retrieval_present_field_tests.rs"]
mod tests;
