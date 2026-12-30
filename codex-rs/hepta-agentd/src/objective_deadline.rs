//! Durable objective time bounds carry no authority; callers still authenticate.

use codex_hepta_learning_ledger::RunStartRecordV1;

pub(crate) fn require_live_objective_deadline(
    record: &RunStartRecordV1,
    now_ms: u64,
) -> Result<u64, crate::AgentdError> {
    let deadline_ms = (record.admission.deadline_unix_micros / 1_000)
        .min(record.authentication.expires_at_ms);
    if deadline_ms <= now_ms {
        return Err(crate::AgentdError::Invalid(
            "durable objective or authentication deadline has expired".to_string(),
        ));
    }
    Ok(deadline_ms)
}
