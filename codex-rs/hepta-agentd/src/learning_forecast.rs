//! Pre-outcome comparison on a distinct signed episode. Both forecasts refer
//! to the same selected action. Nothing here authorizes an alternative effect.
use codex_hepta_bellman_operator::LoadedTabularOperatorV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_learning_artifacts::LearningEvaluationDispositionV1 as Disposition;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use super::AgentdSelectedForecastV1;
use super::AgentdTerminalPairV1;
use super::AgentdTerminalProbeV1;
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
use super::encode_tabular_payload_v1;
use super::require_stage;
use super::selected_forecast_evaluation_v1;
use super::selected_forecast_rule_v1;
use crate::IntuitionPolicyLearningSink;
use crate::NativeTerminalCaptureAcknowledgementV1 as Capture;
use crate::PreparedAgentdIntuitionDecisionV3;
use crate::learning_runtime::confirm_terminal_history;
use crate::learning_runtime::now_seconds;

#[path = "learning_forecast_bank.rs"]
mod bank;
pub use bank::AgentdForecastBankReadV1;
pub use bank::AgentdForecastBankV1;
pub use bank::selected_forecast_replica_v1;

/// The Observer must use a binary success label for the selected action.
pub fn selected_success_unit_v1() -> Digest32 {
    Digest32::of_bytes(b"hepta.agentd.observed-binary-success.v1\0")
}

/// Only this comparison protocol assigns a deterministic episode identifier.
/// Uniqueness requires separate operation IDs and immutable execution records.
pub fn selected_forecast_probe_v1(frozen: &Snapshot) -> Result<StableId, Error> {
    require_stage(frozen, Stage::Evaluation)?;
    let request = &frozen.request;
    let run = Digest32::of_parts(&[
        b"hepta.agentd.selected-forecast.probe.v1",
        request.operation_id.as_str().as_bytes(),
        request.completed_task_receipt.as_array(),
        request.evaluation_profile.as_array(),
    ]);
    StableId::new(format!("forecast.{run}")).map_err(|_| INVALID)
}

/// A witnessed Decision in a dedicated ledger with no Outcome at opening.
pub struct AgentdForecastTrialV1 {
    probe: AgentdTerminalProbeV1,
    agent: StableId,
    objective: Digest32,
    context: Digest32,
    frontier: Digest32,
    event: Digest32,
    candidate: Digest32,
    expiry: u64,
    proposed: u64,
    reference: u64,
}

impl AgentdForecastTrialV1 {
    /// Freeze both estimates before the Observer provides a label. The host
    /// is responsible for assigning an independent task and a fresh ledger.
    pub fn open(
        frozen: &Snapshot,
        profile: &TerminalCellProfileV1,
        fitted: &AgentdSelectedForecastV1,
        prepared: &PreparedAgentdIntuitionDecisionV3,
        sink: &IntuitionPolicyLearningSink,
    ) -> Result<Self, Error> {
        Self::open_for_probe(
            frozen,
            profile,
            fitted,
            prepared,
            sink,
            selected_forecast_probe_v1(frozen)?,
        )
    }

