//! Check a terminal use against the just-settled panel and a separate durable task.
//! This profile binds a stateless tabular checkpoint. The host authenticates the
//! observer and owns the files, assignment, authority and actual model execution.
use codex_hepta_learning_artifacts::CellStatePartitionV1;
use codex_hepta_learning_artifacts::LearningIterationCoordinatorV1 as Coordinator;
use codex_hepta_learning_artifacts::LearningIterationObservationV1 as Observation;
use codex_hepta_learning_artifacts::LearningIterationReceiptV1 as Receipt;
use codex_hepta_learning_artifacts::LearningIterationStageV1 as Stage;

use super::AgentdTerminalPairV1;
use super::AgentdTerminalPanelV1;
use super::AgentdTerminalProbeV1;
use super::Capture;
use super::Digest32;
use super::Disposition;
use super::Error;
use super::FixedQ32;
use super::INVALID;
use super::LedgerEvent;
use super::Reply;
use super::Request;
use super::SharedTerminalRuntimeHandleV1;
use super::Snapshot;
use super::StableId;
use crate::learning_terminal::require_stage;

#[path = "learning_use_restart.rs"]
mod restart;

/// The caller obtains this handle before running the next task. A busy
/// ledger cannot be reinterpreted as a dedicated use of the selected model.
pub struct AgentdTerminalUseV1<'a> {
    terminal: &'a SharedTerminalRuntimeHandleV1,
    unit: Digest32,
    probe: AgentdTerminalProbeV1,
    offset: usize,
    predecessor: Digest32,
    frozen: Snapshot,
    selected: Digest32,
    retained: bool,
}

impl AgentdTerminalPanelV1 {
    /// Derive the requested action from the same two checked heads used in B.
    /// The persisted selection is the 32-byte selected compatibility digest.
    pub async fn open_next_use(
        &self,
        frozen: &Snapshot,
        captures: &[[Capture; 2]],
        run: StableId,
        selection: &[u8],
    ) -> Result<AgentdTerminalUseV1<'_>, Error> {
        require_stage(frozen, Stage::NextUse)?;
        let state = Coordinator::from_snapshot(frozen.clone()).map_err(|_| INVALID)?;
        let bundle = state.next_task_bundle().ok_or(INVALID)?;
        let digest = bundle.digest().map_err(|_| INVALID)?;
        let retained = bundle == &frozen.request.selected_bundle;
        let Some(Observation::Selection {
            candidate_bundle,
            selection_digest,
        }) = frozen.receipts.last().map(|r| &r.observation)
        else {
            return Err(INVALID);
        };
        if *candidate_bundle != digest
            || digest.as_array() != selection
            || *selection_digest != Digest32::of_bytes(selection)
            || run == frozen.request.source_run_id
        {
            return Err(INVALID);
        }
        let evaluation = frozen
            .receipts
            .iter()
            .find(|r| r.observation.stage() == Stage::Evaluation)
            .ok_or(INVALID)?;
        let (disposition, evidence) = self.read_back(captures).await?;
        let Observation::Evaluation {
            disposition: observed,
            ..
        } = &evaluation.observation
        else {
            return Err(INVALID);
        };
        if evaluation.predecessor != self.evaluation_head
            || evaluation.evidence_digest != evidence
            || *observed != disposition
            || retained != (disposition == Disposition::NoUpdate)
        {
            return Err(INVALID);
        }
        let predecessor = captures.last().ok_or(INVALID)?[1].append.chain_digest;
        let Reply::Snapshot(ledger) = self.window.terminal.call(Request::Snapshot).await? else {
            return Err(INVALID);
        };
        let offset = self.window.offset + 4 * self.plan.len();
        if ledger.records().len()!=offset || ledger.head_digest!=predecessor ||
            ledger.records().iter().any(|r| {
                matches!(&r.event,LedgerEvent::AuthenticatedDecisionV2(d) if d.episode_id==run)
                    || matches!(&r.event,LedgerEvent::AuthenticatedOutcomeV2(o) if o.episode_id==run)
            }) {
            return Err(INVALID);
        }
        let (candidate, parent) = self.actions();
        Ok(AgentdTerminalUseV1 {
            terminal: &self.window.terminal,
            unit: self.window.unit,
            probe: AgentdTerminalProbeV1 {
                run,
                action: if retained {
                    parent.clone()
                } else {
                    candidate.clone()
                },
            },
            offset,
            predecessor,
            frozen: frozen.clone(),
            selected: digest,
            retained,
        })
    }
}

