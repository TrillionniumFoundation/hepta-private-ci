//! Accept only a process exit already proved by the current owned-exit protocol.

use std::path::Path;

use codex_hepta_contracts::AgentId;

use super::RestartLineageError;
use super::RestartLineagePhase;
use super::RestartProcessWitness;
use super::begin;
use super::bind_replacement;
use super::complete;
use super::mark_predecessor_exited;
use super::read;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum RestartExitRole {
    PredecessorExited,
    ReplacementExited,
    Cancelled,
}

pub(crate) fn observe_exact_process_exit(
    run_root: &Path,
    agent_id: &AgentId,
    window_started_unix_ms: u64,
    attempt: u32,
    process: &RestartProcessWitness,
) -> Result<RestartExitRole, RestartLineageError> {
    let lineage = match read(run_root)? {
        Some(lineage) if lineage.same_operation(window_started_unix_ms, attempt) => lineage,
        Some(lineage) if !lineage.terminal() => {
            return Err(RestartLineageError::Invalid(
                "process exit differs from the unresolved restart operation".to_string(),
            ));
        }
        _ => {
            // Older canonical claims have no sidecar. Retaining the exact
            // exiting process as predecessor is the conservative migration.
            begin(
                run_root,
                agent_id,
                window_started_unix_ms,
                attempt,
                Some(process.clone()),
            )?;
            read(run_root)?.ok_or_else(|| {
                RestartLineageError::Invalid("restart lineage disappeared after begin".to_string())
            })?
        }
    };
    if lineage.agent_id != *agent_id {
        return Err(RestartLineageError::Invalid(
            "process exit belongs to another Agent".to_string(),
        ));
    }
    if lineage.phase == RestartLineagePhase::Cancelled {
        return Ok(RestartExitRole::Cancelled);
    }
    if lineage.predecessor.as_ref() == Some(process)
        && matches!(
            lineage.phase,
            RestartLineagePhase::PredecessorOwned | RestartLineagePhase::ReplacementPending
        )
    {
        // This remains idempotent when publication became visible before its
        // ACK failed; a retry must not misclassify the same exited predecessor.
        mark_predecessor_exited(run_root, agent_id, process)?;
        return Ok(RestartExitRole::PredecessorExited);
    }
    if lineage.phase == RestartLineagePhase::ReplacementPending {
        bind_replacement(
            run_root,
            agent_id,
            window_started_unix_ms,
            attempt,
            process.clone(),
        )?;
    } else if lineage.replacement.as_ref() != Some(process)
        || !matches!(
            lineage.phase,
            RestartLineagePhase::ReplacementStarted | RestartLineagePhase::Completed
        )
    {
        return Err(RestartLineageError::Invalid(
            "process exit does not belong to this restart replacement".to_string(),
        ));
    }
    // Actual acquisition followed by exact exit consumes the attempt even when
    // the child never became healthy. It is not authority to spawn it twice.
    complete(run_root, agent_id, process)?;
    Ok(RestartExitRole::ReplacementExited)
}

pub(crate) fn unobserved_predecessor(
    run_root: &Path,
    agent_id: &AgentId,
    window_started_unix_ms: u64,
    attempt: u32,
) -> Result<Option<RestartProcessWitness>, RestartLineageError> {
    let Some(lineage) = read(run_root)? else {
        return Ok(None);
    };
    if lineage.agent_id != *agent_id
        || (!lineage.same_operation(window_started_unix_ms, attempt) && !lineage.terminal())
    {
        return Err(RestartLineageError::Invalid(
            "pending restart differs from its exact predecessor operation".to_string(),
        ));
    }
    Ok((lineage.phase == RestartLineagePhase::PredecessorOwned)
        .then_some(lineage.predecessor)
        .flatten())
}
