//! Validate authenticated Agentd history against the locally retained owner.
//! Extra snapshot digests are validated as identities; only Agentd's durable
//! Decision can bind values which the original Worker handoff never contained.

use super::*;
use codex_hepta_agentd::CodexRunRevisionWinner;
use codex_hepta_infer_core::durable_control::native::NativeTerminalOwnerState;
use codex_hepta_infer_core::durable_control::native::NativeTerminalStateWinner;
use codex_hepta_types::Digest32;

pub(super) fn wire_phase(phase: NativeTerminalPublicationPhase) -> AgentRunPhase {
    match phase {
        NativeTerminalPublicationPhase::Succeeded => AgentRunPhase::Succeeded,
        NativeTerminalPublicationPhase::Failed => AgentRunPhase::Failed,
        NativeTerminalPublicationPhase::Cancelled => AgentRunPhase::Cancelled,
        NativeTerminalPublicationPhase::Indeterminate => AgentRunPhase::Indeterminate,
    }
}

pub(super) fn validate_owner_receipt(
    owner: &NativeTerminalOwnerBinding,
    receipt: &AgentRunReceipt,
) -> Result<()> {
    let terminal = matches!(
        receipt.phase,
        AgentRunPhase::Cancelled | AgentRunPhase::Succeeded | AgentRunPhase::Failed
    );
    let cancelling = receipt.phase == AgentRunPhase::Cancelling;
    if receipt.run_id != owner.owner.run_id
        || receipt.generation != owner.owner.generation
        || receipt.context_digest.as_deref() != Some(owner.owner.context_digest.as_str())
        || receipt.compilation_receipt_digest.as_deref()
            != Some(owner.owner.compilation_receipt_digest.as_str())
        || receipt.authority_epoch != owner.authority_epoch
        || receipt.fence_digest != owner.fence_digest
        || receipt.deadline_ms != owner.deadline_ms
        || receipt.revision == 0
        || receipt.terminal_observed != terminal
        || receipt.cancel_ack_deadline_ms.is_some() != cancelling
        || receipt.cancel_ack_deadline_ms == Some(0)
        || (cancelling && receipt.cancel_reason.is_none())
        || (receipt.phase == AgentRunPhase::Dispatched && receipt.cancel_reason.is_some())
        || receipt.cancel_reason.as_ref().is_some_and(|reason| {
            reason.trim().is_empty() || reason.len() > 512 || reason.contains('\0')
        })
    {
        return Err("terminal receipt does not match the retained full owner".into());
    }
    Ok(())
}

pub(super) fn validate_history(
    notice: &NativeTerminalPublication,
    value: &CodexRunRevisionReceipt,
) -> Result<()> {
    let owner = &notice.owner;
    validate_owner_receipt(owner, &value.receipt)?;
    if value.binding != super::super::pre_effect::wire_binding(&owner.owner)
        || value.expected_revision != owner.owner_revision
        || owner.owner_revision.checked_add(/*rhs*/ 1) != Some(value.receipt.revision)
        || !value.receipt.idempotent
        || value.incarnation == 0
        || value.owner.run_id != owner.owner.run_id
        || value.owner.generation != owner.owner.generation
        || value.owner.authority_epoch != owner.authority_epoch
        || value.owner.fence_digest != owner.fence_digest
        || value.owner.deadline_ms != owner.deadline_ms
    {
        return Err("terminal revision history does not match the original owner".into());
    }
    // These four values are from the authenticated original Decision. The
    // compiled effect request digest is a different identity and is not used
    // as an invented expected value for the admission snapshot.
    for text in [
        &value.owner.request_digest,
        &value.owner.objective_digest,
        &value.owner.body_digest,
        &value.owner.artifact_set_digest,
    ] {
        if text.parse::<Digest32>()?.is_zero() {
            return Err("terminal revision history has a zero snapshot digest".into());
        }
    }
    let matches_winner = match value.winner {
        CodexRunRevisionWinner::State => {
            !value.receipt.terminal_observed
                && matches!(
                    value.receipt.phase,
                    AgentRunPhase::Cancelling | AgentRunPhase::Indeterminate
                )
        }
        CodexRunRevisionWinner::Observation {
            phase,
            terminal_observed,
        } => {
            value.receipt.phase == phase
                && value.receipt.terminal_observed == terminal_observed
                && if terminal_observed {
                    matches!(
                        phase,
                        AgentRunPhase::Succeeded | AgentRunPhase::Failed | AgentRunPhase::Cancelled
                    )
                } else {
                    phase == AgentRunPhase::Indeterminate
                }
        }
    };
    if !matches_winner {
        return Err("terminal revision winner has an inconsistent receipt".into());
    }
    Ok(())
}

