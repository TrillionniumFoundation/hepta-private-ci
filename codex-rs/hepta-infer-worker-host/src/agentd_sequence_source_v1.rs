//! Host-only typed Q24 source profile. No natural-language tokenization or
//! source admission is inferred. The exact bytes must be the Objective source
//! digest and the selected immutable sequence's original input identity.

use codex_hepta_agentd::AgentdError;
use codex_hepta_infer_core::sequence_feature_v3::ImmutableFeatureSequenceV3;
use codex_hepta_types::Digest32;
use serde::Deserialize;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Source {
    schema: String,
    rows: usize,
    width: usize,
    values_q24: Vec<i64>,
    mask: Vec<u8>,
    coordinates: Vec<Coordinate>,
    expires_at_ms: u64,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Coordinate {
    x: u16,
    y: u16,
    time_micros: u64,
}

pub(super) fn require_source(
    bytes: &[u8],
    sequence: &ImmutableFeatureSequenceV3,
) -> Result<Digest32, AgentdError> {
    let invalid = || AgentdError::Invalid("agentd.sequence.source_mismatch".to_string());
    if bytes.is_empty() || bytes.len() > 65_536 {
        return Err(invalid());
    }
    let source: Source = serde_json::from_slice(bytes).map_err(|_| invalid())?;
    let digest = Digest32::of_bytes(bytes);
    if source.schema != "hepta.agentd.source.q24.v1"
        || (source.rows, source.width) != sequence.shape()
        || source.values_q24 != sequence.values_q24()
        || source.mask != sequence.mask()
        || source.expires_at_ms != sequence.expires_at_ms()
        || source.coordinates.len() != sequence.coordinates().len()
        || source
            .coordinates
            .iter()
            .zip(sequence.coordinates())
            .any(|(left, right)| {
                (left.x, left.y, left.time_micros) != (right.x, right.y, right.time_micros)
            })
        || digest != sequence.identity().base.input_digest
    {
        return Err(invalid());
    }
    Ok(digest)
}

#[cfg(test)]
#[path = "agentd_sequence_source_tests.rs"]
mod tests;
