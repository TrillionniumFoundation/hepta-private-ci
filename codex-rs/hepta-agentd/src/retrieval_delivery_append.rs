//! Fail-closed product append for retrieval lifecycle projections.
//!
//! Projection and durable append remain separate operations so recovery can
//! inspect the immutable evidence before attempting storage. Product code must
//! use this checked boundary rather than call the raw port operation directly.

use codex_hepta_agent_components::memory_retrieval::DurableDecisionAppendErrorV1;
use codex_hepta_agent_components::memory_retrieval::DurableDecisionPortV1;
use codex_hepta_agent_components::memory_retrieval::append_durable_decision_checked_v1;

use crate::retrieval_delivery::RetrievalLifecycleProjectionV1;

pub fn append_retrieval_lifecycle_projection_checked_v1<P: DurableDecisionPortV1>(
    port: &mut P,
    expected_frontier: u64,
    projection: &RetrievalLifecycleProjectionV1,
) -> Result<u64, DurableDecisionAppendErrorV1<P::Error>> {
    append_durable_decision_checked_v1(
        port,
        expected_frontier,
        &projection.record,
        projection.quarantine.as_ref(),
    )
}

#[cfg(test)]
#[path = "retrieval_delivery_append_tests.rs"]
mod tests;
