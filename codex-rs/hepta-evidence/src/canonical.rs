use serde::Serialize;

use crate::EvidenceError;

pub(crate) fn canonical_json<T: Serialize>(value: &T) -> Result<Vec<u8>, EvidenceError> {
    let mut value = serde_json::to_value(value)
        .map_err(|error| EvidenceError::Serialization(error.to_string()))?;
    value.sort_all_objects();
    serde_json::to_vec(&value).map_err(|error| EvidenceError::Serialization(error.to_string()))
}

#[cfg(test)]
#[path = "canonical_tests.rs"]
mod tests;
