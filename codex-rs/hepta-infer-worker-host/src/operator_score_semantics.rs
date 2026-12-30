//! Shared score-meaning encoding for operator inputs and their authored fixtures.

use codex_hepta_types::Digest32;

pub(crate) type OperatorResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

/// Freeze the actual supplied score meanings, not an opaque unexplained hash.
pub(crate) fn operator_score_semantics_digest_v1(text: &str) -> OperatorResult<Digest32> {
    if text.is_empty() || text.len() > 4096 {
        return Err("score semantics must contain 1..4096 bytes".into());
    }
    Ok(Digest32::of_parts(&[
        b"hepta.operator.calibrated-score-semantics.v1",
        text.as_bytes(),
    ]))
}
