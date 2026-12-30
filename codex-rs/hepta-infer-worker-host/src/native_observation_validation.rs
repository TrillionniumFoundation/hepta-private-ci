//! Preserve normalized terminal boundaries and exact recovery assignments.
//!
//! These checks do not create owner authority or an App Server receipt. The
//! caller still obtains the opaque receipt and uses the existing Agentd write.

use codex_app_server_protocol::Turn;
use codex_hepta_agentd::AgentRunPhase;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
use codex_hepta_types::Digest32;

use super::NativeBoundaryStatus;
use super::NativeOwnerAuthority;
use super::NativeRunOutput;
use super::NativeRunStatus;
use super::Result;

pub(super) fn intelligence_terminal_phase(output: &NativeRunOutput) -> Result<AgentRunPhase> {
    if !output.terminal_observed
        || output.owner_authority != NativeOwnerAuthority::ObservedReady
        || output.codex_terminal_correlation_digest.is_none()
    {
        return Err("intelligence terminal publication requires exact observed correlation and current owner authority".into());
    }
    if output.status == NativeRunStatus::Indeterminate {
        return Err("cannot commit a nonterminal intelligence observation".into());
    }
    let correlation: Digest32 = output
        .codex_terminal_correlation_digest
        .as_deref()
        .ok_or("intelligence terminal publication requires exact correlation")?
        .parse()?;
    if correlation.is_zero() {
        return Err("intelligence terminal correlation is zero".into());
    }

    // A late provider completion cannot clear a local cancellation, timeout,
    // or quarantine. Only the fully normalized success boundary publishes it.
    match output.boundary_status {
        NativeBoundaryStatus::Succeeded if output.succeeded() => Ok(AgentRunPhase::Succeeded),
        NativeBoundaryStatus::Failed
        | NativeBoundaryStatus::TimedOut
        | NativeBoundaryStatus::Quarantined => Ok(AgentRunPhase::Failed),
        NativeBoundaryStatus::Interrupted | NativeBoundaryStatus::Cancelled => {
            Ok(AgentRunPhase::Cancelled)
        }
        NativeBoundaryStatus::Succeeded | NativeBoundaryStatus::Indeterminate => {
            Err("durable native terminal has no valid local terminal boundary".into())
        }
    }
}

/// Bind the complete observed provider terminal without changing its identity.
pub(super) fn native_provider_terminal_digest_v1(output: &NativeRunOutput) -> Result<Digest32> {
    if !output.terminal_observed {
        return Err("provider observation is not terminal".into());
    }
    let mut bytes = b"hepta.runtime.codex.native-terminal.v1\0".to_vec();
    bytes.extend_from_slice(&serde_json::to_vec(output)?);
    Ok(Digest32::of_bytes(&bytes))
}

pub(super) fn reconciled_turn<'a>(
    record: &NativeRunRecord,
    turns: &'a [Turn],
    turn_id: &str,
) -> Result<&'a Turn> {
    let mut matching_turns = turns.iter().filter(|turn| turn.id == turn_id);
    let turn = matching_turns
        .next()
        .ok_or("reconciled terminal receipt turn disappeared")?;
    if matching_turns.next().is_some() {
        return Err("reconciled terminal receipt has an ambiguous turn identity".into());
    }
    if record
        .turn_id
        .as_deref()
        .is_some_and(|id| id != turn.id.as_str())
    {
        return Err("reconciled turn does not match the durable turn identity".into());
    }
    let dispatch = record
        .dispatch
        .as_ref()
        .ok_or("missing durable dispatch binding")?;
    if let Some(previous) = &record.observation
        && (previous.thread_id != dispatch.thread_id
            || previous.model != record.request.model
            || previous.model_provider != dispatch.model_provider
            || (!previous.turn_id.is_empty() && previous.turn_id != turn.id)
            || (previous.turn_id.is_empty() && previous.observed_output_tokens.is_some()))
    {
        return Err("prior native observation does not match the reconciled assignment".into());
    }
    Ok(turn)
}

#[cfg(test)]
#[path = "native_observation_validation_tests.rs"]
mod tests;
