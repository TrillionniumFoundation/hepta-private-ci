//! Publish the current durable terminal intent through the original owner.
//! Recovery never creates a physical turn permit or sends a superseded intent.

use std::future::Future;

use codex_hepta_agentd::AgentRunPhase;
use codex_hepta_agentd::AgentRunReceipt;
use codex_hepta_agentd::AgentdClient;
use codex_hepta_agentd::CodexEffectBinding;
use codex_hepta_agentd::CodexEffectDecision;
use codex_hepta_agentd::CodexEffectReceipt;
use codex_hepta_agentd::CodexRunRevisionReceipt;
use codex_hepta_agentd::CodexRunRevisionWinner;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
use codex_hepta_infer_core::durable_control::native::NativeTerminalOwnerBinding;
use codex_hepta_infer_core::durable_control::native::NativeTerminalPublication;
use codex_hepta_infer_core::durable_control::native::NativeTerminalPublicationPhase;

use super::AppServerModelDriver;
use super::RPC_TIMEOUT;
use super::Result;
use super::control_backend::NativeRunControl;

#[path = "native_terminal_journal.rs"]
mod journal;
#[path = "native_terminal_receipt.rs"]
mod receipts;
#[path = "native_terminal_recovery.rs"]
mod recovery;
use journal::TerminalJournal;
use receipts::acknowledged_digest;
pub(super) use receipts::ensure_capture_qualified;
pub(super) use receipts::ensure_outcome_qualified;
pub(super) use receipts::ensure_returnable;
use receipts::validate_history;
use receipts::validate_owner_receipt;
use receipts::wire_phase;

// One recovered Enter, at most two owner State winners, and up to two notice
// ACKs fit this bound. Concurrent newer observations remain durable for retry.
const MAX_PUBLICATION_STEPS: usize = 6;
const RECONCILIATION_NEEDED: &str =
    "native terminal publication requires an exact durable owner transition; no replay";

/// Private authenticated-transport seam. Implementations return observations;
/// neither this port nor its test implementation can issue a physical permit.
trait TerminalOwnerPort: Sync {
    fn status<'a>(
        &'a self,
        run_id: &'a str,
    ) -> impl Future<Output = Result<Option<AgentRunReceipt>>> + Send + 'a;
    fn effect_status(
        &self,
        binding: CodexEffectBinding,
    ) -> impl Future<Output = Result<Option<CodexEffectReceipt>>> + Send;
    fn revision_status(
        &self,
        binding: CodexEffectBinding,
        expected_revision: u64,
    ) -> impl Future<Output = Result<Option<CodexRunRevisionReceipt>>> + Send;
    fn observe<'a>(
        &'a self,
        run_id: &'a str,
        expected_revision: u64,
        phase: AgentRunPhase,
        terminal_observed: bool,
    ) -> impl Future<Output = Result<AgentRunReceipt>> + Send + 'a;
}

impl TerminalOwnerPort for AgentdClient {
    async fn status<'a>(&'a self, run_id: &'a str) -> Result<Option<AgentRunReceipt>> {
        Ok(self.run_status(run_id.to_string()).await?)
    }

    async fn effect_status(
        &self,
        binding: CodexEffectBinding,
    ) -> Result<Option<CodexEffectReceipt>> {
        Ok(self.run_effect_status(binding).await?)
    }

    async fn revision_status(
        &self,
        binding: CodexEffectBinding,
        expected_revision: u64,
    ) -> Result<Option<CodexRunRevisionReceipt>> {
        Ok(self.run_revision_status(binding, expected_revision).await?)
    }

    async fn observe<'a>(
        &'a self,
        run_id: &'a str,
        expected_revision: u64,
        phase: AgentRunPhase,
        terminal_observed: bool,
    ) -> Result<AgentRunReceipt> {
        Ok(self
            .run_observe_terminal(
                run_id.to_string(),
                expected_revision,
                phase,
                terminal_observed,
            )
            .await?)
    }
}