    fn open_for_probe(
        frozen: &Snapshot,
        profile: &TerminalCellProfileV1,
        fitted: &AgentdSelectedForecastV1,
        prepared: &PreparedAgentdIntuitionDecisionV3,
        sink: &IntuitionPolicyLearningSink,
        run: StableId,
    ) -> Result<Self, Error> {
        let request = &frozen.request;
        let start = frozen.receipts.last().ok_or(INVALID)?;
        let Observation::Training {
            candidate,
            artifact_bytes,
            ..
        } = &start.observation
        else {
            return Err(INVALID);
        };
        let lineage = candidate.training_lineage.as_ref().ok_or(INVALID)?;
        let artifact = &fitted.artifact;
        let decision = prepared.production_decision().ok_or(INVALID)?;
        let (heads, reference) = prepared.selected_forecast_reference().ok_or(INVALID)?;
        let action = decision.selected_candidate_id.clone();
        if run == request.source_run_id
            || decision.episode_id != run
            || heads != request.selected_bundle.components.heads
            || decision.objective_digest != request.envelope.objective_digest
            || profile.objective_digest != decision.objective_digest
            || profile.run_snapshot_digest != decision.run_snapshot_digest
            || profile.unit_profile_digest != selected_success_unit_v1()
            || request.evaluation_profile != selected_forecast_evaluation_v1()
            || lineage.evaluation_profile != request.evaluation_profile
            || lineage.update_rule != selected_forecast_rule_v1(profile)?
            || lineage.source_bundle != request.selected_bundle.digest().map_err(|_| INVALID)?
            || fitted.observation != start.observation
            || start.evidence_digest != artifact.artifact_digest
            || profile.artifact_id != candidate.artifact_id
            || profile.generation != candidate.generation
            || artifact.producer_id != profile.producer_id
            || artifact.producer_id != frozen.owners.trainer
            || artifact.artifact_id != candidate.artifact_id
            || action.as_str() == "abstain"
            || reference > 1u64 << 32
        {
            return Err(INVALID);
        }
        let mut options = decision.candidate_ids.clone();
        options.sort();
        let mut labels = profile.action_ids.clone();
        labels.sort();
        if labels != options || !labels.contains(&action) {
            return Err(INVALID);
        }
        let raw = encode_tabular_payload_v1(artifact).map_err(|_| INVALID)?;
        if raw.len() as u64 != *artifact_bytes {
            return Err(INVALID);
        }
        let head = LoadedTabularOperatorV1::from_pinned_payload(
            &raw,
            &TabularPayloadPinV1 {
                payload_digest: candidate.components.heads,
                artifact_digest: start.evidence_digest,
                objective_digest: profile.objective_digest,
                dataset_digest: lineage.dataset,
                sensor_core_digest: profile.run_snapshot_digest,
                training_profile_digest: artifact.training_profile_digest,
                generation: candidate.generation,
            },
        )
        .map_err(|_| INVALID)?;
        let pred = head
            .predict(&profile.sensor_id, &action)
            .map_err(|_| INVALID)?
            .value;
        let proposed = u64::try_from(pred.raw()).map_err(|_| INVALID)?;
        if proposed > 1u64 << 32 {
            return Err(INVALID);
        }
        let ledger = sink
            .with_writer(|writer| writer.snapshot())
            .map_err(|_| INVALID)??;
        let [first] = ledger.records() else {
            return Err(INVALID);
        };
        let LedgerEvent::AuthenticatedDecisionV2(observed) = &first.event else {
            return Err(INVALID);
        };
        if observed.record_id != decision.record_id
            || observed.episode_id != run
            || observed.objective_digest != profile.objective_digest
            || observed.run_snapshot_digest != profile.run_snapshot_digest
            || observed.support_digest != decision.support_digest
            || observed.selected_candidate_id != action
            // The ledger serializes the candidates in canonical order.
            || observed.candidate_ids != options
            || observed.policy_digest != decision.policy_digest
        {
            return Err(INVALID);
        }
        let id = candidate.digest().map_err(|_| INVALID)?;
        let context = Digest32::of_parts(&[
            b"hepta.agentd.selected-forecast.preoutcome.v1",
            frozen.head_digest.as_array(),
            id.as_array(),
            prepared.prepared_digest().as_array(),
            ledger.head_digest.as_array(),
            &proposed.to_be_bytes(),
            &reference.to_be_bytes(),
        ]);
        Ok(Self {
            probe: AgentdTerminalProbeV1 { run, action },
            agent: request.agent_id.clone(),
            objective: profile.objective_digest,
            context,
            frontier: ledger.head_digest,
            event: first.event_digest,
            candidate: id,
            expiry: request.envelope.expiry_unix_seconds,
            proposed,
            reference,
        })
    }

    /// Return the applicant and the original calibrated confidence in Q32.
    pub fn forecasts(&self) -> (u64, u64) {
        (self.proposed, self.reference)
    }

    /// The host may persist the comparison commitment before dispatch.
    pub fn commitment(&self) -> Digest32 {
        self.context
    }

    /// No new decision or label is requested. Ties retain the parent.
    pub async fn read_back(
        &self,
        terminal: &SharedTerminalRuntimeHandleV1,
        capture: &Capture,
    ) -> Result<(Observation, Digest32), Error> {
        let (y, evidence) = self.observed(terminal, capture).await?;
        let disposition = if self.proposed.abs_diff(y) < self.reference.abs_diff(y) {
            Disposition::Qualified
        } else {
            Disposition::NoUpdate
        };
        Ok((
            Observation::Evaluation {
                candidate_bundle: self.candidate,
                evaluation_profile: selected_forecast_evaluation_v1(),
                disposition,
            },
            evidence,
        ))
    }

    async fn observed(
        &self,
        terminal: &SharedTerminalRuntimeHandleV1,
        capture: &Capture,
    ) -> Result<(u64, Digest32), Error> {
        confirm_terminal_history(terminal, capture)
            .await
            .map_err(|_| INVALID)?;
        let Reply::Snapshot(ledger) = terminal.call(Request::Snapshot).await? else {
            return Err(INVALID);
        };
        let [d, o] = ledger.records() else {
            return Err(INVALID);
        };
        if d.event_digest != self.event
            || o.predecessor_chain_digest != self.frontier
            || capture.append.chain_digest != ledger.head_digest
            || now_seconds().map_err(|_| INVALID)? >= self.expiry
        {
            return Err(INVALID);
        }
        let (_, actual) = AgentdTerminalPairV1::score_for(
            d,
            o,
            capture,
            &self.probe,
            &self.agent,
            self.objective,
            selected_success_unit_v1(),
        )?;
        if actual != FixedQ32::ZERO && actual != FixedQ32::ONE {
            return Err(INVALID);
        }
        let y = u64::try_from(actual.raw()).map_err(|_| INVALID)?;
        let evidence = Digest32::of_parts(&[
            b"hepta.agentd.selected-forecast.observed.v1",
            self.context.as_array(),
            o.event_digest.as_array(),
            ledger.head_digest.as_array(),
        ]);
        Ok((y, evidence))
    }
}
