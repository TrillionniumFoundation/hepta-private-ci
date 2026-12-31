//! One durable-owner -> runtime identity projection, without authentication or authority.

use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use codex_hepta_learning_ledger::RunStartRecordV1;

use crate::AgentRunError;
use crate::RunSnapshot;

/// The product caller must revalidate current trust and the Fleet fence first.
/// This only preserves the already-durable identity; it does not grant entry.
pub(crate) fn project_run_start(record: &RunStartRecordV1) -> Result<RunSnapshot, AgentRunError> {
    if record.objective_function_v1_digest.is_zero()
        || record.objective_function_v1_bytes.is_empty()
    {
        return Err(AgentRunError::InvalidRunStart(
            "canonical ObjectiveFunctionV1 identity",
        ));
    }
    if record.disposition != RunStartObjectiveDispositionV1::Compiled {
        return Err(AgentRunError::InvalidRunStart("objective disposition"));
    }
    if record.admission.authority.grants_any() {
        return Err(AgentRunError::InvalidRunStart("authority"));
    }
    // Preserve the existing Unix-microseconds -> Unix-milliseconds ceiling and
    // its checked overflow behavior. This is not a fresh relative deadline.
    let deadline_ms = record
        .admission
        .deadline_unix_micros
        .checked_add(999)
        .map(|value| value / 1_000)
        .ok_or(AgentRunError::ArithmeticOverflow)?;
    Ok(RunSnapshot {
        run_id: record.snapshot.run_id.to_string(),
        request_digest: record.admission.admitted_source_digest.to_string(),
        objective_digest: record.snapshot.objective_digest.to_string(),
        body_digest: record.runtime_body_digest.to_string(),
        artifact_set_digest: record.snapshot.artifact_set_digest.to_string(),
        authority_epoch: record.snapshot.authority_epoch,
        generation: record.snapshot.generation,
        fence_digest: record.snapshot.fence_digest.to_string(),
        deadline_ms,
    })
}