impl AppServerModelDriver {
    pub(super) async fn finish_terminal_publication(
        &self,
        control: &mut NativeRunControl<'_>,
        request_id: &str,
    ) -> Result<NativeRunRecord> {
        let current = read_record(control, request_id).await?;
        if current.terminal_owner.is_none() {
            return Ok(current);
        }
        let owner = AgentdClient::new(
            self.config.agentd_socket.clone(),
            self.config.agent_id.clone(),
            self.config.generation,
        )?;
        drive_publication(control, request_id, &owner).await
    }
}

async fn read_record(control: &impl TerminalJournal, request_id: &str) -> Result<NativeRunRecord> {
    control
        .read(request_id)
        .await?
        .ok_or_else(|| "missing native terminal publication record".into())
}

async fn bounded<T>(future: impl Future<Output = Result<T>>) -> Result<T> {
    tokio::time::timeout(RPC_TIMEOUT, future)
        .await
        .map_err(|_| "terminal owner observation timed out")?
}

async fn recover_entered_owner(
    control: &mut impl TerminalJournal,
    request_id: &str,
    prepared: &NativeTerminalOwnerBinding,
    owner: &impl TerminalOwnerPort,
) -> Result<()> {
    let binding = super::pre_effect::wire_binding(&prepared.owner);
    let entered = bounded(owner.effect_status(binding.clone()))
        .await?
        .ok_or(RECONCILIATION_NEEDED)?;
    if entered.binding != binding
        || entered.decision != CodexEffectDecision::Entered
        || entered.reason.is_some()
        || !entered.idempotent
        || binding.expected_revision.checked_add(/*rhs*/ 1) != Some(entered.owner_revision)
    {
        return Err("cold recovery has no exact durable Enter receipt".into());
    }
    let current = bounded(owner.status(&binding.run_id))
        .await?
        .ok_or(RECONCILIATION_NEEDED)?;
    validate_owner_receipt(prepared, &current)?;
    if current.revision < entered.owner_revision
        || matches!(
            current.phase,
            AgentRunPhase::Admitted | AgentRunPhase::ContextAttached
        )
    {
        return Err("cold owner status is inconsistent with the durable Enter receipt".into());
    }
    let mut verified = prepared.clone();
    verified.effect_entered = true;
    // Never advance to a higher current head here. Any intervening State
    // winner must be proved from history after the first local observation.
    verified.owner_revision = entered.owner_revision;
    control.bind(request_id, verified).await?;
    Ok(())
}

async fn note_failure(
    control: &mut impl TerminalJournal,
    request_id: &str,
    expected: &NativeTerminalPublication,
    classification: &str,
) -> Result<()> {
    let current = read_record(control, request_id).await?;
    if let Some(notice) = current.terminal_publication
        && notice.pending()
        && notice.publication_digest == expected.publication_digest
        && notice.owner == expected.owner
    {
        let bytes = serde_json::to_vec(&(
            "hepta.native.terminal-publication-failure.v1",
            classification,
        ))?;
        let digest = super::control::digest(&bytes);
        control
            .failed(request_id, &notice.publication_digest, &digest)
            .await?;
    }
    Ok(())
}

async fn apply_history(
    control: &mut impl TerminalJournal,
    request_id: &str,
    queried: &NativeTerminalPublication,
    history: &CodexRunRevisionReceipt,
) -> Result<()> {
    validate_history(queried, history)?;
    let current = read_record(control, request_id).await?;
    let notice = current
        .terminal_publication
        .as_ref()
        .ok_or(RECONCILIATION_NEEDED)?;
    if !notice.pending() || notice.owner != queried.owner {
        // Another writer advanced the local record. The next iteration checks
        // its own exact pending identity, not this older response.
        return Ok(());
    }
    validate_history(notice, history)?;
    match history.winner {
        CodexRunRevisionWinner::State => {
            let winner = receipts::state_winner(notice, history)?;
            control
                .state(request_id, &notice.publication_digest, winner)
                .await?;
        }
        CodexRunRevisionWinner::Observation { .. } => {
            let digest = acknowledged_digest(notice, &history.receipt)?;
            control
                .ack(request_id, &digest, history.receipt.revision)
                .await?;
        }
    }
    Ok(())
}

