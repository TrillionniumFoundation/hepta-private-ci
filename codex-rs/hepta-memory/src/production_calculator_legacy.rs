//! Read source-era Calculator observations against their immutable operation.
//! These bytes carry no historical final-use grant or fresh retirement permit.

use super::*;

/// The caller must first verify the selected original outbox and operation
/// ledger. The canonical intent binds the target, operation, subject, payload,
/// scope, predecessor and policy; a receipt alone cannot supply that identity.
pub(crate) fn legacy_terminal_receipt(
    topic: &str,
    semantic_sha256: &Sha256Digest,
    subject_id: &str,
    policy_generation: u64,
    payload: &str,
    evidence: &str,
) -> Result<CalculatorTerminalReceipt, String> {
    if topic != CALCULATOR_EVALUATE_TOPIC_V1 {
        return Err("legacy Calculator observation targets another topic".into());
    }
    if payload.is_empty() || payload.len() > CALCULATOR_REQUEST_MAX_BYTES {
        return Err("legacy Calculator original payload bound".into());
    }
    let parsed: CalculatorEvaluate =
        serde_json::from_str(payload).map_err(|_| "invalid legacy Calculator original payload")?;
    let intent = calculator_operation_intent(
        &parsed.target,
        payload,
        StableId::new(subject_id).map_err(|error| error.to_string())?,
        Generation::new(policy_generation).map_err(|error| error.to_string())?,
    )?;
    if intent.semantic_digest().to_string() != semantic_sha256.as_str() {
        return Err(
            "legacy Calculator observation differs from the original durable operation".into(),
        );
    }
    CalculatorTerminalReceipt::from_json(payload, evidence)
}
