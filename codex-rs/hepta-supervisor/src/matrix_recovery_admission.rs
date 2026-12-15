//! Pure companion admission follows independent exact-lifetime acquisition.
//! It grants no signal authority; only the retained adopted handle can do that.

use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentRecord;
use codex_hepta_matrix_protocol::matrix_binding_digest;

use crate::SupervisorConfig;
use crate::SupervisorError;
use crate::lease::MatrixProcessLease;
use crate::runtime::AgentSlot;
use crate::runtime::deadline;

pub(super) fn assess<P>(
    agent_id: &AgentId,
    slot: &AgentSlot<P>,
    record: &AgentRecord,
    lease: &MatrixProcessLease,
    config: &SupervisorConfig,
    now: Instant,
) -> Result<Instant, SupervisorError> {
    let binding = super::load_binding(record, agent_id)?.ok_or_else(|| {
        SupervisorError::CorruptLease("Matrix lease exists without a public binding".to_string())
    })?;
    if binding.revision != lease.binding_revision {
        return Err(SupervisorError::CorruptLease(
            "Matrix lease binding revision is stale".to_string(),
        ));
    }
    let digest = matrix_binding_digest(&binding)
        .map_err(|error| SupervisorError::CorruptLease(error.to_string()))?;
    if digest != lease.binding_digest {
        return Err(SupervisorError::CorruptLease(
            "Matrix lease binding digest is stale".to_string(),
        ));
    }
    let release = slot.active_release.as_ref().ok_or_else(|| {
        SupervisorError::CorruptLease("Matrix lease exists without an active release".to_string())
    })?;
    if release.release_id() != &lease.release_id || release.matrixd_command().is_none() {
        return Err(SupervisorError::CorruptLease(
            "Matrix lease release is not the active companion bundle".to_string(),
        ));
    }
    let exact_main = slot.runtime.as_ref().is_some_and(|runtime| {
        !runtime.fenced
            && runtime.spawn_generation == lease.attached_agent_generation
            && runtime.generation == record.lifecycle.generation
            && record.lifecycle.lifecycle == AgentLifecycle::Running
    });
    if !exact_main {
        return Err(SupervisorError::CorruptLease(
            "Matrix orphan is not attached to an admitted running main generation".to_string(),
        ));
    }
    deadline(now, config.health_timeout)
}
