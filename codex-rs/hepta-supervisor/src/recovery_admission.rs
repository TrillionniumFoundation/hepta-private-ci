//! Recovery admission is evaluated separately from lifetime-proven ownership.
//! A rejected lifecycle or deadline cannot discard a successfully adopted child.
//! Ordinary crash-durable control-intent replay is a separate, unintegrated layer.

use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentRecord;

use crate::SupervisorConfig;
use crate::SupervisorError;
use crate::control::pending::PendingControl;
use crate::lease::ProcessLease;
use crate::lease::validate_lease;
use crate::runtime::AgentSlot;
use crate::runtime::RuntimePhase;
use crate::runtime::deadline;

pub(super) struct MainRecoveryAdmission {
    pub(super) phase: RuntimePhase,
    pub(super) control: Option<PendingControl>,
}

pub(super) fn assess(
    agent_id: &AgentId,
    record: &AgentRecord,
    lease: &ProcessLease,
    config: &SupervisorConfig,
    now: Instant,
) -> Result<MainRecoveryAdmission, SupervisorError> {
    validate_lease(
        lease,
        agent_id,
        record.lifecycle.generation,
        record.lifecycle.lifecycle,
    )?;
    let (phase, control) = match record.lifecycle.lifecycle {
        AgentLifecycle::Starting => (
            RuntimePhase::AwaitingHealth {
                deadline: deadline(now, config.health_timeout)?,
            },
            None,
        ),
        AgentLifecycle::Running => (RuntimePhase::Running, None),
        AgentLifecycle::Draining => (
            RuntimePhase::Draining {
                deadline: deadline(now, config.drain_timeout)?,
            },
            None,
        ),
        AgentLifecycle::Failed => (
            RuntimePhase::AwaitingHealth { deadline: now },
            Some(PendingControl::Stop {
                spawn_generation: lease.spawn_generation,
                deadline: deadline(now, config.stop_grace)?,
            }),
        ),
        AgentLifecycle::Stopped => (
            RuntimePhase::AwaitingHealth { deadline: now },
            Some(PendingControl::Kill {
                spawn_generation: lease.spawn_generation,
            }),
        ),
    };
    Ok(MainRecoveryAdmission { phase, control })
}

pub(super) fn fence_owned<P>(slot: &mut AgentSlot<P>) {
    slot.pending_control = None;
    slot.restart_pending = false;
    slot.restart_not_before = None;
    if let Some(runtime) = slot.runtime.as_mut() {
        runtime.fenced = true;
        runtime.healthy = false;
    }
}