pub(super) fn acknowledged_digest(
    notice: &NativeTerminalPublication,
    receipt: &AgentRunReceipt,
) -> Result<String> {
    validate_owner_receipt(&notice.owner, receipt)?;
    if notice.owner.owner_revision.checked_add(/*rhs*/ 1) != Some(receipt.revision) {
        return Err("terminal acknowledgement did not win the exact revision".into());
    }
    if receipt.phase == wire_phase(notice.phase)
        && receipt.terminal_observed == notice.terminal_observed
    {
        return Ok(notice.publication_digest.clone());
    }
    if let Some(old) = &notice.superseded_terminal
        && receipt.phase == wire_phase(old.phase)
        && receipt.terminal_observed == old.terminal_observed
    {
        // Historical delivery does not restore the current success qualifier.
        return Ok(old.publication_digest.clone());
    }
    Err("terminal acknowledgement does not match either retained intent".into())
}

pub(super) fn state_winner(
    notice: &NativeTerminalPublication,
    history: &CodexRunRevisionReceipt,
) -> Result<NativeTerminalStateWinner> {
    validate_history(notice, history)?;
    if history.winner != CodexRunRevisionWinner::State {
        return Err("an observation winner is not an owner state transition".into());
    }
    let phase = match history.receipt.phase {
        AgentRunPhase::Cancelling => NativeTerminalOwnerState::Cancelling,
        AgentRunPhase::Indeterminate => NativeTerminalOwnerState::Indeterminate,
        _ => return Err("unsupported nonterminal owner state".into()),
    };
    let evidence = serde_json::to_vec(&("hepta.native.terminal-state-winner.v1", history))?;
    Ok(NativeTerminalStateWinner {
        owner: notice.owner.clone(),
        resulting_revision: history.receipt.revision,
        phase,
        receipt_digest: super::super::control::digest(&evidence),
    })
}

/// Check the durable result again after all asynchronous publication work.
/// Provider facts stay in the journal when delivery or qualification is lost.
pub(in super::super) fn ensure_returnable(record: &NativeRunRecord) -> Result<()> {
    if record.terminal_owner.is_none() {
        return Ok(());
    }
    let notice = record
        .terminal_publication
        .as_ref()
        .ok_or(RECONCILIATION_NEEDED)?;
    if notice.pending()
        || notice.acknowledged_digest.as_deref() != Some(notice.publication_digest.as_str())
    {
        return Err(RECONCILIATION_NEEDED.into());
    }
    let output = record.observation.as_ref().ok_or(RECONCILIATION_NEEDED)?;
    if output.succeeded() {
        if notice.phase != NativeTerminalPublicationPhase::Succeeded
            || !notice.terminal_observed
            || notice.qualification_lost
            || notice.basis.owner_state_advanced
        {
            return Err("provider success is not qualified by the durable owner outcome".into());
        }
    } else if notice.terminal_observed {
        let phase = super::super::validation::intelligence_terminal_phase(output)?;
        if phase != wire_phase(notice.phase) {
            return Err("provider terminal is not qualified by the durable owner outcome".into());
        }
    } else if notice.phase != NativeTerminalPublicationPhase::Indeterminate
        || notice.qualification_lost
    {
        return Err("nonterminal provider observation has a different owner outcome".into());
    }
    Ok(())
}

/// An unresolved owner can still accompany a conservative, non-success
/// provider fact. That fact is not a terminal outcome certificate.
pub(in super::super) fn ensure_outcome_qualified(record: &NativeRunRecord) -> Result<()> {
    ensure_returnable(record)?;
    let notice = record
        .terminal_publication
        .as_ref()
        .ok_or(RECONCILIATION_NEEDED)?;
    let output = record.observation.as_ref().ok_or(RECONCILIATION_NEEDED)?;
    if !notice.terminal_observed
        || wire_phase(notice.phase)
            != super::super::validation::intelligence_terminal_phase(output)?
    {
        return Err("provider fact is not an acknowledged terminal owner outcome".into());
    }
    Ok(())
}

/// Learning and material capture also exclude a resolved external State race.
pub(in super::super) fn ensure_capture_qualified(record: &NativeRunRecord) -> Result<()> {
    if record.terminal_owner.is_none() {
        return Ok(());
    }
    ensure_outcome_qualified(record)?;
    if record
        .terminal_publication
        .as_ref()
        .is_some_and(|notice| notice.basis.owner_state_advanced || notice.qualification_lost)
    {
        return Err("terminal owner state does not qualify a new capture".into());
    }
    Ok(())
}