async fn apply_reply(
    control: &mut impl TerminalJournal,
    request_id: &str,
    sent: &NativeTerminalPublication,
    receipt: &AgentRunReceipt,
) -> Result<()> {
    validate_owner_receipt(&sent.owner, receipt)?;
    if sent.owner.owner_revision.checked_add(/*rhs*/ 1) != Some(receipt.revision)
        || receipt.phase != wire_phase(sent.phase)
        || receipt.terminal_observed != sent.terminal_observed
    {
        return Err("terminal RPC reply did not acknowledge the exact request".into());
    }
    let current = read_record(control, request_id).await?;
    let notice = current
        .terminal_publication
        .as_ref()
        .ok_or(RECONCILIATION_NEEDED)?;
    if !notice.pending() || notice.owner != sent.owner {
        return Ok(());
    }
    // A late qualification loss may have replaced the in-flight current
    // intent. Only its retained exact digest can record the historical ACK.
    let digest = acknowledged_digest(notice, receipt)?;
    control.ack(request_id, &digest, receipt.revision).await?;
    Ok(())
}

async fn drive_publication(
    control: &mut impl TerminalJournal,
    request_id: &str,
    owner: &impl TerminalOwnerPort,
) -> Result<NativeRunRecord> {
    for _ in 0..MAX_PUBLICATION_STEPS {
        let current = read_record(control, request_id).await?;
        let Some(retained) = &current.terminal_owner else {
            return Ok(current);
        };
        if !retained.effect_entered {
            recover_entered_owner(control, request_id, retained, owner).await?;
            continue;
        }
        let Some(notice) = current.terminal_publication.as_ref() else {
            // No provider observation exists yet. A caller may now reconcile
            // that physical fact, but this path never creates a turn/start.
            return Ok(current);
        };
        if !notice.pending() {
            return Ok(current);
        }
        let query = owner.revision_status(
            super::pre_effect::wire_binding(&notice.owner.owner),
            notice.owner.owner_revision,
        );
        let history = match bounded(query).await {
            Ok(value) => value,
            Err(error) => {
                note_failure(control, request_id, notice, "revision-query-failed").await?;
                return Err(error);
            }
        };
        if let Some(history) = history {
            if let Err(error) = apply_history(control, request_id, notice, &history).await {
                note_failure(control, request_id, notice, "invalid-revision-history").await?;
                return Err(error);
            }
            continue;
        }

        // None is not proof of absence. Sending this exact persisted request
        // relies on Agentd's durable exact-request CAS/replay contract. Re-read
        // before the RPC so a known superseded success is never retransmitted.
        let refreshed = read_record(control, request_id).await?;
        if refreshed.terminal_publication.as_ref() != Some(notice) {
            continue;
        }
        let delivered = bounded(owner.observe(
            &notice.owner.owner.run_id,
            notice.owner.owner_revision,
            wire_phase(notice.phase),
            notice.terminal_observed,
        ))
        .await;
        match delivered {
            Ok(receipt) => {
                if let Err(error) = apply_reply(control, request_id, notice, &receipt).await {
                    note_failure(control, request_id, notice, "invalid-terminal-reply").await?;
                    return Err(error);
                }
            }
            Err(_) => {
                // A lost reply can be resolved only by the immutable winner,
                // never by accepting a newer current-head revision as an ACK.
                let query = owner.revision_status(
                    super::pre_effect::wire_binding(&notice.owner.owner),
                    notice.owner.owner_revision,
                );
                let history = match bounded(query).await {
                    Ok(Some(value)) => value,
                    Ok(None) | Err(_) => {
                        note_failure(control, request_id, notice, "terminal-delivery-unresolved")
                            .await?;
                        return Err(RECONCILIATION_NEEDED.into());
                    }
                };
                if let Err(error) = apply_history(control, request_id, notice, &history).await {
                    note_failure(control, request_id, notice, "invalid-delivery-history").await?;
                    return Err(error);
                }
            }
        }
    }
    let current = read_record(control, request_id).await?;
    if let Some(notice) = &current.terminal_publication
        && notice.pending()
    {
        note_failure(control, request_id, notice, "publication-drain-bound").await?;
        return Err(RECONCILIATION_NEEDED.into());
    }
    Ok(current)
}

#[cfg(test)]
#[path = "native_terminal_publication_tests.rs"]
mod tests;
