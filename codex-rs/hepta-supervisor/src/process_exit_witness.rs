//! Durable ownership and exact exit facts. This record never owns retry budgets.
use crate::ProcessExit;
use crate::lease::ProcessLease;
use crate::process_exit_bridge::ObservedExitBridge;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::ReleaseId;
use std::path::Path;
use thiserror::Error;
#[path = "process_exit_record.rs"]
mod record;
#[path = "process_exit_store.rs"]
mod store;
pub(crate) use record::DurableProcessExitWitness;
pub(crate) use record::ExitCleanup;
pub(crate) use record::ProcessExitObservationKind;
pub(crate) use record::ProcessExitWitnessPhase;
pub(crate) use store::read;
use store::write_record;
pub(crate) const PROCESS_EXIT_WITNESS_FILE: &str = "supervisor-process-exit-witness.json";

#[derive(Debug, Error)]
pub(crate) enum ProcessExitWitnessError {
    #[error("process exit witness is invalid: {0}")]
    Invalid(String),
    #[error("process exit witness digest mismatch")]
    DigestMismatch,
    #[error("another process exit witness remains unresolved")]
    Unresolved,
    #[error(transparent)]
    Io(#[from] std::io::Error),
    #[error(transparent)]
    Serialization(#[from] serde_json::Error),
}
#[derive(Clone, Copy)]
pub(crate) enum LeasePublication {
    BoundOnly,
    Published,
}

pub(crate) fn ensure_startable(
    run_root: &Path,
    agent_id: &AgentId,
) -> Result<(), ProcessExitWitnessError> {
    if let Some(value) = read(run_root)?
        && (value.agent_id != *agent_id || !value.phase.terminal())
    {
        return Err(ProcessExitWitnessError::Unresolved);
    }
    Ok(())
}
pub(crate) fn prepare(
    run_root: &Path,
    agent_id: &AgentId,
    spawn_generation: u64,
    release_id: &ReleaseId,
) -> Result<(), ProcessExitWitnessError> {
    if let Some(current) = read(run_root)? {
        if current.agent_id != *agent_id {
            return Err(ProcessExitWitnessError::Unresolved);
        }
        if !current.phase.terminal() {
            if current.same_operation(agent_id, spawn_generation, release_id)
                && current.phase == ProcessExitWitnessPhase::LaunchPrepared
            {
                return write_record(run_root, &current);
            }
            return Err(ProcessExitWitnessError::Unresolved);
        }
        if spawn_generation <= current.spawn_generation {
            return Err(ProcessExitWitnessError::Invalid(
                "completed launch generation cannot be reused".to_string(),
            ));
        }
    }
    write_record(
        run_root,
        &DurableProcessExitWitness::prepared(
            agent_id.clone(),
            spawn_generation,
            release_id.clone(),
        )?,
    )
}
pub(crate) fn abort_before_owner(
    run_root: &Path,
    agent_id: &AgentId,
    spawn_generation: u64,
    release_id: &ReleaseId,
) -> Result<(), ProcessExitWitnessError> {
    let mut current = required(run_root)?;
    if !current.same_operation(agent_id, spawn_generation, release_id)
        || !matches!(
            current.phase,
            ProcessExitWitnessPhase::LaunchPrepared | ProcessExitWitnessPhase::AbortedBeforeOwner
        )
    {
        return Err(ProcessExitWitnessError::Invalid(
            "only the exact unowned launch may be aborted".to_string(),
        ));
    }
    current.phase = ProcessExitWitnessPhase::AbortedBeforeOwner;
    write_record(run_root, &current.seal()?)
}
pub(crate) fn bind_owner(
    run_root: &Path,
    lease: &ProcessLease,
) -> Result<(), ProcessExitWitnessError> {
    let mut current = required(run_root)?;
    if !current.same_operation(&lease.agent_id, lease.spawn_generation, &lease.release_id) {
        return Err(ProcessExitWitnessError::Unresolved);
    }
    match current.phase {
        ProcessExitWitnessPhase::LaunchPrepared => {
            current.process_identity = Some(lease.identity.clone());
            current.phase = ProcessExitWitnessPhase::OwnerBound;
        }
        ProcessExitWitnessPhase::OwnerBound | ProcessExitWitnessPhase::LeasePublished
            if current.matches_lease(lease) => {}
        _ => {
            return Err(ProcessExitWitnessError::Invalid(
                "exact process ownership cannot be rebound".to_string(),
            ));
        }
    }
    write_record(run_root, &current.seal()?)
}
pub(crate) fn mark_lease_published(
    run_root: &Path,
    lease: &ProcessLease,
) -> Result<(), ProcessExitWitnessError> {
    let mut current = required(run_root)?;
    if !current.matches_lease(lease)
        || !matches!(
            current.phase,
            ProcessExitWitnessPhase::OwnerBound | ProcessExitWitnessPhase::LeasePublished
        )
    {
        return Err(ProcessExitWitnessError::Invalid(
            "lease publication does not match an exact bound owner".to_string(),
        ));
    }
    current.phase = ProcessExitWitnessPhase::LeasePublished;
    write_record(run_root, &current.seal()?)
}
/// Backfill an older binary's owner only while its exact process handle or
/// identity observation is held. Never infer ownership from an absent lease.
pub(crate) fn ensure_bound_owner(
    run_root: &Path,
    lease: &ProcessLease,
    publication: LeasePublication,
) -> Result<(), ProcessExitWitnessError> {
    match read(run_root)? {
        Some(mut current) if current.matches_lease(lease) => {
            if current.phase == ProcessExitWitnessPhase::OwnerBound
                && matches!(publication, LeasePublication::Published)
            {
                current.phase = ProcessExitWitnessPhase::LeasePublished;
            }
            // Reconfirm durability without rebinding a recorded exit or requiring
            // two redundant writes for an already proven owner.
            return write_record(run_root, &current.seal()?);
        }
        Some(current) if !current.phase.terminal() => {
            if !current.same_operation(&lease.agent_id, lease.spawn_generation, &lease.release_id) {
                return Err(ProcessExitWitnessError::Unresolved);
            }
        }
        _ => prepare(
            run_root,
            &lease.agent_id,
            lease.spawn_generation,
            &lease.release_id,
        )?,
    }
    bind_owner(run_root, lease)?;
    if matches!(publication, LeasePublication::Published) {
        mark_lease_published(run_root, lease)?;
    }
    Ok(())
}
pub(crate) fn observe(
    run_root: &Path,
    lease: &ProcessLease,
    kind: ProcessExitObservationKind,
    exit: ProcessExit,
    cleanup: ExitCleanup,
) -> Result<DurableProcessExitWitness, ProcessExitWitnessError> {
    observe_inner(run_root, lease, kind, exit, cleanup, None)
}

/// Bind the complete Unix settlement operation in the portable durable journal
/// before publishing its secondary witness. Replays may not remove that binding.
#[cfg(unix)]
pub(crate) fn observe_bridged(
    run_root: &Path,
    lease: &ProcessLease,
    kind: ProcessExitObservationKind,
    exit: ProcessExit,
    cleanup: ExitCleanup,
    bridge: ObservedExitBridge,
) -> Result<DurableProcessExitWitness, ProcessExitWitnessError> {
    observe_inner(run_root, lease, kind, exit, cleanup, Some(bridge))
}

fn observe_inner(
    run_root: &Path,
    lease: &ProcessLease,
    kind: ProcessExitObservationKind,
    exit: ProcessExit,
    cleanup: ExitCleanup,
    bridge: Option<ObservedExitBridge>,
) -> Result<DurableProcessExitWitness, ProcessExitWitnessError> {
    let current = required(run_root)?;
    if !current.matches_lease(lease) {
        return Err(ProcessExitWitnessError::Invalid(
            "exit observation does not bind the exact owner".to_string(),
        ));
    }
    let observed = match current.phase {
        ProcessExitWitnessPhase::OwnerBound | ProcessExitWitnessPhase::LeasePublished => {
            current.observed(kind, exit, cleanup, bridge)?
        }
        ProcessExitWitnessPhase::ExitObserved | ProcessExitWitnessPhase::Completed
            if current.observation_kind == Some(kind)
                && current.exit() == Some(exit)
                && current.cleanup == Some(cleanup)
                && bridge.as_ref().is_none_or(|expected| {
                    current.observed_exit_bridge.as_ref() == Some(expected)
                }) =>
        {
            current
        }
        _ => {
            return Err(ProcessExitWitnessError::Invalid(
                "durable exit facts cannot change during replay".to_string(),
            ));
        }
    };
    write_record(run_root, &observed)?;
    Ok(observed)
}
pub(crate) fn complete(
    run_root: &Path,
    lease: &ProcessLease,
) -> Result<(), ProcessExitWitnessError> {
    let mut current = required(run_root)?;
    if !current.matches_lease(lease)
        || !matches!(
            current.phase,
            ProcessExitWitnessPhase::ExitObserved | ProcessExitWitnessPhase::Completed
        )
    {
        return Err(ProcessExitWitnessError::Invalid(
            "exit completion requires the exact durable observation".to_string(),
        ));
    }
    current.phase = ProcessExitWitnessPhase::Completed;
    write_record(run_root, &current.seal()?)
}
fn required(run_root: &Path) -> Result<DurableProcessExitWitness, ProcessExitWitnessError> {
    read(run_root)?.ok_or_else(|| {
        ProcessExitWitnessError::Invalid("process exit witness is absent".to_string())
    })
}
#[cfg(test)]
#[path = "process_exit_witness_tests.rs"]
mod tests;