impl AgentdTerminalUseV1<'_> {
    #[must_use]
    pub fn action(&self) -> &StableId {
        &self.probe.action
    }

    /// Compare a designated observer's receipt with a witnessed decision and
    /// outcome. Neither this method nor a retry can execute another task.
    pub async fn verify_receipt(
        &self,
        capture: &Capture,
        checkpoint: &[u8],
        cutover: Option<&[u8]>,
        receipt: &Receipt,
    ) -> Result<(), Error> {
        let request = &self.frozen.request;
        if receipt.operation_id != request.operation_id
            || receipt.predecessor != self.frozen.head_digest
            || receipt.actor_id != *self.frozen.owners.owner(Stage::NextUse)
            || receipt.evidence_digest != capture.append.chain_digest
            || checkpoint.len() != 64
            || &checkpoint[..32] != self.selected.as_array()
            || &checkpoint[32..] != capture.append.event_digest.as_array()
        {
            return Err(INVALID);
        }
        let state_partition = CellStatePartitionV1 {
            principal_id: request.principal_id.clone(),
            agent_id: request.agent_id.clone(),
            cell_id: request.cell_id.clone(),
            run_id: self.probe.run.clone(),
        };
        let checkpoint_digest = Digest32::of_bytes(checkpoint);
        let selection_digest = Digest32::of_bytes(self.selected.as_array());
        let committed_step_receipt = capture.append.event_digest;
        let expected = if self.retained {
            if cutover.is_some() {
                return Err(INVALID);
            }
            Observation::RetainedModelNextUse {
                retained_bundle: self.selected,
                state_partition,
                checkpoint_digest,
                selection_digest,
                committed_step_receipt,
                task_owner_publication: capture.append.chain_digest,
            }
        } else {
            let change = cutover.ok_or(INVALID)?;
            let old = request.selected_bundle.digest().map_err(|_| INVALID)?;
            if change.len() != 64
                || &change[..32] != old.as_array()
                || &change[32..] != self.selected.as_array()
            {
                return Err(INVALID);
            }
            Observation::NextUse {
                candidate_bundle: self.selected,
                state_partition,
                checkpoint_digest,
                selection_digest,
                committed_step_receipt,
                state_cutover_receipt: Digest32::of_bytes(change),
            }
        };
        if receipt.observation != expected {
            return Err(INVALID);
        }
        crate::learning_runtime::confirm_terminal_history(self.terminal, capture)
            .await
            .map_err(|_| INVALID)?;
        let Reply::Snapshot(ledger) = self.terminal.call(Request::Snapshot).await? else {
            return Err(INVALID);
        };
        let [decision, outcome] = ledger.records().get(self.offset..).ok_or(INVALID)? else {
            return Err(INVALID);
        };
        let LedgerEvent::AuthenticatedDecisionV2(generated) = &decision.event else {
            return Err(INVALID);
        };
        let (observed, value) = AgentdTerminalPairV1::score_for(
            decision,
            outcome,
            capture,
            &self.probe,
            &request.agent_id,
            request.envelope.objective_digest,
            self.unit,
        )?;
        if decision.predecessor_chain_digest != self.predecessor
            || outcome.predecessor_chain_digest != decision.chain_digest
            || outcome.chain_digest != ledger.head_digest
            || capture.append.chain_digest != ledger.head_digest
            || (value != FixedQ32::ONE && value != FixedQ32::ZERO)
            || observed.observer_controller_id == generated.generator_controller_id
            || observed.observer_id == generated.generator_id
            || observed.observer_signing_key_digest == generated.generator_signing_key_digest
            || crate::learning_runtime::now_seconds().map_err(|_| INVALID)?
                >= request.envelope.expiry_unix_seconds
        {
            return Err(INVALID);
        }
        Ok(())
    }
}
