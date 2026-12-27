//! Read two new outcomes from one dedicated terminal ledger. No stage
//! signature, deployment permission or independent labels are created here.
use codex_hepta_learning_artifacts::LearningEvaluationDispositionV1 as Disposition;
use codex_hepta_learning_ledger::AuthenticatedOutcomeRecordV2;
use codex_hepta_learning_ledger::AuthenticatedOutcomeTerminality;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerRecord;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use super::Digest32;
use super::Error;
use super::INVALID;
use super::Observation;
use super::Reply;
use super::Request;
use super::SharedTerminalRuntimeHandleV1;
use super::Snapshot;
use super::Stage;
use super::TerminalCellProfileV1;
use super::require_stage;
use super::terminal_fit_rule_v1;
use crate::NativeTerminalBoundaryV1;
use crate::NativeTerminalCaptureAcknowledgementV1 as Capture;
use crate::NativeTerminalPhysicalStatusV1;

#[path = "learning_panel.rs"]
mod panel;
pub use panel::AgentdTerminalComparisonV1;
pub use panel::AgentdTerminalPanelV1;
pub use panel::AgentdTerminalUseV1;

/// Predeclared run and action. The host is responsible for running the
/// designated model and assigning the same held-out task to the two runs.
pub struct AgentdTerminalProbeV1 {
    pub run: StableId,
    pub action: StableId,
}

/// The next four records must be candidate Decision, candidate Outcome,
/// incumbent Decision and incumbent Outcome. Use a dedicated evaluation
/// interval. Concurrent appends or a missing acknowledgement fail closed.
pub struct AgentdTerminalPairV1 {
    terminal: SharedTerminalRuntimeHandleV1,
    offset: usize,
    predecessor: Digest32,
    context: Digest32,
    expiry: u64,
    agent: StableId,
    objective: Digest32,
    unit: Digest32,
    proposal: AgentdTerminalProbeV1,
    incumbent: AgentdTerminalProbeV1,
}

impl AgentdTerminalPairV1 {
    /// Open at Evaluation dispatch, before either run. The rule accepts
    /// exact-match scores only and retains the incumbent on a tie.
    pub async fn open(
        terminal: &SharedTerminalRuntimeHandleV1,
        frozen: &Snapshot,
        profile: &TerminalCellProfileV1,
        proposal: AgentdTerminalProbeV1,
        incumbent: AgentdTerminalProbeV1,
    ) -> Result<Self, Error> {
        Self::bind(
            terminal,
            frozen,
            profile,
            proposal,
            incumbent,
            Digest32::of_bytes(b"paired-exact-score-strict-win-v1"),
        )
        .await
    }

    #[must_use]
    pub fn actions(&self) -> (&StableId, &StableId) {
        (&self.proposal.action, &self.incumbent.action)
    }

    pub(super) async fn bind(
        terminal: &SharedTerminalRuntimeHandleV1,
        frozen: &Snapshot,
        profile: &TerminalCellProfileV1,
        proposal: AgentdTerminalProbeV1,
        incumbent: AgentdTerminalProbeV1,
        expected: Digest32,
    ) -> Result<Self, Error> {
        require_stage(frozen, Stage::Evaluation)?;
        Self::check_scale(profile, expected)?;
        let request = &frozen.request;
        let Observation::Training { candidate, .. } =
            &frozen.receipts.last().ok_or(INVALID)?.observation
        else {
            return Err(INVALID);
        };
        let lineage = candidate.training_lineage.as_ref().ok_or(INVALID)?;
        if request.evaluation_profile != expected
            || lineage.update_rule != terminal_fit_rule_v1(profile)?
            || profile.objective_digest != request.envelope.objective_digest
            || proposal.run == incumbent.run
            || [&proposal, &incumbent].iter().any(|probe| {
                probe.run == request.source_run_id || !profile.action_ids.contains(&probe.action)
            })
        {
            return Err(INVALID);
        }
        let Reply::Snapshot(ledger) = terminal.call(Request::Snapshot).await? else {
            return Err(INVALID);
        };
        let context = Digest32::of_parts(&[
            b"hepta.terminal.ordered-pair.v1",
            frozen.head_digest.as_array(),
            ledger.head_digest.as_array(),
            request.evaluation_profile.as_array(),
            request
                .selected_bundle
                .digest()
                .map_err(|_| INVALID)?
                .as_array(),
            candidate.digest().map_err(|_| INVALID)?.as_array(),
        ]);
        Ok(Self {
            terminal: terminal.clone(),
            offset: ledger.records().len(),
            predecessor: ledger.head_digest,
            context,
            expiry: request.envelope.expiry_unix_seconds,
            agent: request.agent_id.clone(),
            objective: profile.objective_digest,
            unit: profile.unit_profile_digest,
            proposal,
            incumbent,
        })
    }

