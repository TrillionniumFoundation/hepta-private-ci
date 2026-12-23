//! Preparation has its own original Objective deadline. The one-second Memory
//! read lease starts only after the prepared owner is ready for this attempt.

use std::sync::Arc;
use std::time::Duration;

use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::HostedModelConfigurationObservationV1;
use codex_hepta_types::StableId;
use tokio::time::Instant;

use crate::AgentdError;

use super::AgentdInitialMemorySourceV1;
use super::AgentdMemoryPhysicalAdaptersV1;
use super::invalid;
use super::policy_error;
use super::source_now;

pub(super) async fn prepare<A: AgentdMemoryPhysicalAdaptersV1 + 'static>(
    source: &AgentdInitialMemorySourceV1,
    template: Arc<A>,
    request: &EphemeralModelInputContext<'_>,
    configuration: &HostedModelConfigurationObservationV1,
) -> Result<Arc<A>, AgentdError> {
    StableId::new(request.attempt_id).map_err(invalid)?;
    let started = Instant::now();
    let now = source_now(source)?;
    let deadline_unix_ms = source.expected.record().admission.deadline_unix_micros
        .checked_add(999).map(|deadline| deadline / 1_000)
        .ok_or_else(|| invalid("original signed Objective preparation deadline overflowed"))?;
    let remaining = deadline_unix_ms.checked_sub(now).filter(|remaining| *remaining > 0)
        .ok_or_else(|| invalid("original signed Objective expired before attempt preparation"))?;
    let deadline = started.checked_add(Duration::from_millis(remaining))
        .ok_or_else(|| invalid("original monotonic preparation deadline overflowed"))?;
    // The implementation must return this future without synchronous startup.
    // Its own CPU/memory/process bounds remain the worker owner's obligation.
    let future = template.prepare_for_physical_attempt(request);
    let prepared = tokio::time::timeout_at(deadline, future).await
        .map_err(|_| invalid("attempt preparation exceeded the original signed Objective deadline"))?
        .map_err(policy_error)?;
    if Instant::now() >= deadline {
        return Err(invalid("attempt preparation finished after the original monotonic deadline"));
    }
    prepared.require_ready_for_physical_attempt(request.attempt_id, configuration)?;
    configuration.revalidate_for_request(request.provider_id, request.model, Some(request.request_kind))
        .map_err(policy_error)?;
    source_now(source)?;
    if Instant::now() >= deadline {
        return Err(invalid("attempt preparation owner checks exceeded the original monotonic deadline"));
    }
    Ok(prepared)
}