    /// Repeated reads do not issue a Decision or append an Outcome. Bind the
    /// evaluator's evidence to the journal head and both signed event pairs.
    pub async fn read_back(
        &self,
        proposal: &Capture,
        incumbent: &Capture,
    ) -> Result<(Disposition, Digest32), Error> {
        for capture in [proposal, incumbent] {
            crate::learning_runtime::confirm_terminal_history(&self.terminal, capture)
                .await
                .map_err(|_| INVALID)?;
        }
        let Reply::Snapshot(ledger) = self.terminal.call(Request::Snapshot).await? else {
            return Err(INVALID);
        };
        let [d1, o1, d2, o2] = ledger.records().get(self.offset..).ok_or(INVALID)? else {
            return Err(INVALID);
        };
        let (left, proposed) = self.score(d1, o1, proposal, &self.proposal)?;
        let (right, baseline) = self.score(d2, o2, incumbent, &self.incumbent)?;
        if d1.predecessor_chain_digest != self.predecessor
            || left.observer_id != right.observer_id
            || left.observer_controller_id != right.observer_controller_id
            || crate::learning_runtime::now_seconds().map_err(|_| INVALID)? >= self.expiry
        {
            return Err(INVALID);
        }
        Self::check_scores(
            self.unit,
            (&self.proposal.action, proposed),
            (&self.incumbent.action, baseline),
        )?;
        let disposition = if proposed > baseline {
            Disposition::Qualified
        } else {
            Disposition::NoUpdate
        };
        let evidence = Digest32::of_parts(&[
            self.context.as_array(),
            d1.event_digest.as_array(),
            o1.event_digest.as_array(),
            d2.event_digest.as_array(),
            o2.event_digest.as_array(),
            ledger.head_digest.as_array(),
        ]);
        Ok((disposition, evidence))
    }

    fn score<'a>(
        &self,
        first: &LedgerRecord,
        last: &'a LedgerRecord,
        capture: &Capture,
        probe: &AgentdTerminalProbeV1,
    ) -> Result<(&'a AuthenticatedOutcomeRecordV2, FixedQ32), Error> {
        Self::score_for(
            first,
            last,
            capture,
            probe,
            &self.agent,
            self.objective,
            self.unit,
        )
    }

    pub(super) fn score_for<'a>(
        first: &LedgerRecord,
        last: &'a LedgerRecord,
        capture: &Capture,
        probe: &AgentdTerminalProbeV1,
        agent: &StableId,
        objective: Digest32,
        unit: Digest32,
    ) -> Result<(&'a AuthenticatedOutcomeRecordV2, FixedQ32), Error> {
        let LedgerEvent::AuthenticatedDecisionV2(decision) = &first.event else {
            return Err(INVALID);
        };
        let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &last.event else {
            return Err(INVALID);
        };
        let binding = &capture.binding;
        let run = &binding.observation;
        let value = outcome.value.ok_or(INVALID)?;
        if first.event_digest != binding.decision_event_digest
            || last.event_digest != capture.append.event_digest
            || decision.episode_id != probe.run
            || decision.selected_candidate_id != probe.action
            || decision.objective_digest != objective
            || run.agent_id.as_str() != agent.as_str()
            || run.run_id != probe.run
            || run.physical_status != NativeTerminalPhysicalStatusV1::Completed
            || run.boundary != NativeTerminalBoundaryV1::Succeeded
            || outcome.episode_id != probe.run
            || outcome.support_digest != binding.outcome_support_digest()?
            || outcome.terminality != AuthenticatedOutcomeTerminality::Terminal
            || outcome.observed_at.is_none()
            || outcome.correction_predecessor.is_some()
            || outcome.unit_profile_digest != unit
        {
            return Err(INVALID);
        }
        Ok((outcome, value))
    }
}
